from __future__ import annotations

from pathlib import Path

from pipeline.steps.base import BaseStep
from pipeline.utils import ensure_dir, repo_exists, symlink_or_copy


class GvhmrStep(BaseStep):
    name = "gvhmr"

    @property
    def primary_output(self) -> Path:
        return self.cfg.gvhmr_output_pt

    @property
    def work_dir(self) -> Path:
        return ensure_dir(self.cfg.motion_artifact_dir("01_gvhmr"))

    def validate_inputs(self) -> None:
        repo_exists(self.cfg.gvhmr_repo, "gvhmr", dry_run=self.dry_run)
        if not self.cfg.video_path.exists() and not self.dry_run:
            raise FileNotFoundError(f"输入视频不存在: {self.cfg.video_path}")

    def run(self) -> None:
        video = self.cfg.video_path
        extra_args = list(self.step_cfg.get("extra_args", ["-s"]))

        # GVHMR demo 默认把结果写到 outputs/demo/<video_stem>/
        demo_cmd = [
            "python",
            "tools/demo/demo.py",
            f"--video={video}",
            *extra_args,
        ]
        self._exec(demo_cmd, cwd=self.cfg.gvhmr_repo)

        default_pt = (
            self.cfg.gvhmr_repo
            / "outputs"
            / "demo"
            / video.stem
            / "hmr4d_results.pt"
        )
        if not self.dry_run and not default_pt.exists():
            raise FileNotFoundError(
                "GVHMR 未生成 hmr4d_results.pt，请检查 demo 输出目录是否变化: "
                f"{default_pt}"
            )

        if not self.dry_run:
            symlink_or_copy(default_pt, self.primary_output)
