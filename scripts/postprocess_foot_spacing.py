#!/usr/bin/env python3
"""后处理：拉开双脚碰撞体间距，缓解交叉步穿模。"""
from __future__ import annotations

import argparse
import pickle
import sys
from copy import deepcopy
from pathlib import Path

import mujoco as mj
import numpy as np
from scipy.signal import savgol_filter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.config import PipelineConfig  # noqa: E402

FOOT_SPREAD_JOINTS = (
    "left_hip_roll_joint",
    "right_hip_roll_joint",
    "left_ankle_roll_joint",
    "right_ankle_roll_joint",
)


def load_motion(path: Path) -> dict:
    with path.open("rb") as f:
        return pickle.load(f)


def save_motion(path: Path, data: dict) -> None:
    with path.open("wb") as f:
        pickle.dump(data, f)


def set_pose(model: mj.MjModel, data: mj.MjData, motion: dict, frame: int) -> None:
    data.qpos[:3] = motion["root_pos"][frame]
    rot = motion["root_rot"][frame]
    data.qpos[3:7] = rot[[3, 0, 1, 2]]
    data.qpos[7:] = motion["dof_pos"][frame]


def min_foot_geom_distance(model: mj.MjModel, data: mj.MjData) -> float:
    mj.mj_forward(model, data)
    l_body = mj.mj_name2id(model, mj.mjtObj.mjOBJ_BODY, "left_ankle_roll_link")
    r_body = mj.mj_name2id(model, mj.mjtObj.mjOBJ_BODY, "right_ankle_roll_link")
    l_pts, r_pts = [], []
    for gi in range(model.ngeom):
        if model.geom_group[gi] != 3:
            continue
        body = model.geom_bodyid[gi]
        pos = data.geom_xpos[gi]
        if body == l_body:
            l_pts.append(pos)
        elif body == r_body:
            r_pts.append(pos)
    if not l_pts or not r_pts:
        return float("inf")
    l_pts = np.stack(l_pts)
    r_pts = np.stack(r_pts)
    return float(np.linalg.norm(l_pts[:, None, :] - r_pts[None, :, :], axis=-1).min())


def joint_limits(model: mj.MjModel, joint_name: str) -> tuple[float, float]:
    jid = mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, joint_name)
    return float(model.jnt_range[jid, 0]), float(model.jnt_range[jid, 1])


def dof_index_for_joint(model: mj.MjModel, joint_name: str) -> int:
    jid = mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, joint_name)
    return int(model.jnt_qposadr[jid]) - 7


def foot_dof_indices(model: mj.MjModel) -> list[int]:
    return [dof_index_for_joint(model, name) for name in FOOT_SPREAD_JOINTS]


def spread_frame(
    model: mj.MjModel,
    data: mj.MjData,
    dof: np.ndarray,
    *,
    target_sep: float,
    foot_idxs: list[int],
    max_iter: int = 40,
) -> tuple[np.ndarray, float]:
    dof = dof.copy()
    data.qpos[7:] = dof
    best = dof.copy()
    best_d = min_foot_geom_distance(model, data)

    if best_d >= target_sep:
        return best, best_d

    deltas = [
        ("left_hip_roll_joint", 0.04),
        ("right_hip_roll_joint", -0.04),
        ("left_ankle_roll_joint", 0.03),
        ("right_ankle_roll_joint", -0.03),
    ]
    for _ in range(max_iter):
        improved = False
        for jname, delta in deltas:
            idx = dof_index_for_joint(model, jname)
            trial = best.copy()
            lo, hi = joint_limits(model, jname)
            trial[idx] = float(np.clip(trial[idx] + delta, lo, hi))
            data.qpos[7:] = trial
            d = min_foot_geom_distance(model, data)
            if d > best_d:
                best = trial
                best_d = d
                improved = True
                if best_d >= target_sep:
                    return best, best_d
        if not improved:
            break
    return best, best_d


def spread_foot_delta(
    original: np.ndarray,
    adjusted: np.ndarray,
    foot_idxs: list[int],
) -> np.ndarray:
    delta = np.zeros_like(original)
    delta[foot_idxs] = adjusted[foot_idxs] - original[foot_idxs]
    return delta


def apply_delta_blend(
    dof: np.ndarray,
    delta: np.ndarray,
    foot_idxs: list[int],
    blend: float,
) -> np.ndarray:
    out = dof.copy()
    out[foot_idxs] = out[foot_idxs] + delta[foot_idxs] * blend
    return out


def savgol_channels(
    dof_pos: np.ndarray,
    channels: list[int] | None,
    window: int,
    polyorder: int = 2,
) -> np.ndarray:
    if window < 3:
        return dof_pos
    n = len(dof_pos)
    if n < window:
        return dof_pos
    if window % 2 == 0:
        window += 1
    polyorder = min(polyorder, window - 1)
    out = dof_pos.copy()
    idxs = range(dof_pos.shape[1]) if channels is None else channels
    for idx in idxs:
        out[:, idx] = savgol_filter(
            dof_pos[:, idx], window, polyorder, mode="interp"
        )
    return out


def clamp_joint_velocity(dof_pos: np.ndarray, max_vel: float) -> np.ndarray:
    if max_vel <= 0:
        return dof_pos
    out = dof_pos.copy()
    for t in range(1, len(out)):
        step = out[t] - out[t - 1]
        out[t] = out[t - 1] + np.clip(step, -max_vel, max_vel)
    for t in range(len(out) - 2, -1, -1):
        step = out[t] - out[t + 1]
        out[t] = out[t + 1] + np.clip(step, -max_vel, max_vel)
    return out


def enforce_foot_spacing(
    motion: dict,
    model: mj.MjModel,
    data: mj.MjData,
    *,
    target_sep: float,
    foot_idxs: list[int],
    margin_frames: int,
) -> tuple[dict, int]:
    out = motion
    n = len(out["root_pos"])
    fixed = 0

    for fi in range(n):
        original = out["dof_pos"][fi].copy()
        set_pose(model, data, out, fi)
        before = min_foot_geom_distance(model, data)
        if before >= target_sep:
            continue

        set_pose(model, data, out, fi)
        new_dof, _after = spread_frame(
            model,
            data,
            out["dof_pos"][fi],
            target_sep=target_sep,
            foot_idxs=foot_idxs,
        )
        out["dof_pos"][fi] = new_dof
        fixed += 1

        delta = spread_foot_delta(original, new_dof, foot_idxs)
        for off in range(1, margin_frames + 1):
            blend = 0.45 / off
            for nfi in (fi - off, fi + off):
                if 0 <= nfi < n:
                    out["dof_pos"][nfi] = apply_delta_blend(
                        out["dof_pos"][nfi], delta, foot_idxs, blend
                    )

    return out, fixed


def worst_foot_distance(motion: dict, model: mj.MjModel, data: mj.MjData) -> float:
    worst = float("inf")
    for fi in range(len(motion["root_pos"])):
        set_pose(model, data, motion, fi)
        worst = min(worst, min_foot_geom_distance(model, data))
    return worst


def postprocess(
    motion: dict,
    xml_path: Path,
    *,
    target_sep: float,
    margin_frames: int = 5,
    foot_smooth_window: int = 11,
    motion_smooth_window: int = 7,
    max_joint_vel: float = 0.12,
) -> tuple[dict, int, float, float]:
    model = mj.MjModel.from_xml_path(str(xml_path))
    data = mj.MjData(model)
    foot_idxs = foot_dof_indices(model)

    out = deepcopy(motion)
    worst_before = worst_foot_distance(out, model, data)

    out, fixed = enforce_foot_spacing(
        out,
        model,
        data,
        target_sep=target_sep,
        foot_idxs=foot_idxs,
        margin_frames=margin_frames,
    )

    if foot_smooth_window >= 3:
        out["dof_pos"] = savgol_channels(
            np.asarray(out["dof_pos"]),
            foot_idxs,
            foot_smooth_window,
        )

    if motion_smooth_window >= 3:
        out["dof_pos"] = savgol_channels(
            np.asarray(out["dof_pos"]),
            None,
            motion_smooth_window,
        )

    if max_joint_vel > 0:
        out["dof_pos"] = clamp_joint_velocity(
            np.asarray(out["dof_pos"]), max_joint_vel
        )

    # 平滑后可能再次穿模，对不足帧做二次修正（不再向邻帧扩散）
    for fi in range(len(out["root_pos"])):
        set_pose(model, data, out, fi)
        if min_foot_geom_distance(model, data) >= target_sep:
            continue
        new_dof, _ = spread_frame(
            model,
            data,
            out["dof_pos"][fi],
            target_sep=target_sep,
            foot_idxs=foot_idxs,
        )
        out["dof_pos"][fi] = new_dof

    worst_after = worst_foot_distance(out, model, data)
    return out, fixed, worst_before, worst_after


def main() -> int:
    parser = argparse.ArgumentParser(description="拉开双脚碰撞间距")
    parser.add_argument("-c", "--config", default="config/pipeline.yaml")
    parser.add_argument("--motion", type=Path, help="输入 pkl，默认 pipeline 输出")
    parser.add_argument("--output", type=Path, help="输出 pkl，默认覆盖输入")
    parser.add_argument(
        "--target-cm",
        type=float,
        default=10.0,
        help="目标最小碰撞间距（厘米）",
    )
    parser.add_argument("--xml", type=Path, help="MuJoCo 模型路径")
    parser.add_argument(
        "--foot-smooth-window",
        type=int,
        default=None,
        help="足部关节 Savitzky-Golay 窗口（奇数帧）",
    )
    parser.add_argument(
        "--motion-smooth-window",
        type=int,
        default=None,
        help="全身关节平滑窗口，0 关闭",
    )
    parser.add_argument(
        "--max-joint-vel",
        type=float,
        default=None,
        help="单关节每帧最大角速度（弧度），0 关闭",
    )
    args = parser.parse_args()

    cfg = PipelineConfig.load(args.config)
    step_cfg = cfg.raw.get("steps", {}).get("gmr", {})
    motion_path = args.motion or cfg.gmr_output_motion
    output_path = args.output or motion_path
    xml_path = args.xml or Path(cfg.raw["robot"].get("asset_dir", "")) / "x2_ultra_mocap.xml"
    if not xml_path.exists():
        xml_path = Path.home() / "repos/GMR/assets/lingxi_X2/x2_ultra_mocap.xml"

    foot_smooth = (
        args.foot_smooth_window
        if args.foot_smooth_window is not None
        else int(step_cfg.get("foot_spacing_smooth_window", 11))
    )
    motion_smooth = (
        args.motion_smooth_window
        if args.motion_smooth_window is not None
        else int(step_cfg.get("motion_smooth_window", 7))
    )
    max_joint_vel = (
        args.max_joint_vel
        if args.max_joint_vel is not None
        else float(step_cfg.get("motion_max_joint_vel", 0.12))
    )

    motion = load_motion(motion_path)
    processed, fixed, worst_before, worst_after = postprocess(
        motion,
        xml_path,
        target_sep=args.target_cm / 100.0,
        foot_smooth_window=foot_smooth,
        motion_smooth_window=motion_smooth,
        max_joint_vel=max_joint_vel,
    )
    save_motion(output_path, processed)
    print(f"处理帧数: {fixed}/{len(motion['root_pos'])}")
    print(f"碰撞间距: {worst_before*100:.1f}cm -> {worst_after*100:.1f}cm")
    print(
        f"平滑: foot_window={foot_smooth}, all_window={motion_smooth}, "
        f"max_vel={max_joint_vel}"
    )
    print(f"已保存: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
