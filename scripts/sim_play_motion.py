#!/usr/bin/env python3
"""在 MuJoCo 中回放 GMR 重定向动作（仿真验证）。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.config import PipelineConfig  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="MuJoCo 仿真回放重定向动作")
    parser.add_argument("-c", "--config", default="config/pipeline.yaml")
    parser.add_argument("--motion", type=Path, help="动作 pkl，默认读 pipeline 配置")
    parser.add_argument("--robot", help="GMR 机器人 id，默认读 pipeline 配置")
    parser.add_argument("--loop", action="store_true", help="循环播放")
    parser.add_argument("--record", action="store_true", help="录制 mp4（无需盯着窗口）")
    parser.add_argument(
        "--video",
        type=Path,
        help="输出视频路径，默认 artifacts/02_retarget/<motion>/<motion>_sim.mp4",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="尽快播放，不按原 fps 限速",
    )
    args = parser.parse_args()

    cfg = PipelineConfig.load(args.config)
    robot = args.robot or cfg.robot_id
    motion_path = args.motion or cfg.gmr_output_motion
    if not motion_path.exists():
        print(f"[错误] 动作文件不存在: {motion_path}", file=sys.stderr)
        return 1

    video_path = args.video
    if args.record and video_path is None:
        video_path = motion_path.parent / f"{cfg.motion_name}_sim.mp4"

    from general_motion_retargeting import RobotMotionViewer, load_robot_motion

    (
        _motion_data,
        motion_fps,
        motion_root_pos,
        motion_root_rot,
        motion_dof_pos,
        _local_body,
        _link_list,
    ) = load_robot_motion(str(motion_path))

    print(f"机器人: {robot}")
    print(f"动作:   {motion_path}")
    print(f"帧数:   {len(motion_root_pos)} @ {motion_fps} fps")
    if args.record:
        print(f"录制:   {video_path}")

    viewer = RobotMotionViewer(
        robot_type=robot,
        motion_fps=motion_fps,
        camera_follow=True,
        record_video=args.record,
        video_path=str(video_path) if video_path else None,
    )

    try:
        while viewer.viewer.is_running():
            for i in range(len(motion_root_pos)):
                if not viewer.viewer.is_running():
                    break
                viewer.step(
                    motion_root_pos[i],
                    motion_root_rot[i],
                    motion_dof_pos[i],
                    rate_limit=not args.fast,
                )
            if not args.loop:
                break
    finally:
        viewer.close()

    print("回放结束")
    return 0


if __name__ == "__main__":
    sys.exit(main())
