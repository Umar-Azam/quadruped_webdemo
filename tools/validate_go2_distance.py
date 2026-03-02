"""Measure keyboard-driven locomotion distance for Go2 and Go1 in the browser."""

from __future__ import annotations

import argparse
import json
import time
from math import hypot
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import Page, sync_playwright


SCENARIOS = [
    {"scene": "Go2 Flat Terrain", "policy": "Robust", "keys": ["w"]},
    {"scene": "Go2 Ramp", "policy": "Robust", "keys": ["w"]},
    {"scene": "Go2 Stairs", "policy": "Robust", "keys": ["w"]},
    {"scene": "Go2 Rough Field", "policy": "Robust", "keys": ["w"]},
    {"scene": "Go2 Flat Terrain", "policy": "Vanilla", "keys": ["w"]},
    {"scene": "Unitree Go1", "policy": "HiMLoco", "keys": ["w"]},
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Base URL of the running app.")
    parser.add_argument(
        "--output-dir",
        default="artifacts/validation_go2_distance",
        help="Directory for screenshots and the validation report.",
    )
    parser.add_argument(
        "--browser",
        default="chromium",
        choices=("chromium", "firefox"),
        help="Playwright browser engine.",
    )
    parser.add_argument("--headed", action="store_true", help="Run the browser in headed mode.")
    parser.add_argument(
        "--settle-sim-seconds",
        type=float,
        default=0.6,
        help="Simulation time to wait after load before starting each measurement.",
    )
    parser.add_argument(
        "--measure-sim-seconds",
        type=float,
        default=1.0,
        help="Simulation time window used for each idle/driven distance measurement.",
    )
    return parser.parse_args()


def build_url(base_url: str, scene: str, policy: str) -> str:
    return f"{base_url.rstrip('/')}?{urlencode({'scene': scene, 'policy': policy})}"


def get_debug_state(page: Page) -> dict[str, Any]:
    state = page.evaluate(
        """() => {
          const debug = window.__mjswanDebug;
          if (!debug || typeof debug.getState !== 'function') {
            return null;
          }
          return debug.getState();
        }"""
    )
    if not state:
        raise RuntimeError("window.__mjswanDebug.getState() is unavailable")
    return state


def wait_for_runtime(page: Page) -> None:
    page.wait_for_selector(".viewer canvas", timeout=120_000)
    page.wait_for_function(
        """() => {
          const debug = window.__mjswanDebug;
          const state = debug && typeof debug.getState === 'function' ? debug.getState() : null;
          return Boolean(state && state.running && state.simTime >= 0);
        }""",
        timeout=120_000,
    )


def wait_for_sim_time_delta(page: Page, delta_seconds: float, timeout_seconds: float = 300.0) -> dict[str, Any]:
    start_state = get_debug_state(page)
    start_time = float(start_state["simTime"])
    deadline = time.time() + timeout_seconds
    last_state = start_state

    while time.time() < deadline:
        page.wait_for_timeout(250)
        last_state = get_debug_state(page)
        if float(last_state["simTime"]) - start_time >= delta_seconds:
            return last_state
    raise TimeoutError(f"Timed out waiting for {delta_seconds:.2f}s of simulation time")


def image_diff_score(path_a: Path, path_b: Path) -> float:
    image_a = Image.open(path_a).convert("RGB")
    image_b = Image.open(path_b).convert("RGB")
    diff = ImageChops.difference(image_a, image_b)
    stat = ImageStat.Stat(diff)
    return float(sum(stat.mean) / len(stat.mean))


def press_keys(page: Page, keys: list[str]) -> None:
    for key in keys:
        page.keyboard.down(key)


def release_keys(page: Page, keys: list[str]) -> None:
    for key in reversed(keys):
        page.keyboard.up(key)


def summarize_measurement(
    *,
    label: str,
    start_state: dict[str, Any],
    end_state: dict[str, Any],
    start_path: Path,
    end_path: Path,
    keys: list[str],
) -> dict[str, Any]:
    dx = float(end_state["rootPos"][0] - start_state["rootPos"][0])
    dy = float(end_state["rootPos"][1] - start_state["rootPos"][1])
    dz = float(end_state["rootPos"][2] - start_state["rootPos"][2])
    sim_time_delta = float(end_state["simTime"] - start_state["simTime"])
    planar_distance = float(hypot(dx, dy))

    command_input = end_state.get("commandInput")
    oscillator_abs_sum = 0.0
    if isinstance(command_input, list) and len(command_input) > 3:
        oscillator_abs_sum = float(sum(abs(float(value)) for value in command_input[3:]))

    return {
        "label": label,
        "keys": keys,
        "sim_time_delta": sim_time_delta,
        "root_delta": [dx, dy, dz],
        "planar_distance": planar_distance,
        "mean_planar_speed": planar_distance / sim_time_delta if sim_time_delta > 0 else 0.0,
        "root_height_end": float(end_state["rootPos"][2]),
        "root_lin_vel_end": [float(value) for value in end_state["rootLinVel"]],
        "forward_command_end": float(end_state["commands"].get("velocity:lin_vel_x", 0.0)),
        "command_input_end": command_input,
        "oscillator_abs_sum_end": oscillator_abs_sum,
        "last_action_end": end_state.get("lastAction"),
        "start_state": start_state,
        "end_state": end_state,
        "artifacts": {
            "start": str(start_path),
            "end": str(end_path),
        },
        "diff_score": image_diff_score(start_path, end_path),
    }


def run_measurement(
    page: Page,
    *,
    scenario_dir: Path,
    label: str,
    keys: list[str],
    settle_sim_seconds: float,
    measure_sim_seconds: float,
) -> dict[str, Any]:
    page.locator(".viewer canvas").click()
    wait_for_sim_time_delta(page, settle_sim_seconds)

    start_state = get_debug_state(page)
    start_path = scenario_dir / f"{label}_start.png"
    end_path = scenario_dir / f"{label}_end.png"
    page.screenshot(path=str(start_path), full_page=True)

    if keys:
        press_keys(page, keys)
    try:
        end_state = wait_for_sim_time_delta(page, measure_sim_seconds)
    finally:
        if keys:
            release_keys(page, keys)
    page.screenshot(path=str(end_path), full_page=True)

    return summarize_measurement(
        label=label,
        start_state=start_state,
        end_state=end_state,
        start_path=start_path,
        end_path=end_path,
        keys=keys,
    )


def run_scenario(
    context: Any,
    *,
    base_url: str,
    output_dir: Path,
    scenario: dict[str, Any],
    settle_sim_seconds: float,
    measure_sim_seconds: float,
) -> dict[str, Any]:
    slug = f"{scenario['scene'].lower().replace(' ', '_')}_{scenario['policy'].lower().replace(' ', '_')}"
    scenario_dir = output_dir / slug
    scenario_dir.mkdir(parents=True, exist_ok=True)
    url = build_url(base_url, scenario["scene"], scenario["policy"])

    page = context.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded")
        wait_for_runtime(page)
        idle = run_measurement(
            page,
            scenario_dir=scenario_dir,
            label="idle",
            keys=[],
            settle_sim_seconds=settle_sim_seconds,
            measure_sim_seconds=measure_sim_seconds,
        )
    finally:
        page.close()

    page = context.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded")
        wait_for_runtime(page)
        driven = run_measurement(
            page,
            scenario_dir=scenario_dir,
            label="driven",
            keys=list(scenario["keys"]),
            settle_sim_seconds=settle_sim_seconds,
            measure_sim_seconds=measure_sim_seconds,
        )
    finally:
        page.close()

    planar_distance_gain = float(driven["planar_distance"] - idle["planar_distance"])
    speed_gain = float(driven["mean_planar_speed"] - idle["mean_planar_speed"])
    driven_forward = float(driven["forward_command_end"])
    is_go2 = str(scenario["scene"]).startswith("Go2")
    oscillator_sum = float(driven["oscillator_abs_sum_end"])

    success = bool(
        driven["sim_time_delta"] >= max(0.5, measure_sim_seconds - 0.05)
        and driven_forward >= 0.85
        and planar_distance_gain > 0.03
        and speed_gain > 0.02
        and driven["root_height_end"] > 0.16
        and (not is_go2 or oscillator_sum > 1.0)
    )

    return {
        "scene": scenario["scene"],
        "policy": scenario["policy"],
        "url": url,
        "idle": idle,
        "driven": driven,
        "planar_distance_gain": planar_distance_gain,
        "mean_planar_speed_gain": speed_gain,
        "success": success,
    }


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "base_url": args.url,
        "browser": args.browser,
        "settle_sim_seconds": args.settle_sim_seconds,
        "measure_sim_seconds": args.measure_sim_seconds,
        "scenarios": [],
        "success": True,
        "generated_at_epoch_s": time.time(),
    }

    with sync_playwright() as playwright:
        browser_launcher = getattr(playwright, args.browser)
        browser = browser_launcher.launch(headless=not args.headed)
        context = browser.new_context(viewport={"width": 1600, "height": 960})

        try:
            for scenario in SCENARIOS:
                result = run_scenario(
                    context,
                    base_url=args.url,
                    output_dir=output_dir,
                    scenario=scenario,
                    settle_sim_seconds=args.settle_sim_seconds,
                    measure_sim_seconds=args.measure_sim_seconds,
                )
                report["scenarios"].append(result)
                report["success"] = report["success"] and result["success"]
        finally:
            context.close()
            browser.close()

    report_path = output_dir / "validation_report.json"
    report_path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))

    if not report["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
