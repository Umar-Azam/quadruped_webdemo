# System Architecture

This repository packages the quadruped browser simulation as a standalone app
layer on top of `mjswan`.

## Goals

- keep all scene and policy assets package-local
- avoid absolute paths and workspace-specific assumptions
- separate build, runtime, validation, and deployment concerns
- keep GitHub Pages deployment as a static export problem

## Top-level components

| Component | Responsibility | Main files |
| --- | --- | --- |
| Packaged assets | MuJoCo scenes and ONNX locomotion policies | `src/quadruped_webdemo/assets/...` |
| Build layer | Assemble scenes and policies into a single `mjswan` project | `src/quadruped_webdemo/config.py`, `src/quadruped_webdemo/builder.py` |
| CLI layer | Build, serve, and export a Pages bundle | `src/quadruped_webdemo/cli.py` |
| Validation layer | Numerical motion checks and GUI capture workflows | `tools/validate_go2_distance.py`, `tools/validate_quadruped_keyboard.py`, `tools/validate_quadruped_gui_keyboard.py` |
| Deployment output | Static bundle for LAN serving or GitHub Pages | `dist/` locally, `gh-pages` branch for publishing |

## Build-time flow

```mermaid
flowchart LR
    CLI[quadruped-webdemo CLI]
    CFG[config.py]
    ASSETS[Packaged scenes and policies]
    BUILDER[builder.py]
    MJSWAN[mjswan Builder]
    DIST[Static dist bundle]

    CLI --> BUILDER
    CFG --> BUILDER
    ASSETS --> BUILDER
    BUILDER --> MJSWAN
    MJSWAN --> DIST
```

### Notes

- `config.py` defines the project name, scene catalog, policy catalog, and the
  GitHub Pages base-path helper.
- `builder.py` imports `mjswan`, `mujoco`, and `onnx` lazily so installation of
  this repo is not hard-tied to a particular workspace layout.
- the build output is static and can be hosted by any simple HTTP server

## Runtime control flow

```mermaid
flowchart LR
    USER[Keyboard or query params]
    UI[mjswan frontend UI]
    CMD[CommandManager]
    OBS[Observation pipeline]
    ONNX[ONNX policy runner]
    CTRL[MuJoCo control targets]
    SIM[MuJoCo simulation]
    RENDER[WebGL renderer]

    USER --> UI
    UI --> CMD
    CMD --> OBS
    OBS --> ONNX
    ONNX --> CTRL
    CTRL --> SIM
    SIM --> RENDER
    SIM --> OBS
```

### Important runtime details

- `mjswan` owns the browser runtime, renderer, command manager, and ONNX
  inference loop.
- the packaged app contributes the project graph, scene files, and ONNX policy
  artifacts.
- Go2 behavior relies on an `mjswan` runtime that explicitly prefers the
  `action` ONNX output for multi-output policies.

## Validation architecture

```mermaid
flowchart TD
    APP[Running browser app]
    DIST[Distance validator]
    GUI[GUI validator]
    REPORTS[JSON reports]
    MEDIA[PNG and GIF artifacts]

    APP --> DIST
    APP --> GUI
    DIST --> REPORTS
    GUI --> REPORTS
    DIST --> MEDIA
    GUI --> MEDIA
```

### Numerical validation

- `tools/validate_go2_distance.py` is the authoritative locomotion test.
- it waits on simulation time instead of wall-clock sleep, which makes it
  robust against slow browser execution.
- it checks idle vs driven displacement and confirms that commands reach the
  policy input path.

### GUI validation

- `tools/validate_quadruped_gui_keyboard.py` drives Firefox inside the EGL
  desktop through `xdotool`.
- it captures desktop frames from `DISPLAY=:20`.
- GUI captures are useful for presentation proof, but exact command semantics
  should still be judged from browser/runtime state.

## Deployment architecture

### Main branch

- contains source code, package-local assets, docs, tests, and validation tools
- intended for development and rebuilds

### `gh-pages` branch

- contains only the static Pages bundle
- is built with a repository-prefixed base path
- can be published directly as a GitHub Pages branch

## Compatibility contract with `mjswan`

This repo is self-contained with respect to its application code and assets, but
it depends on a compatible `mjswan` installation for build and runtime.

Required `mjswan` behavior:

- stable keyboard teleop handling for held-key combinations
- explicit selection of `result.action` for multi-output ONNX policies
- support for package-local static export through `mjswan.Builder`

If you use the sibling `mjswan` checkout from this workspace, that compatibility
is already in place.
