# Quadruped Web Demo

Standalone, documented browser deployment for interactive quadruped locomotion
built on top of `mjswan`.

The repository is structured to be portable across different machines,
directories, and environment names:

- scene and policy assets are stored inside the package
- the app never relies on absolute paths
- local serve, static build, and GitHub Pages export are exposed through a
  single CLI

# [Live Demo](https://umar-azam.github.io/quadruped_webdemo/)

## Gallery

| Static image | Video | Animated preview |
| --- | --- | --- |
| ![Go2 simulation capture](docs/gallery/go2_flat_terrain_simulation.png) | [Go2 live demo video](docs/gallery/go2_live_demo.mp4) | ![Go2 animated gallery preview](docs/gallery/go2_live_demo.gif) |

Additional gallery assets:

- `docs/gallery/go2_flat_terrain_simulation.png`
- `docs/gallery/go2_live_demo.gif`
- `docs/gallery/go2_live_demo.mp4`
- `docs/gallery/gallery_capture_metadata.json`

The gallery media is generated from browser-native validation screenshots rather
than from the GUI desktop stream.

## What this repo contains

- `Go2 Flat Terrain`, `Go2 Ramp`, `Go2 Stairs`, and `Go2 Rough Field`
- `Robust` and `Vanilla` Go2 locomotion policies
- `Unitree Go1` with `HiMLoco` and `Decap`
- local CLI commands for build, serve, and Pages export
- numerical and GUI validation tools
- system architecture documentation

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/quadruped_webdemo/` | Python package, CLI, and package-local assets |
| `src/quadruped_webdemo/assets/` | MuJoCo scenes and ONNX policies |
| `tools/` | Runtime validation utilities |
| `tests/` | Smoke tests for builder configuration |
| `docs/system-architecture.md` | Detailed component and data-flow documentation |
| `docs/gallery/` | README gallery media |

## Environment setup

This repo does not require a specific conda environment name or a fixed
directory layout.

Use any isolated Python environment you prefer.

Example with `venv`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install a compatible `mjswan` runtime in the same environment.

If you have a local checkout:

```bash
python -m pip install -e /path/to/mjswan
```

If you already have a compatible wheel or package source, install it by your
preferred method instead.

Then install this repo:

```bash
python -m pip install -e ".[dev,validation]"
python -m playwright install chromium
```

Notes:

- this repo intentionally avoids hard-coding the environment name
- this repo intentionally avoids hard-coding a sibling directory path
- only the `mjswan` dependency needs to exist in the active Python environment

## Quick start

Serve the interactive demo locally:

```bash
quadruped-webdemo serve
```

Default URL:

```text
http://127.0.0.1:8877
```

Useful options:

```bash
quadruped-webdemo serve --host 0.0.0.0 --port 8877 --no-browser
quadruped-webdemo build --output-dir ./dist
quadruped-webdemo info
```

## Controls

- `W` / `S`: forward and reverse
- `Q` / `E`: lateral strafe
- `A` / `D`: yaw left and right
- `Shift`: full-speed command
- `Alt`: precision mode
- `Space`: zero command
- `R`: reset simulation

The built app also supports query-parameter auto drive:

```text
http://127.0.0.1:8877?scene=Go2+Ramp&policy=Robust&autodrive=1&autovel=1.0
```

## Testing

### Builder smoke test

```bash
pytest -q
```

### Numerical locomotion validation

This is the strongest runtime check because it compares idle vs driven motion
over simulation time rather than wall-clock sleep.

```bash
python tools/validate_go2_distance.py \
  --url http://127.0.0.1:8877 \
  --output-dir ./artifacts/validation_go2_distance
```

### Browser keyboard validation

```bash
python tools/validate_quadruped_keyboard.py \
  --url http://127.0.0.1:8877 \
  --output-dir ./artifacts/validation_keyboard
```

### GUI validation

If you have the Selkies or EGL desktop path available:

```bash
python tools/validate_quadruped_gui_keyboard.py \
  --app-url http://127.0.0.1:8877 \
  --selkies-url http://localhost:8080 \
  --output-dir ./artifacts/validation_gui_keyboard
```

### README gallery capture

To regenerate the README gallery from browser-native app screenshots:

```bash
python tools/validate_quadruped_keyboard.py \
  --url http://127.0.0.1:8877 \
  --browser firefox \
  --output-dir ./artifacts/validation_keyboard

python tools/build_readme_gallery.py \
  --validation-dir ./artifacts/validation_keyboard \
  --output-dir ./docs/gallery
```

If headless Chromium is unstable on your machine, prefer `--browser firefox`
for the validation step.

## GitHub Pages

Build a Pages-ready bundle with a repository-prefixed base path:

```bash
quadruped-webdemo build-pages \
  --repo-name quadruped_webdemo \
  --output-dir ./build/gh-pages
```

This command:

- builds the app with base path `/quadruped_webdemo/`
- creates `.nojekyll`
- creates a root `404.html` fallback from `index.html`

In this workspace, a dedicated `gh-pages` branch is also created for the live
demo bundle.

Typical publish flow after adding a remote:

```bash
git push origin main
git push origin gh-pages
```

Then configure GitHub Pages to publish from `gh-pages`.

## Architecture documentation

Detailed component and data-flow documentation lives in:

- [docs/system-architecture.md](docs/system-architecture.md)

## Compatibility note

This repo assumes a compatible `mjswan` runtime.

In particular, Go2 locomotion depends on an `mjswan` build that:

- handles held-key keyboard input correctly
- selects the explicit `action` tensor for multi-output ONNX policies

If you use the sibling `mjswan` checkout from this workspace, those fixes are
already present.
