"""Build helpers for the quadruped browser demo."""

from __future__ import annotations

from pathlib import Path
import shutil

from .config import (
    DEFAULT_PAGES_REPO_NAME,
    POLICY_ROOT,
    PROJECT_NAME,
    SCENE_ROOT,
    SCENE_SPECS,
    pages_base_path,
)


def _import_runtime_dependencies():
    try:
        import mjswan
        import mujoco
        import onnx
    except ModuleNotFoundError as exc:  # pragma: no cover - exercised in user environments
        message = (
            "The quadruped web demo requires the mjswan runtime stack. "
            "Install a compatible mjswan checkout or wheel in the active Python environment."
        )
        raise RuntimeError(message) from exc
    return mjswan, mujoco, onnx


def _attach_velocity_policy(scene_handle, policy_spec, onnx_module) -> None:
    scene_handle.add_policy(
        policy=onnx_module.load(str(policy_spec.onnx_path)),
        name=policy_spec.name,
        config_path=str(policy_spec.config_path),
        source_path=str(policy_spec.onnx_path),
    ).add_velocity_command(
        lin_vel_x=(-1.5, 1.5),
        lin_vel_y=(-0.75, 0.75),
        ang_vel_z=(-1.2, 1.2),
        default_lin_vel_x=0.0,
        default_lin_vel_y=0.0,
        default_ang_vel_z=0.0,
    )


def setup_builder(base_path: str = "/"):
    """Create a configured mjswan.Builder for the packaged quadruped demo."""
    mjswan, mujoco, onnx = _import_runtime_dependencies()

    builder = mjswan.Builder(base_path=base_path)
    project = builder.add_project(name=PROJECT_NAME)

    for scene_spec in SCENE_SPECS:
        scene = project.add_scene(
            spec=mujoco.MjSpec.from_file(str(scene_spec.scene_path)),
            name=scene_spec.name,
        )
        for policy_spec in scene_spec.policies:
            _attach_velocity_policy(scene, policy_spec, onnx)

    return builder


def build_application(output_dir: str | Path, base_path: str = "/"):
    """Build the static mjswan application and return the built app handle."""
    builder = setup_builder(base_path=base_path)
    return builder.build(output_dir=str(Path(output_dir)))


def build_pages_bundle(
    output_dir: str | Path,
    repo_name: str = DEFAULT_PAGES_REPO_NAME,
):
    """Build a GitHub Pages friendly static bundle."""
    output_path = Path(output_dir).resolve()
    app = build_application(output_dir=output_path, base_path=pages_base_path(repo_name))

    nojekyll = output_path / ".nojekyll"
    nojekyll.touch()

    index_path = output_path / "index.html"
    fallback_path = output_path / "404.html"
    if index_path.exists():
        shutil.copyfile(index_path, fallback_path)

    return app


def describe_assets() -> dict[str, str]:
    """Return the package-local asset roots for documentation and diagnostics."""
    return {
        "project_name": PROJECT_NAME,
        "scene_root": str(SCENE_ROOT),
        "policy_root": str(POLICY_ROOT),
    }
