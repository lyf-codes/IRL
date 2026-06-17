#!/usr/bin/env python3
"""GMR 重定向 pkl → BeyondMimic CSV（root xyz + quat xyzw + 31 关节）。"""
from __future__ import annotations

import argparse
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.config import PipelineConfig  # noqa: E402

# 与 X2 URDF / GMR dof_pos 顺序一致
X2_JOINT_NAMES = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "waist_yaw_joint",
    "waist_pitch_joint",
    "waist_roll_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
    "left_wrist_pitch_joint",
    "left_wrist_roll_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "right_wrist_pitch_joint",
    "right_wrist_roll_joint",
    "head_yaw_joint",
    "head_pitch_joint",
]


def pkl_to_csv(motion: dict) -> np.ndarray:
    root_pos = np.asarray(motion["root_pos"], dtype=np.float64)
    root_rot = np.asarray(motion["root_rot"], dtype=np.float64)  # xyzw
    dof_pos = np.asarray(motion["dof_pos"], dtype=np.float64)
    if dof_pos.shape[1] != len(X2_JOINT_NAMES):
        raise ValueError(f"期望 {len(X2_JOINT_NAMES)} 关节，实际 {dof_pos.shape[1]}")
    return np.hstack([root_pos, root_rot, dof_pos])


def main() -> int:
    parser = argparse.ArgumentParser(description="GMR pkl → BeyondMimic CSV")
    parser.add_argument("-c", "--config", default="config/pipeline.yaml")
    parser.add_argument("--motion", type=Path, help="输入 pkl")
    parser.add_argument("--output", type=Path, help="输出 csv")
    args = parser.parse_args()

    cfg = PipelineConfig.load(args.config)
    motion_path = args.motion or cfg.gmr_output_motion
    output_path = args.output or (cfg.train_output_dir / f"{cfg.motion_name}.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with motion_path.open("rb") as f:
        motion = pickle.load(f)

    data = pkl_to_csv(motion)
    np.savetxt(output_path, data, delimiter=",")
    fps = motion.get("fps", 30)
    print(f"帧数: {len(data)} @ {fps} fps")
    print(f"关节数: {len(X2_JOINT_NAMES)}")
    print(f"已保存: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
