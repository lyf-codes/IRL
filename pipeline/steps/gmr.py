from __future__ import annotations

import json
from pathlib import Path

from pipeline.steps.base import BaseStep
from pipeline.utils import ensure_dir, repo_exists, symlink_or_copy


class GmrRetargetStep(BaseStep):
    name = "gmr"

    @property
    def primary_output(self) -> Path:
        return self.cfg.gmr_output_motion

    @property
    def work_dir(self) -> Path:
        return ensure_dir(self.cfg.motion_artifact_dir("02_retarget"))

    def validate_inputs(self) -> None:
        repo_exists(self.cfg.gmr_repo, "gmr", dry_run=self.dry_run)
        if not self.cfg.gvhmr_output_pt.exists() and not self.dry_run:
            raise FileNotFoundError(
                f"缺少 GVHMR 输出，请先运行 gvhmr 步骤: {self.cfg.gvhmr_output_pt}"
            )

    def run(self) -> None:
        record_video = bool(self.step_cfg.get("record_video", True))
        save_path = self.primary_output

        cmd = [
            "python",
            "scripts/gvhmr_to_robot.py",
            "--gvhmr_pred_file",
            str(self.cfg.gvhmr_output_pt),
            "--robot",
            self.cfg.robot_id,
            "--save_path",
            str(save_path),
        ]
        if record_video:
            cmd.append("--record_video")

        self._exec(cmd, cwd=self.cfg.gmr_repo)

        if self.dry_run:
            return

        if not self.primary_output.exists():
            raise FileNotFoundError(
                f"GMR 未生成动作文件，请确认 --save_path 生效: {self.primary_output}"
            )

        if (
            not self.dry_run
            and bool(self.step_cfg.get("foot_spacing_postprocess", True))
            and self.cfg.robot_id == "lingxi_X2"
        ):
            irl_root = self.cfg.artifacts_dir.parent
            target_cm = float(self.step_cfg.get("foot_spacing_target_cm", 10.0))
            self._exec(
                [
                    "python",
                    str(irl_root / "scripts" / "postprocess_foot_spacing.py"),
                    "-c",
                    str(self.cfg.config_path),
                    "--motion",
                    str(self.primary_output),
                    "--target-cm",
                    str(target_cm),
                ],
                cwd=irl_root,
            )

        # GMR 默认把预览视频写到仓库内 videos/ 目录
        pt_stem = self.cfg.gvhmr_output_pt.stem
        default_video = self.cfg.gmr_repo / "videos" / f"{self.cfg.robot_id}_{pt_stem}.mp4"
        if default_video.exists():
            symlink_or_copy(default_video, self.cfg.gmr_output_video)

        meta = {
            "robot_id": self.cfg.robot_id,
            "source_gvhmr_pt": str(self.cfg.gvhmr_output_pt),
            "motion_file": str(self.primary_output),
            "preview_video": str(self.cfg.gmr_output_video),
        }
        with (self.work_dir / "retarget_meta.json").open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
