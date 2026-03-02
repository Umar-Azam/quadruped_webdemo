"""Configuration and package-local asset paths for the quadruped web demo."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
ASSETS_ROOT = PACKAGE_ROOT / "assets"
SCENE_ROOT = ASSETS_ROOT / "scene" / "mjswan"
POLICY_ROOT = ASSETS_ROOT / "policy"

PROJECT_NAME = "Quadruped Web Demo"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8877
DEFAULT_PAGES_REPO_NAME = "quadruped_webdemo"


@dataclass(frozen=True)
class PolicySpec:
    name: str
    onnx_path: Path
    config_path: Path


@dataclass(frozen=True)
class SceneSpec:
    name: str
    scene_path: Path
    policies: tuple[PolicySpec, ...]


GO2_POLICIES = (
    PolicySpec(
        name="Robust",
        onnx_path=POLICY_ROOT / "unitree_go2" / "robust.onnx",
        config_path=POLICY_ROOT / "unitree_go2" / "robust.json",
    ),
    PolicySpec(
        name="Vanilla",
        onnx_path=POLICY_ROOT / "unitree_go2" / "vanilla.onnx",
        config_path=POLICY_ROOT / "unitree_go2" / "vanilla.json",
    ),
)

GO1_POLICIES = (
    PolicySpec(
        name="HiMLoco",
        onnx_path=POLICY_ROOT / "unitree_go1" / "himloco.onnx",
        config_path=POLICY_ROOT / "unitree_go1" / "himloco.json",
    ),
    PolicySpec(
        name="Decap",
        onnx_path=POLICY_ROOT / "unitree_go1" / "decap.onnx",
        config_path=POLICY_ROOT / "unitree_go1" / "decap.json",
    ),
)

SCENE_SPECS = (
    SceneSpec(
        name="Go2 Flat Terrain",
        scene_path=SCENE_ROOT / "unitree_go2" / "scene.xml",
        policies=GO2_POLICIES,
    ),
    SceneSpec(
        name="Go2 Ramp",
        scene_path=SCENE_ROOT / "unitree_go2" / "scene_ramp.xml",
        policies=GO2_POLICIES,
    ),
    SceneSpec(
        name="Go2 Stairs",
        scene_path=SCENE_ROOT / "unitree_go2" / "scene_stairs.xml",
        policies=GO2_POLICIES,
    ),
    SceneSpec(
        name="Go2 Rough Field",
        scene_path=SCENE_ROOT / "unitree_go2" / "scene_rough.xml",
        policies=GO2_POLICIES,
    ),
    SceneSpec(
        name="Unitree Go1",
        scene_path=SCENE_ROOT / "unitree_go1" / "go1.xml",
        policies=GO1_POLICIES,
    ),
)


def pages_base_path(repo_name: str) -> str:
    normalized = repo_name.strip().strip("/")
    if not normalized:
        return "/"
    return f"/{normalized}/"
