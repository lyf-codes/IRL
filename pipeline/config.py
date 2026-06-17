from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def _expand(path: str | None) -> Path | None:
    if path is None:
        return None
    return Path(os.path.expanduser(path)).resolve()


@dataclass
class PipelineConfig:
    raw: dict[str, Any]
    config_path: Path
    artifacts_dir: Path
    video_path: Path
    motion_name: str
    gvhmr_repo: Path
    gmr_repo: Path
    beyondmimic_repo: Path
    motion_tracking_controller_repo: Path
    twist_repo: Path
    robot_id: str
    urdf_path: Path | None
    runtime: dict[str, Any] = field(default_factory=dict)
    steps: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, config_path: str | Path) -> PipelineConfig:
        config_path = Path(config_path).resolve()
        with config_path.open("r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        project = raw.get("project", {})
        input_cfg = raw.get("input", {})
        repos = raw.get("external_repos", {})
        robot = raw.get("robot", {})

        video_path = _expand(input_cfg.get("video", "./data/dance.mp4"))
        assert video_path is not None
        motion_name = input_cfg.get("motion_name") or video_path.stem

        artifacts_dir = _expand(project.get("artifacts_dir", "./artifacts"))
        assert artifacts_dir is not None

        return cls(
            raw=raw,
            config_path=config_path,
            artifacts_dir=artifacts_dir,
            video_path=video_path,
            motion_name=motion_name,
            gvhmr_repo=_expand(repos["gvhmr"]),  # type: ignore[arg-type]
            gmr_repo=_expand(repos["gmr"]),  # type: ignore[arg-type]
            beyondmimic_repo=_expand(repos["beyondmimic"]),  # type: ignore[arg-type]
            motion_tracking_controller_repo=_expand(
                repos["motion_tracking_controller"]
            ),  # type: ignore[arg-type]
            twist_repo=_expand(repos["twist"]),  # type: ignore[arg-type]
            robot_id=robot.get("gmr_robot_id", "unitree_g1"),
            urdf_path=_expand(robot.get("urdf_path")),
            runtime=raw.get("runtime", {}),
            steps=raw.get("steps", {}),
        )

    def step_enabled(self, name: str) -> bool:
        return bool(self.steps.get(name, {}).get("enabled", True))

    def step_cfg(self, name: str) -> dict[str, Any]:
        return self.steps.get(name, {})

    def motion_artifact_dir(self, stage: str) -> Path:
        return self.artifacts_dir / stage / self.motion_name

    @property
    def gvhmr_output_pt(self) -> Path:
        return self.motion_artifact_dir("01_gvhmr") / "hmr4d_results.pt"

    @property
    def gmr_output_motion(self) -> Path:
        return self.motion_artifact_dir("02_retarget") / f"{self.motion_name}.pkl"

    @property
    def gmr_output_video(self) -> Path:
        return self.motion_artifact_dir("02_retarget") / f"{self.motion_name}.mp4"

    @property
    def train_output_dir(self) -> Path:
        return self.motion_artifact_dir("03_train")

    @property
    def deploy_output_dir(self) -> Path:
        return self.motion_artifact_dir("04_deploy")

    def manifest_path(self) -> Path:
        return self.artifacts_dir / self.motion_name / "manifest.yaml"
