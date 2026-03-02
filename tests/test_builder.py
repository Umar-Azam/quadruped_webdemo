"""Smoke tests for the standalone quadruped web demo package."""

from __future__ import annotations

import pytest

pytest.importorskip("mjswan")
pytest.importorskip("mujoco")
pytest.importorskip("onnx")

from quadruped_webdemo.builder import setup_builder
from quadruped_webdemo.config import PROJECT_NAME, pages_base_path


def test_pages_base_path():
    assert pages_base_path("quadruped_webdemo") == "/quadruped_webdemo/"
    assert pages_base_path("/quadruped_webdemo/") == "/quadruped_webdemo/"
    assert pages_base_path("") == "/"


def test_quadruped_builder_shape():
    builder = setup_builder()
    projects = builder.get_projects()

    assert len(projects) == 1
    assert projects[0].name == PROJECT_NAME
    assert len(projects[0].scenes) == 5

    scene_names = {scene.name for scene in projects[0].scenes}
    assert scene_names == {
        "Go2 Flat Terrain",
        "Go2 Ramp",
        "Go2 Stairs",
        "Go2 Rough Field",
        "Unitree Go1",
    }

    policies_by_scene = {
        scene.name: {policy.name for policy in scene.policies}
        for scene in projects[0].scenes
    }
    assert policies_by_scene["Go2 Flat Terrain"] == {"Robust", "Vanilla"}
    assert policies_by_scene["Go2 Ramp"] == {"Robust", "Vanilla"}
    assert policies_by_scene["Go2 Stairs"] == {"Robust", "Vanilla"}
    assert policies_by_scene["Go2 Rough Field"] == {"Robust", "Vanilla"}
    assert policies_by_scene["Unitree Go1"] == {"HiMLoco", "Decap"}
