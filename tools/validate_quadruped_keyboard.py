"""Keyboard validation for the quadruped browser deployment."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import Page, sync_playwright


TERRAIN_SCENARIOS = [
    {"scene": "Go2 Flat Terrain", "policy": "Robust", "drive_key": "w", "hold_seconds": 6.0},
    {"scene": "Go2 Ramp", "policy": "Robust", "drive_key": "w", "hold_seconds": 6.0},
    {"scene": "Go2 Stairs", "policy": "Robust", "drive_key": "w", "hold_seconds": 7.0},
    {"scene": "Go2 Rough Field", "policy": "Robust", "drive_key": "w", "hold_seconds": 7.0},
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Base URL of the running app.")
    parser.add_argument(
        "--output-dir",
        default="artifacts/validation_keyboard",
        help="Directory for screenshots and the validation report.",
    )
    parser.add_argument(
        "--browser",
        default="chromium",
        choices=("chromium", "firefox"),
        help="Playwright browser engine.",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run the browser in headed mode.",
    )
    return parser.parse_args()


def build_url(base_url: str, scene: str, policy: str) -> str:
    return f"{base_url.rstrip('/')}?{urlencode({'scene': scene, 'policy': policy})}"


def image_diff_score(path_a: Path, path_b: Path) -> float:
    image_a = Image.open(path_a).convert("RGB")
    image_b = Image.open(path_b).convert("RGB")
    diff = ImageChops.difference(image_a, image_b)
    stat = ImageStat.Stat(diff)
    return float(sum(stat.mean) / len(stat.mean))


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


def read_hud(page: Page) -> str:
    return page.locator("[data-testid='keyboard-teleop-hud']").inner_text()


def run_terrain_scenario(
    context: Any,
    *,
    base_url: str,
    output_dir: Path,
    scenario: dict[str, Any],
) -> dict[str, Any]:
    slug = scenario["scene"].lower().replace(" ", "_")
    scenario_dir = output_dir / slug
    scenario_dir.mkdir(parents=True, exist_ok=True)

    page = context.new_page()
    try:
        page.goto(build_url(base_url, scenario["scene"], scenario["policy"]), wait_until="domcontentloaded")
        wait_for_runtime(page)
        page.wait_for_timeout(4_000)
        page.locator(".viewer canvas").click()

        idle_state = get_debug_state(page)
        idle_hud = read_hud(page)
        idle = scenario_dir / "idle.png"
        driven = scenario_dir / "driven.png"
        released = scenario_dir / "released.png"
        page.screenshot(path=str(idle), full_page=True)

        page.keyboard.down(scenario["drive_key"])
        page.wait_for_timeout(int(float(scenario["hold_seconds"]) * 1000))
        driven_state = get_debug_state(page)
        driven_hud = read_hud(page)
        page.screenshot(path=str(driven), full_page=True)

        page.keyboard.up(scenario["drive_key"])
        page.wait_for_timeout(1_000)
        released_state = get_debug_state(page)
        released_hud = read_hud(page)
        page.screenshot(path=str(released), full_page=True)

        driven_diff = image_diff_score(idle, driven)
        release_diff = image_diff_score(driven, released)
        root_delta_x = float(driven_state["rootPos"][0] - idle_state["rootPos"][0])
        sim_time_delta = float(driven_state["simTime"] - idle_state["simTime"])
        driven_forward = float(driven_state["commands"].get("velocity:lin_vel_x", 0.0))
        released_forward = float(released_state["commands"].get("velocity:lin_vel_x", 0.0))

        return {
            "scene": scenario["scene"],
            "policy": scenario["policy"],
            "url": build_url(base_url, scenario["scene"], scenario["policy"]),
            "sim_time_delta": sim_time_delta,
            "root_delta_x": root_delta_x,
            "driven_diff_score": driven_diff,
            "release_diff_score": release_diff,
            "idle_hud": idle_hud,
            "driven_hud": driven_hud,
            "released_hud": released_hud,
            "idle_state": idle_state,
            "driven_state": driven_state,
            "released_state": released_state,
            "artifacts": {
                "idle": str(idle),
                "driven": str(driven),
                "released": str(released),
            },
            "success": bool(
                sim_time_delta > 0.08
                and abs(root_delta_x) > 0.02
                and driven_diff > 0.2
                and driven_forward >= 0.85
                and released_forward == 0.0
                and "KeyW" in driven_hud
                and "idle" in released_hud
            ),
        }
    finally:
        page.close()


def run_combo_scenario(context: Any, *, base_url: str, output_dir: Path) -> dict[str, Any]:
    scenario_dir = output_dir / "flat_combo_sequence"
    scenario_dir.mkdir(parents=True, exist_ok=True)

    page = context.new_page()
    try:
        page.goto(
            build_url(base_url, "Go2 Flat Terrain", "Robust"),
            wait_until="domcontentloaded",
        )
        wait_for_runtime(page)
        page.wait_for_timeout(4_000)
        page.locator(".viewer canvas").click()

        page.keyboard.down("w")
        page.wait_for_timeout(1_000)
        w_state = get_debug_state(page)
        w_hud = read_hud(page)
        page.screenshot(path=str(scenario_dir / "w.png"), full_page=True)

        page.keyboard.down("d")
        page.wait_for_timeout(1_000)
        wd_state = get_debug_state(page)
        wd_hud = read_hud(page)
        page.screenshot(path=str(scenario_dir / "wd.png"), full_page=True)

        page.keyboard.up("d")
        page.wait_for_timeout(1_000)
        w_after_d_state = get_debug_state(page)
        w_after_d_hud = read_hud(page)
        page.screenshot(path=str(scenario_dir / "w_after_d.png"), full_page=True)

        page.keyboard.down("Shift")
        page.wait_for_timeout(1_000)
        w_shift_state = get_debug_state(page)
        w_shift_hud = read_hud(page)
        page.screenshot(path=str(scenario_dir / "w_shift.png"), full_page=True)

        page.keyboard.up("Shift")
        page.keyboard.up("w")
        page.wait_for_timeout(1_000)
        released_state = get_debug_state(page)
        released_hud = read_hud(page)
        page.screenshot(path=str(scenario_dir / "released.png"), full_page=True)

        return {
            "url": build_url(base_url, "Go2 Flat Terrain", "Robust"),
            "w_state": w_state,
            "wd_state": wd_state,
            "w_after_d_state": w_after_d_state,
            "w_shift_state": w_shift_state,
            "released_state": released_state,
            "w_hud": w_hud,
            "wd_hud": wd_hud,
            "w_after_d_hud": w_after_d_hud,
            "w_shift_hud": w_shift_hud,
            "released_hud": released_hud,
            "artifacts": {
                "w": str(scenario_dir / "w.png"),
                "wd": str(scenario_dir / "wd.png"),
                "w_after_d": str(scenario_dir / "w_after_d.png"),
                "w_shift": str(scenario_dir / "w_shift.png"),
                "released": str(scenario_dir / "released.png"),
            },
            "success": bool(
                float(w_state["commands"].get("velocity:lin_vel_x", 0.0)) >= 0.85
                and abs(float(w_state["commands"].get("velocity:ang_vel_z", 0.0))) <= 0.01
                and float(wd_state["commands"].get("velocity:lin_vel_x", 0.0)) >= 0.85
                and float(wd_state["commands"].get("velocity:ang_vel_z", 0.0)) >= 0.7
                and float(w_after_d_state["commands"].get("velocity:lin_vel_x", 0.0)) >= 0.85
                and abs(float(w_after_d_state["commands"].get("velocity:ang_vel_z", 0.0))) <= 0.01
                and float(w_shift_state["commands"].get("velocity:lin_vel_x", 0.0)) >= 1.45
                and "KeyW" in w_hud
                and "KeyD" in wd_hud
                and "Shift" in w_shift_hud
                and "idle" in released_hud
            ),
        }
    finally:
        page.close()


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "base_url": args.url,
        "browser": args.browser,
        "combo_validation": {},
        "terrain_scenarios": [],
        "success": True,
        "generated_at_epoch_s": time.time(),
    }

    with sync_playwright() as playwright:
        browser_launcher = getattr(playwright, args.browser)
        browser = browser_launcher.launch(headless=not args.headed)
        context = browser.new_context(viewport={"width": 1600, "height": 960})

        try:
            combo_result = run_combo_scenario(context, base_url=args.url, output_dir=output_dir)
            report["combo_validation"] = combo_result
            report["success"] = report["success"] and combo_result["success"]

            for scenario in TERRAIN_SCENARIOS:
                result = run_terrain_scenario(
                    context,
                    base_url=args.url,
                    output_dir=output_dir,
                    scenario=scenario,
                )
                report["terrain_scenarios"].append(result)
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
