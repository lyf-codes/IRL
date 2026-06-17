from __future__ import annotations

import json
import shutil
from pathlib import Path

from pipeline.steps.base import BaseStep
from pipeline.utils import ensure_dir, repo_exists


class TrainStep(BaseStep):
    name = "train"

    @property
    def backend(self) -> str:
        return str(self.step_cfg.get("backend", "beyondmimic"))

    @property
    def primary_output(self) -> Path:
        return self.cfg.train_output_dir / "train_meta.json"

    def validate_inputs(self) -> None:
        if not self.cfg.gmr_output_motion.exists() and not self.dry_run:
            raise FileNotFoundError(
                f"缺少重定向动作，请先运行 gmr 步骤: {self.cfg.gmr_output_motion}"
            )

    def run(self) -> None:
        motion_link = self.cfg.train_output_dir / self.cfg.gmr_output_motion.name

        if self.backend == "beyondmimic":
            self._run_beyondmimic(motion_link)
        elif self.backend == "twist":
            self._run_twist(motion_link)
        else:
            raise ValueError(f"未知训练后端: {self.backend}")

        if self.dry_run:
            return

        ensure_dir(self.cfg.train_output_dir)
        if motion_link.exists() or motion_link.is_symlink():
            motion_link.unlink()
        motion_link.symlink_to(self.cfg.gmr_output_motion)

        meta = {
            "backend": self.backend,
            "motion_file": str(self.cfg.gmr_output_motion),
            "note": "训练产物（checkpoint/onnx）请在对应仓库的 wandb 或 logs 目录中查看",
        }
        with self.primary_output.open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    def _run_beyondmimic(self, motion_file: Path) -> None:
        repo_exists(self.cfg.beyondmimic_repo, "beyondmimic", dry_run=self.dry_run)
        bm_cfg = self.step_cfg.get("beyondmimic", {})
        irl_root = self.cfg.artifacts_dir.parent
        is_x2 = self.cfg.robot_id == "lingxi_X2"

        default_task = "Tracking-Flat-X2-v0" if is_x2 else "Tracking-Flat-G1-v0"
        motion_csv = self.cfg.train_output_dir / f"{self.cfg.motion_name}.csv"
        motion_npz = self.cfg.train_output_dir / f"{self.cfg.motion_name}.npz"

        if motion_file.suffix == ".pkl" and (not self.dry_run):
            self._exec(
                [
                    "python",
                    str(irl_root / "scripts" / "gmr_pkl_to_beyondmimic_csv.py"),
                    "-c",
                    str(self.cfg.config_path),
                    "--motion",
                    str(motion_file),
                    "--output",
                    str(motion_csv),
                ],
                cwd=irl_root,
            )
            motion_file = motion_csv

        preprocess_script = (
            self.cfg.beyondmimic_repo / "scripts" / ("csv_to_npz_x2.py" if is_x2 else "csv_to_npz.py")
        )

        if preprocess_script.exists() or self.dry_run:
            preprocess_cmd = [
                "python",
                str(preprocess_script),
                "--input_file",
                str(motion_file),
                "--input_fps",
                str(bm_cfg.get("input_fps", 30)),
                "--output_fps",
                str(bm_cfg.get("output_fps", 50)),
            ]
            if is_x2:
                preprocess_cmd.extend(["--output_file", str(motion_npz)])
            else:
                preprocess_cmd.extend(
                    ["--output_name", str(bm_cfg.get("registry_motion_name") or self.cfg.motion_name)]
                )
            preprocess_cmd.append("--headless")
            self._exec(preprocess_cmd, cwd=self.cfg.beyondmimic_repo)
        elif motion_file.suffix == ".npz":
            motion_npz = motion_file
        else:
            ensure_dir(self.cfg.train_output_dir)
            shutil.copy2(motion_file, self.cfg.train_output_dir / motion_file.name)
            motion_npz = self.cfg.train_output_dir / motion_file.name

        wandb_entity = bm_cfg.get("wandb_entity")
        if not wandb_entity and not self.dry_run and bm_cfg.get("registry_name"):
            raise ValueError("使用 wandb registry 时请设置 steps.train.beyondmimic.wandb_entity")

        cmd = [
            "python",
            "scripts/rsl_rl/train.py",
            "--task",
            str(bm_cfg.get("task", default_task)),
            "--num_envs",
            str(bm_cfg.get("num_envs", 2048 if is_x2 else 4096)),
            "--max_iterations",
            str(bm_cfg.get("max_iterations", 30000)),
            "--headless",
        ]

        registry = bm_cfg.get("registry_name")
        if registry:
            cmd.extend(["--registry_name", str(registry)])
        else:
            cmd.extend(["--motion_file", str(motion_npz)])

        env = {
            "WANDB_ENTITY": str(wandb_entity or ""),
            "WANDB_PROJECT": str(bm_cfg.get("wandb_project", "humanoid_dance")),
        }
        self._exec(cmd, cwd=self.cfg.beyondmimic_repo, extra_env=env)

    def _run_twist(self, motion_file: Path) -> None:
        repo_exists(self.cfg.twist_repo, "twist", dry_run=self.dry_run)
        twist_cfg = self.step_cfg.get("twist", {})

        motions_yaml = self.cfg.train_output_dir / "motions.yaml"
        if not self.dry_run:
            motions_yaml.write_text(
                f"motions:\n  - name: {self.cfg.motion_name}\n    file: {motion_file}\n",
                encoding="utf-8",
            )

        cmd = [
            "python",
            "legged_gym/legged_gym/scripts/train.py",
            self.cfg.motion_name,
            "--task",
            str(twist_cfg.get("task", "h1_view")),
            "--motion_name",
            str(motions_yaml),
            "--device",
            str(twist_cfg.get("device", "cuda:0")),
        ]
        wandb_entity = twist_cfg.get("wandb_entity")
        if wandb_entity:
            cmd.extend(["--entity", str(wandb_entity)])

        self._exec(cmd, cwd=self.cfg.twist_repo)
