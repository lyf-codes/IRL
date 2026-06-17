#!/usr/bin/env python3
"""Print BeyondMimic training curve summary from tensorboard logs."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

BM_REPO = Path(os.environ.get("BM_REPO", Path.home() / "repos/whole_body_tracking"))
LOG_ROOT = BM_REPO / "logs/rsl_rl/x2_flat"


def main() -> None:
    run = os.environ.get("RUN")
    if not run:
        runs = sorted(LOG_ROOT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True) if LOG_ROOT.is_dir() else []
        run = runs[0].name if runs else ""
    path = LOG_ROOT / run
    if not run or not path.is_dir():
        print(f"[ERROR] 未找到 run: {path}", file=sys.stderr)
        sys.exit(1)

    ea = EventAccumulator(str(path))
    ea.Reload()

    def scalars(tag: str):
        try:
            return ea.Scalars(tag)
        except KeyError:
            return []

    ep = scalars("Train/mean_episode_length")
    rew = scalars("Train/mean_reward")
    tb = scalars("Metrics/motion/sampling_top1_bin")
    if not ep:
        print(f"run={run}: 尚无 tensorboard 数据（训练刚启动？等 1–2 分钟再试）")
        return

    print(f"=== run {run} ===")
    print(f"iters logged: {int(ep[0].step)} - {int(ep[-1].step)}")
    best = max(ep, key=lambda v: v.value)
    print(f"PEAK ep_len: iter {int(best.step)} -> {best.value:.1f}")
    if rew:
        best_r = max(rew, key=lambda v: v.value)
        print(f"PEAK reward: iter {int(best_r.step)} -> {best_r.value:.2f}")
    last_rew = rew[-1].value if rew else 0.0
    print(f"LAST ep_len: {ep[-1].value:.1f}  reward: {last_rew:.2f}")
    if tb:
        print(f"LAST top1_bin: {tb[-1].value:.4f}")

    by = {int(v.step): v.value for v in ep}
    tb_by = {int(v.step): v.value for v in tb}
    for c in [0, 500, 1000, 2000, 4000, 6000, 8000, 10000, 15000, 20000]:
        if c in by:
            extra = f"  top1={tb_by[c]:.3f}" if c in tb_by else ""
            print(f"  iter {c:5d}: ep_len={by[c]:.1f}{extra}")

    last_ep = ep[-1].value
    last_tb = tb[-1].value if tb else 1.0
    motion_frames = int(os.environ.get("MOTION_FRAMES", "0"))
    pass_ep = max(1600, int(motion_frames * 0.80)) if motion_frames > 0 else 1600
    print()
    if last_ep >= pass_ep and last_tb < 0.85:
        print(f"✅ 接近过关：ep_len>={pass_ep} 且 top1_bin<0.85")
    elif last_ep < 100:
        print("⚠️  适应期：ep_len<100，继续观察到 iter 6000")
    elif last_tb > 0.92 and last_ep < pass_ep * 0.3:
        print("🛑 可能失败：top1>0.92 且 ep_len 很低，考虑停训换峰值 ckpt")
    elif last_tb > 0.92:
        print("⚠️  top1_bin>0.92：盯 ep_len 是否还在涨")
    else:
        print("📈 训练中：盯 ep_len 是否持续上升")


if __name__ == "__main__":
    main()
