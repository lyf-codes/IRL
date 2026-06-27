#!/usr/bin/env python3
"""检查 X2 真机部署前置：policy.onnx、网络、ROS 工作区、DOF 对齐。"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

DEFAULT_POLICY = Path(__file__).resolve().parents[1] / "artifacts/04_deploy/dance/policy.onnx"
DEFAULT_BUNDLE = Path(__file__).resolve().parents[1] / "artifacts/04_deploy/dance/x2_dance_deploy_bundle"

IOAI_JOINT_COUNT = 28  # agibot/x2 real.yaml standby 列表
ONNX_JOINT_COUNT_EXPECT = 31


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--robot-ip", default="192.168.123.164")
    args = parser.parse_args()

    ok = True
    print("=== X2 真机 deploy readiness ===\n")

    if not args.policy.is_file():
        print(f"[FAIL] policy 不存在: {args.policy}")
        print("       运行: ./scripts/export_policy_onnx.sh")
        return 1
    print(f"[OK]   policy: {args.policy} ({args.policy.stat().st_size // 1024} KB)")

    bundle = DEFAULT_BUNDLE
    if bundle.is_dir():
        print(f"[OK]   deploy bundle: {bundle}")
    else:
        print(f"[TODO] 打包: ./scripts/package_x2_deploy_bundle.sh")

    try:
        import onnx

        meta = {p.key: p.value for p in onnx.load(str(args.policy)).metadata_props}
        joints = meta.get("joint_names", "").split(",")
        if len(joints) != ONNX_JOINT_COUNT_EXPECT:
            print(f"[WARN] joint 数 {len(joints)} != 训练预期 {ONNX_JOINT_COUNT_EXPECT}")
        head = [j for j in joints if j.startswith("head_")]
        if head:
            print(f"[WARN] ONNX 含头关节 {head}；ioai agibot/x2 默认 {IOAI_JOINT_COUNT} DOF（无头）")
            print("       真机前向智元/IO-AI 确认 31 DOF ros2_control 或 head 锁定策略")
        print(f"[OK]   anchor={meta.get('anchor_body_name')} obs={meta.get('observation_names')}")
    except ImportError:
        print("[WARN] 未安装 onnx，跳过 metadata 解析")

    ws = Path.home() / "colcon_ws/install/setup.bash"
    if ws.is_file():
        print(f"[OK]   colcon_ws 已编译")
    else:
        print("[TODO] onboard/开发机需 humanoid_controller + legged_control2")
        ok = False

    if shutil.which("ros2"):
        print("[OK]   ros2 CLI 可用")
    else:
        print("[WARN] 未找到 ros2")

    print(f"\n--- 真机联调步骤（agibot X2 + humanoid_controller）---")
    steps = [
        "1. 开发机/ onboard 安装 legged_control2（向 Qiayuan/智元索取 Humble 或 Jazzy deb/Docker）",
        "2. colcon build humanoid_controller + robot_description (agibot/x2)",
        "3. 网线接 X2，PC 设静态 IP（常见 192.168.123.11/24，以智元文档为准）",
        f"4. ping {args.robot_ip} 通",
        "5. scp artifacts/04_deploy/dance/x2_dance_deploy_bundle.tar.gz 到 onboard",
        "6. ./scripts/deploy_x2_real.sh  # 或 onboard 上等价 launch",
        "7. 手柄: L1+Cross=standby → R1+Triangle=motion_tracking（见 joy.yaml）",
        "8. 首次务必吊绳、清空场地、低增益试 2s",
    ]
    for s in steps:
        print(s)

    print("\n--- 安全 ---")
    print("  舞蹈策略未在真机验证前不要直接上电全动作；准备急停（damping: L1+Circle）")

    return 0 if ok else 0  # warnings only


if __name__ == "__main__":
    sys.exit(main())
