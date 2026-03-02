"""GUI keyboard validation for the quadruped browser deployment via Selkies."""

from __future__ import annotations

import argparse
import json
import shlex
import struct
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright


TERRAIN_SCENARIOS = [
    {"scene": "Go2 Flat Terrain", "policy": "Robust", "hold_seconds": 6.0},
    {"scene": "Go2 Ramp", "policy": "Robust", "hold_seconds": 6.0},
    {"scene": "Go2 Stairs", "policy": "Robust", "hold_seconds": 7.0},
    {"scene": "Go2 Rough Field", "policy": "Robust", "hold_seconds": 7.0},
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-url", required=True, help="Base URL of the running quadruped browser app.")
    parser.add_argument("--selkies-url", default="http://localhost:8080", help="Selkies GUI URL.")
    parser.add_argument("--username", default="ubuntu", help="Selkies basic-auth username.")
    parser.add_argument("--password", default="mypasswd", help="Selkies basic-auth password.")
    parser.add_argument(
        "--browser",
        default="chromium",
        choices=("chromium", "firefox"),
        help="Playwright browser used to view the Selkies stream.",
    )
    parser.add_argument(
        "--output-dir",
        default="artifacts/validation_gui_keyboard",
        help="Directory for screenshots and the GUI validation report.",
    )
    parser.add_argument("--rootsession", default="rootsession", help="Screen session with access to the EGL container.")
    parser.add_argument("--display", default=":20", help="X11 display used by the GUI desktop inside the EGL container.")
    parser.add_argument(
        "--load-wait-seconds",
        type=float,
        default=18.0,
        help="Wait after launching Firefox before sending keys or capturing frames.",
    )
    return parser.parse_args()


def build_app_url(base_url: str, scene: str, policy: str) -> str:
    return f"{base_url.rstrip('/')}?{urlencode({'scene': scene, 'policy': policy})}"


def send_rootsession_command(rootsession: str, command: str) -> None:
    subprocess.run(
        ["screen", "-S", rootsession, "-p", "0", "-X", "stuff", f"{command}\n"],
        check=True,
    )


def wait_for_host_file(path: Path, timeout_seconds: float = 120.0) -> None:
    deadline = time.time() + timeout_seconds
    previous_size = -1
    while time.time() < deadline:
        if path.exists():
            current_size = path.stat().st_size
            if current_size > 0 and current_size == previous_size:
                return
            previous_size = current_size
        time.sleep(0.5)
    raise TimeoutError(f"Timed out waiting for {path}")


def load_xwd(path: Path) -> Image.Image:
    data = path.read_bytes()
    header_size = struct.unpack(">I", data[:4])[0]
    ncolors = struct.unpack(">I", data[76:80])[0]
    width = struct.unpack(">I", data[16:20])[0]
    height = struct.unpack(">I", data[20:24])[0]
    bytes_per_line = struct.unpack(">I", data[48:52])[0]
    offset = header_size + ncolors * 12
    raw = data[offset : offset + bytes_per_line * height]
    rgb = bytearray(width * height * 3)

    for y in range(height):
        row = raw[y * bytes_per_line : y * bytes_per_line + bytes_per_line]
        for x in range(width):
            pixel_offset = x * 4
            rgb_offset = (y * width + x) * 3
            rgb[rgb_offset : rgb_offset + 3] = bytes(
                (row[pixel_offset + 2], row[pixel_offset + 1], row[pixel_offset + 0])
            )

    return Image.frombytes("RGB", (width, height), bytes(rgb))


def image_diff_score(path_a: Path, path_b: Path) -> float:
    image_a = Image.open(path_a).convert("RGB")
    image_b = Image.open(path_b).convert("RGB")
    diff = ImageChops.difference(image_a, image_b)
    stat = ImageStat.Stat(diff)
    return float(sum(stat.mean) / len(stat.mean))


def clear_rootsession(args: argparse.Namespace) -> None:
    subprocess.run(["screen", "-S", args.rootsession, "-p", "0", "-X", "stuff", "\u0003"], check=True)
    send_rootsession_command(
        args.rootsession,
        "docker exec egl bash -lc 'pkill -x firefox || true'",
    )
    time.sleep(2.0)


def launch_firefox(args: argparse.Namespace, app_url: str) -> None:
    inner = (
        f"export DISPLAY={args.display}; "
        "pkill -x firefox || true; "
        f"nohup firefox --new-instance --kiosk {shlex.quote(app_url)} "
        ">/tmp/firefox_validation.log 2>&1 &"
    )
    send_rootsession_command(args.rootsession, f"docker exec egl bash -lc {shlex.quote(inner)}")
    time.sleep(float(args.load_wait_seconds))


def send_keys(args: argparse.Namespace, *parts: str) -> None:
    sequence = [
        f"export DISPLAY={args.display}",
        'window="$(xdotool search --onlyvisible --class firefox | head -n 1)"',
        'xdotool windowactivate --sync "$window"',
    ]
    sequence.extend(parts)
    inner = "; ".join(sequence)
    send_rootsession_command(args.rootsession, f"docker exec egl bash -lc {shlex.quote(inner)}")
    time.sleep(1.0)


def capture_display_png(args: argparse.Namespace, output_png: Path) -> None:
    output_png.parent.mkdir(parents=True, exist_ok=True)
    output_xwd = output_png.with_suffix(".xwd")
    if output_xwd.exists():
        output_xwd.unlink()
    if output_png.exists():
        output_png.unlink()

    container_path = f"/tmp/{output_xwd.name}"
    host_command = (
        f"docker exec egl bash -lc {shlex.quote(f'export DISPLAY={args.display}; xwd -root -silent -out {container_path}')}"
        f" && docker cp egl:{container_path} {shlex.quote(str(output_xwd.resolve()))}"
        f" && docker exec egl rm -f {shlex.quote(container_path)}"
    )
    send_rootsession_command(args.rootsession, host_command)
    wait_for_host_file(output_xwd)
    image = load_xwd(output_xwd)
    image.save(output_png)
    output_xwd.unlink()


def capture_selkies_screenshot(args: argparse.Namespace, output_dir: Path) -> None:
    with sync_playwright() as playwright:
        browser_launcher = getattr(playwright, args.browser)
        browser = browser_launcher.launch(headless=True)
        context = browser.new_context(
            http_credentials={"username": args.username, "password": args.password},
            viewport={"width": 1600, "height": 900},
        )
        page = context.new_page()
        page.goto(args.selkies_url, wait_until="domcontentloaded", timeout=120_000)
        page.wait_for_timeout(8_000)
        page.screenshot(path=str(output_dir / "selkies_connected.png"), full_page=True)
        context.close()
        browser.close()


def run_combo_sequence(args: argparse.Namespace, output_dir: Path) -> dict[str, object]:
    scenario_dir = output_dir / "flat_combo_sequence"
    scenario_dir.mkdir(parents=True, exist_ok=True)

    clear_rootsession(args)
    launch_firefox(args, build_app_url(args.app_url, "Go2 Flat Terrain", "Robust"))

    send_keys(args, 'xdotool keydown --window "$window" w')
    capture_display_png(args, scenario_dir / "w.png")

    send_keys(args, 'xdotool keydown --window "$window" d')
    capture_display_png(args, scenario_dir / "wd.png")

    send_keys(args, 'xdotool keyup --window "$window" d')
    capture_display_png(args, scenario_dir / "w_after_d.png")

    send_keys(args, 'xdotool keydown --window "$window" Shift_L')
    capture_display_png(args, scenario_dir / "w_shift.png")

    send_keys(
        args,
        'xdotool keyup --window "$window" Shift_L',
        'xdotool keyup --window "$window" w',
    )
    capture_display_png(args, scenario_dir / "released.png")

    return {
        "artifacts": {
            "w": str(scenario_dir / "w.png"),
            "wd": str(scenario_dir / "wd.png"),
            "w_after_d": str(scenario_dir / "w_after_d.png"),
            "w_shift": str(scenario_dir / "w_shift.png"),
            "released": str(scenario_dir / "released.png"),
        },
        "diffs": {
            "w_to_wd": image_diff_score(scenario_dir / "w.png", scenario_dir / "wd.png"),
            "wd_to_w_after_d": image_diff_score(scenario_dir / "wd.png", scenario_dir / "w_after_d.png"),
            "w_after_d_to_w_shift": image_diff_score(scenario_dir / "w_after_d.png", scenario_dir / "w_shift.png"),
            "w_shift_to_released": image_diff_score(scenario_dir / "w_shift.png", scenario_dir / "released.png"),
        },
    }


def run_terrain_scenario(
    args: argparse.Namespace,
    output_dir: Path,
    scenario: dict[str, object],
) -> dict[str, object]:
    slug = str(scenario["scene"]).lower().replace(" ", "_")
    scenario_dir = output_dir / slug
    scenario_dir.mkdir(parents=True, exist_ok=True)

    clear_rootsession(args)
    launch_firefox(args, build_app_url(args.app_url, str(scenario["scene"]), str(scenario["policy"])))

    idle = scenario_dir / "idle.png"
    driven = scenario_dir / "driven.png"
    released = scenario_dir / "released.png"
    capture_display_png(args, idle)

    send_keys(args, 'xdotool keydown --window "$window" w')
    time.sleep(float(scenario["hold_seconds"]))
    capture_display_png(args, driven)

    send_keys(args, 'xdotool keyup --window "$window" w')
    time.sleep(1.0)
    capture_display_png(args, released)

    return {
        "scene": scenario["scene"],
        "policy": scenario["policy"],
        "artifacts": {
            "idle": str(idle),
            "driven": str(driven),
            "released": str(released),
        },
        "driven_diff_score": image_diff_score(idle, driven),
        "release_diff_score": image_diff_score(driven, released),
    }


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, object] = {
        "app_url": args.app_url,
        "selkies_url": args.selkies_url,
        "browser": args.browser,
        "combo_sequence": {},
        "terrain_scenarios": [],
        "generated_at_epoch_s": time.time(),
    }

    capture_selkies_screenshot(args, output_dir)
    report["combo_sequence"] = run_combo_sequence(args, output_dir)

    terrain_results: list[dict[str, object]] = []
    for scenario in TERRAIN_SCENARIOS:
        terrain_results.append(run_terrain_scenario(args, output_dir, scenario))
    report["terrain_scenarios"] = terrain_results

    report_path = output_dir / "validation_report.json"
    report_path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
