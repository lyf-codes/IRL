#!/usr/bin/env bash
# Isaac Sim 回放 BeyondMimic 训练策略
# 训练：CUDA_VISIBLE_DEVICES=1 → 2080 Ti
# 回放：CUDA_VISIBLE_DEVICES=0 → 4050（接显示器，带窗口）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=dance_final_defaults.sh
source "$ROOT/scripts/dance_final_defaults.sh"

BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
MOTION="${MOTION:-$DANCE_FINAL_MOTION}"
# play.py 在 BM_REPO 下执行，相对路径会解析错，统一转绝对路径
if [[ "$MOTION" != /* ]]; then
  MOTION="$(cd "$(dirname "$MOTION")" && pwd)/$(basename "$MOTION")"
fi
RUN_DIR="${RUN_DIR:-$DANCE_FINAL_RUN}"
CHECKPOINT="${CHECKPOINT:-$DANCE_FINAL_CHECKPOINT}"
MOTION_START_FRAME="${MOTION_START_FRAME:-0}"  # 0=从舞起；旧版开头弹跳已修
MOTION_END_FRAME="${MOTION_END_FRAME:--2}"     # -2=播完整 motion
DANCE_LEAD_S="${DANCE_LEAD_S:-0}"               # 开舞后 motion 冻结秒数，0=关闭
PLAY_LOOP="${PLAY_LOOP:-0}"                     # 1=循环
NUM_ENVS="${NUM_ENVS:-1}"
PLAY_GPU="${PLAY_GPU:-0}"
PLAY_TASK="${PLAY_TASK:-$DANCE_FINAL_TASK}"

export OMNI_KIT_ACCEPT_EULA=YES
export CUDA_VISIBLE_DEVICES="$PLAY_GPU"

echo "[sim_play_policy] GPU=$PLAY_GPU run=$RUN_DIR ckpt=$CHECKPOINT"
echo "[sim_play_policy] motion=$MOTION start=$MOTION_START_FRAME end=$MOTION_END_FRAME lead=${DANCE_LEAD_S}s loop=$PLAY_LOOP"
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

LOOP_FLAG=()
if [[ "$PLAY_LOOP" == "1" ]]; then
  LOOP_FLAG=(--loop)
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
  --motion_end_frame "$MOTION_END_FRAME" \
  --dance_lead_s "$DANCE_LEAD_S" \
  "${LOOP_FLAG[@]}" \
  "$@"
