"""Build README gallery media from browser-native validation screenshots."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image


TERRAIN_SLUGS = [
    "go2_flat_terrain",
    "go2_ramp",
    "go2_stairs",
    "go2_rough_field",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--validation-dir",
        default="artifacts/validation_keyboard",
        help="Directory produced by tools/validate_quadruped_keyboard.py.",
    )
    parser.add_argument(
        "--output-dir",
        default="docs/gallery",
        help="Directory where README gallery assets should be written.",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=2,
        help="Frame rate used for the gallery GIF and MP4.",
    )
    return parser.parse_args()


def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def save_static_image(source: Path, destination: Path) -> tuple[int, int]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image.save(destination)
        return image.size


def write_gif(frames: list[np.ndarray], output_path: Path, fps: int) -> None:
    duration = 1.0 / max(fps, 1)
    imageio.mimsave(output_path, frames, format="GIF", duration=duration, loop=0)


def write_mp4(frames: list[np.ndarray], output_path: Path, fps: int) -> None:
    with imageio.get_writer(
        output_path,
        fps=fps,
        codec="libx264",
        pixelformat="yuv420p",
        quality=8,
        macro_block_size=16,
    ) as writer:
        for frame in frames:
            writer.append_data(frame)


def main() -> None:
    args = parse_args()
    validation_dir = Path(args.validation_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_paths = {
        "static": validation_dir / "go2_flat_terrain" / "driven.png",
        "flat_idle": validation_dir / "go2_flat_terrain" / "idle.png",
        "flat_driven": validation_dir / "go2_flat_terrain" / "driven.png",
        "ramp_driven": validation_dir / "go2_ramp" / "driven.png",
        "stairs_driven": validation_dir / "go2_stairs" / "driven.png",
        "rough_driven": validation_dir / "go2_rough_field" / "driven.png",
        "flat_released": validation_dir / "go2_flat_terrain" / "released.png",
    }

    missing = [str(path) for path in source_paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing browser-validation screenshots required for the README gallery:\n"
            + "\n".join(missing)
        )

    static_path = output_dir / "go2_flat_terrain_simulation.png"
    gif_path = output_dir / "go2_live_demo.gif"
    mp4_path = output_dir / "go2_live_demo.mp4"
    metadata_path = output_dir / "gallery_capture_metadata.json"

    static_size = save_static_image(source_paths["static"], static_path)
    frame_order = [
        source_paths["flat_idle"],
        source_paths["flat_driven"],
        source_paths["ramp_driven"],
        source_paths["stairs_driven"],
        source_paths["rough_driven"],
        source_paths["flat_released"],
    ]
    frames = [load_rgb(path) for path in frame_order]
    write_gif(frames, gif_path, args.fps)
    write_mp4(frames, mp4_path, args.fps)

    metadata = {
        "capture_source": "browser-validation-page",
        "validation_dir": validation_dir.name,
        "static_image": static_path.name,
        "gif": gif_path.name,
        "mp4": mp4_path.name,
        "fps": args.fps,
        "frame_sources": [str(path.relative_to(validation_dir)) for path in frame_order],
        "static_source": str(source_paths["static"].relative_to(validation_dir)),
        "image_size": {"width": static_size[0], "height": static_size[1]},
        "notes": [
            "These assets are built from browser-native validation screenshots.",
            "GUI desktop captures are intentionally excluded from the README gallery.",
        ],
    }
    metadata_path.write_text(json.dumps(metadata, indent=2))
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
