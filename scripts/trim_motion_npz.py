#!/usr/bin/env python3
"""裁剪 BeyondMimic motion NPZ（按帧范围截取子片段）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

ARRAY_KEYS = (
    "joint_pos",
    "joint_vel",
    "body_pos_w",
    "body_quat_w",
    "body_lin_vel_w",
    "body_ang_vel_w",
)


def find_stable_start_frame(data: np.lib.npyio.NpzFile, search: int = 500, vel_threshold: float = 1.0) -> int:
    """First frame whose joint speed norm is below *vel_threshold* (rad/s)."""
    total = data["joint_pos"].shape[0]
    search = min(search, total)
    vel = np.linalg.norm(data["joint_vel"][:search], axis=1)
    stable = np.where(vel < vel_threshold)[0]
    if len(stable) == 0:
        return 0
    return int(stable[0])


def main() -> None:
    parser = argparse.ArgumentParser(description="Trim a motion .npz for shorter RL training.")
    parser.add_argument("--input", type=Path, required=True, help="Source dance.npz")
    parser.add_argument("--output", type=Path, required=True, help="Output path")
    parser.add_argument("--start", type=int, default=0, help="Start frame (inclusive)")
    parser.add_argument(
        "--auto-stable-start",
        action="store_true",
        help="Override --start with the first low-velocity frame (safe playback/training entry).",
    )
    parser.add_argument(
        "--stable-vel-threshold",
        type=float,
        default=1.0,
        help="Joint speed norm threshold (rad/s) used with --auto-stable-start.",
    )
    parser.add_argument("--num_frames", type=int, default=1000, help="Number of frames to keep")
    parser.add_argument("--force", action="store_true", help="Overwrite output even if it already exists.")
    args = parser.parse_args()

    if args.output.exists() and not args.force:
        raise SystemExit(f"Output exists: {args.output} (pass --force to overwrite)")

    data = np.load(args.input)
    total = data["joint_pos"].shape[0]
    start = args.start
    if args.auto_stable_start:
        start = find_stable_start_frame(data, vel_threshold=args.stable_vel_threshold)
        vel = float(np.linalg.norm(data["joint_vel"][start]))
        print(f"[INFO] auto-stable-start: frame {start} (joint_vel norm={vel:.3f})")
    start = max(0, min(start, total - 1))
    end = min(total, start + args.num_frames)
    if end <= start:
        raise SystemExit(f"Invalid range: start={start}, num_frames={args.num_frames}, total={total}")

    out: dict[str, np.ndarray] = {"fps": data["fps"]}
    for key in ARRAY_KEYS:
        out[key] = data[key][start:end]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez(args.output, **out)
    fps = float(np.asarray(data["fps"]).reshape(-1)[0])
    duration = (end - start) / fps
    print(f"[OK] {args.input.name} [{start}:{end}) -> {args.output}")
    print(f"     frames={end - start}, fps={fps:.1f}, duration={duration:.1f}s")


if __name__ == "__main__":
    main()
