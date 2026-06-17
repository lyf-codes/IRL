#!/usr/bin/env bash
# X2 BeyondMimic 续训（分段加长 motion → 全长舞）
#
# 阶段 short  ：~20s  + Easy
# 阶段 medium ：≤40s  + Easy-Medium  (uniform=0.65)
# 阶段 extend ：40s~70s + Easy-Extend (uniform=0.75)  ← 加长必用
# 阶段 full   ：全长   + Easy-Full    (uniform=0.80)
#
# 全长爬坡示例（每步从上一段最佳 ckpt 续训）：
#   40s 已定版: RUN=2026-06-16_16-59-40 CKPT=model_8500.pt
#   2100f → 2400f → 2800f → 3200f → PHASE=full
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
PHASE="${PHASE:-short}"          # short | medium | extend | full
NUM_ENVS="${NUM_ENVS:-2048}"
MAX_ITER="${MAX_ITER:-}"
CUDA_DEV="${CUDA_DEV:-1}"

PREV_RUN="${PREV_RUN:-2026-06-11_10-15-16}"
PREV_CHECKPOINT="${PREV_CHECKPOINT:-model_1000.pt}"

FULL_NPZ="$ROOT/artifacts/03_train/dance/dance.npz"
SHORT_NPZ="$ROOT/artifacts/03_train/dance/dance_short_1000f.npz"
SHORT_FRAMES="${SHORT_FRAMES:-1000}"
MEDIUM_FRAMES="${MEDIUM_FRAMES:-1500}"
SHORT_START="${SHORT_START:-30}"
MEDIUM_NPZ="$ROOT/artifacts/03_train/dance/dance_medium_${MEDIUM_FRAMES}f.npz"
TRIM_PY=(conda run -n beyondmimic python "$ROOT/scripts/trim_motion_npz.py")

export OMNI_KIT_ACCEPT_EULA=YES
export CUDA_VISIBLE_DEVICES="$CUDA_DEV"

echo "[train_x2_easy] 更新 whole_body_tracking（onnx==1.16.1，--no-deps）"
conda run -n beyondmimic pip install "onnx==1.16.1" -q
conda run -n beyondmimic pip install -e "$BM_REPO/source/whole_body_tracking" --no-deps -q

if [[ ! -f "$FULL_NPZ" ]]; then
  echo "[ERROR] 未找到 $FULL_NPZ"
  exit 1
fi

if [[ "$PHASE" == "short" ]]; then
  TASK="Tracking-Flat-X2-Easy-v0"
  MOTION="$SHORT_NPZ"
  MAX_ITER="${MAX_ITER:-10000}"
  if [[ ! -f "$MOTION" ]] || [[ "${REGEN_SHORT_MOTION:-0}" == "1" ]]; then
    "${TRIM_PY[@]}" --input "$FULL_NPZ" --output "$MOTION" \
      --start "$SHORT_START" --num_frames "$SHORT_FRAMES" --force
  fi
  echo "[train_x2_easy] short ${SHORT_FRAMES}f + Easy"
elif [[ "$PHASE" == "medium" ]]; then
  TASK="Tracking-Flat-X2-Easy-Medium-v0"
  MOTION="$MEDIUM_NPZ"
  MAX_ITER="${MAX_ITER:-25000}"
  if [[ ! -f "$MOTION" ]] || [[ "${REGEN_MEDIUM_MOTION:-0}" == "1" ]]; then
    echo "[train_x2_easy] 生成 medium motion: ${MEDIUM_FRAMES}f"
    "${TRIM_PY[@]}" --input "$FULL_NPZ" --output "$MOTION" \
      --start "$SHORT_START" --num_frames "$MEDIUM_FRAMES" --force
  fi
  echo "[train_x2_easy] medium ${MEDIUM_FRAMES}f + Easy-Medium (uniform=0.65)"
elif [[ "$PHASE" == "extend" ]]; then
  TASK="Tracking-Flat-X2-Easy-Extend-v0"
  MOTION="$MEDIUM_NPZ"
  MAX_ITER="${MAX_ITER:-20000}"
  if [[ ! -f "$MOTION" ]] || [[ "${REGEN_MEDIUM_MOTION:-0}" == "1" ]]; then
    echo "[train_x2_easy] 生成 extend motion: ${MEDIUM_FRAMES}f"
    "${TRIM_PY[@]}" --input "$FULL_NPZ" --output "$MOTION" \
      --start "$SHORT_START" --num_frames "$MEDIUM_FRAMES" --force
  fi
  echo "[train_x2_easy] extend ${MEDIUM_FRAMES}f + Easy-Extend (uniform=0.75)"
else
  TASK="Tracking-Flat-X2-Easy-Full-v0"
  MOTION="$FULL_NPZ"
  MAX_ITER="${MAX_ITER:-40000}"
  echo "[train_x2_easy] full dance.npz + Easy-Full (uniform=0.80, ep=120s)"
fi

echo "  task=$TASK"
echo "  motion=$MOTION"
echo "  resume=$PREV_RUN / $PREV_CHECKPOINT"
echo "  num_envs=$NUM_ENVS max_iterations=$MAX_ITER"
nvidia-smi -L 2>/dev/null || true

LOG_DIR="$ROOT/artifacts/03_train/logs"
mkdir -p "$LOG_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG_FILE="${TRAIN_LOG:-$LOG_DIR/train_${STAMP}.log}"
ln -sfn "$(basename "$LOG_FILE")" "$LOG_DIR/train_live.log"
echo "  log=$LOG_FILE  (另一终端: ./scripts/follow_train_log.sh)"

cd "$BM_REPO"
conda run --no-capture-output -n beyondmimic python scripts/rsl_rl/train.py \
  --task="$TASK" \
  --headless \
  --motion_file "$MOTION" \
  --num_envs "$NUM_ENVS" \
  --max_iterations "$MAX_ITER" \
  --load_run "$PREV_RUN" \
  --checkpoint "$PREV_CHECKPOINT" \
  2>&1 | tee "$LOG_FILE"
