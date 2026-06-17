from __future__ import annotations

import json
import textwrap
from pathlib import Path

from pipeline.steps.base import BaseStep
from pipeline.utils import ensure_dir, repo_exists


class DeployStep(BaseStep):
    """生成真机部署启动脚本（不自动阻塞运行）。"""

    name = "deploy"

    @property
    def backend(self) -> str:
        deploy_cfg = self.cfg.steps.get("deploy", {})
        return str(deploy_cfg.get("backend", "beyondmimic"))

    @property
    def primary_output(self) -> Path:
        return self.cfg.deploy_output_dir / "deploy_meta.json"

    def validate_inputs(self) -> None:
        if not self.cfg.gmr_output_motion.exists() and not self.dry_run:
            raise FileNotFoundError(
                f"缺少重定向动作: {self.cfg.gmr_output_motion}"
            )
        deploy_cfg = self.cfg.steps.get("deploy", {})
        backend_cfg = deploy_cfg.get(self.backend, {})
        if not backend_cfg.get("policy_path") and not self.dry_run:
            raise ValueError(
                f"请在 config 填写 steps.deploy.{self.backend}.policy_path"
            )

    def run(self) -> None:
        if self.dry_run:
            self._exec(
                ["echo", f"generate deploy launcher for backend={self.backend}"],
            )
            return

        ensure_dir(self.cfg.deploy_output_dir)
        if self.backend == "beyondmimic":
            launcher = self._write_beyondmimic_launcher()
        elif self.backend == "twist":
            launcher = self._write_twist_launcher()
        else:
            raise ValueError(f"未知部署后端: {self.backend}")

        meta = {
            "backend": self.backend,
            "motion_file": str(self.cfg.gmr_output_motion),
            "launcher": str(launcher),
        }
        with self.primary_output.open("w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

    def _write_beyondmimic_launcher(self) -> Path:
        repo_exists(
            self.cfg.motion_tracking_controller_repo,
            "motion_tracking_controller",
            dry_run=self.dry_run,
        )
        deploy_cfg = self.cfg.steps.get("deploy", {}).get("beyondmimic", {})
        policy_path = deploy_cfg.get("policy_path", "./models/policy.onnx")
        launcher = self.cfg.deploy_output_dir / "launch_beyondmimic.sh"
        content = textwrap.dedent(
            f"""\
            #!/usr/bin/env bash
            set -euo pipefail
            cd "{self.cfg.motion_tracking_controller_repo}"

            echo "BeyondMimic 真机部署（需 ROS2 环境）"
            echo "策略: {policy_path}"
            echo "动作: {self.cfg.gmr_output_motion}"
            echo ""
            echo "请根据 motion_tracking_controller 仓库 README 调整 launch 参数。"

            ros2 launch motion_tracking_controller motion_tracking.launch.py \\
              policy_path:={policy_path} \\
              motion_path:={self.cfg.gmr_output_motion}
            """
        )
        launcher.write_text(content, encoding="utf-8")
        launcher.chmod(0o755)
        return launcher

    def _write_twist_launcher(self) -> Path:
        repo_exists(self.cfg.twist_repo, "twist", dry_run=self.dry_run)
        deploy_cfg = self.cfg.steps.get("deploy", {}).get("twist", {})
        policy_path = deploy_cfg.get("policy_path")
        net_if = deploy_cfg.get("net_interface", "eth0")
        launcher = self.cfg.deploy_output_dir / "launch_twist.sh"
        content = textwrap.dedent(
            f"""\
            #!/usr/bin/env bash
            set -euo pipefail
            cd "{self.cfg.twist_repo}"

            echo "TWIST 真机部署需要两个终端："
            echo ""
            echo "[终端1] 低层策略"
            echo "python deploy_real/server_low_level_g1_real.py --policy_path {policy_path} --net {net_if}"
            echo ""
            echo "[终端2] 高层动作库"
            echo "python deploy_real/server_high_level_motion_lib.py --motion_file {self.cfg.gmr_output_motion} --vis"
            echo ""
            echo "机器人需先进入开发模式 (L2+R2)，并确认网卡 {net_if} 可 ping 通 192.168.123.164"
            """
        )
        launcher.write_text(content, encoding="utf-8")
        launcher.chmod(0o755)
        return launcher
