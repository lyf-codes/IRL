#!/usr/bin/env bash
# Isaac Sim 回放 BeyondMimic 训练策略
# 训练：CUDA_VISIBLE_DEVICES=1 → 2080 Ti
# 回放：CUDA_VISIBLE_DEVICES=0 → 4050（接显示器，带窗口）
set -euo pipefail

BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
# 默认：40s 中等片段（已验证稳定回放）
MOTION="${MOTION:-$HOME/work/hy/IRL/artifacts/03_train/dance/dance_medium_2000f.npz}"
RUN_DIR="${RUN_DIR:-2026-06-16_16-59-40}"
CHECKPOINT="${CHECKPOINT:-model_8500.pt}"
MOTION_START_FRAME="${MOTION_START_FRAME:-0}"  # 配合 start=30 截取的 npz
NUM_ENVS="${NUM_ENVS:-1}"
PLAY_GPU="${PLAY_GPU:-0}"
PLAY_TASK="${PLAY_TASK:-Tracking-Flat-X2-Easy-Medium-v0}"

export OMNI_KIT_ACCEPT_EULA=YES
export CUDA_VISIBLE_DEVICES="$PLAY_GPU"

echo "[sim_play_policy] GPU=$PLAY_GPU run=$RUN_DIR ckpt=$CHECKPOINT"
echo "[sim_play_policy] motion=$MOTION start_frame=$MOTION_START_FRAME"
nvidia-smi -L 2>/dev/null || true

if ! conda run --no-capture-output -n beyondmimic python - <<'PY'
import os, sys, glob
import torch
idx = os.environ.get("CUDA_VISIBLE_DEVICES", "")
if not torch.cuda.is_available():
    print(f"[ERROR] PyTorch 无法使用 CUDA（CUDA_VISIBLE_DEVICES={idx!r}）")
    broken = any("??.??" in open(f).read() for f in glob.glob("/proc/driver/nvidia/gpus/*/information"))
    if broken:
        print("  根因：2080 Ti 未正常初始化（Video BIOS=??.??），拖垮整块 CUDA。")
        print("  运行诊断：~/work/hy/IRL/scripts/diagnose_cuda_gpus.sh")
    else:
        print("  常见原因：shell 残留 CUDA_VISIBLE_DEVICES=1，或 LD_LIBRARY_PATH 污染")
    sys.exit(1)
print(f"[OK] CUDA device: {torch.cuda.get_device_name(0)}")
PY
then
  exit 1
fi

cd "$BM_REPO"
conda run --no-capture-output -n beyondmimic python scripts/rsl_rl/play.py \
  --task="$PLAY_TASK" \
  --device cuda:0 \
  --num_envs="$NUM_ENVS" \
  --motion_file "$MOTION" \
  --load_run "$RUN_DIR" \
  --checkpoint "$CHECKPOINT" \
  --motion_start_frame "$MOTION_START_FRAME" \
  "$@"
