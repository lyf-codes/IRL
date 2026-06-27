#!/usr/bin/env bash
# 导出 BeyondMimic 策略为 policy.onnx（含 deploy metadata + 内嵌 motion）
# 需 Isaac Sim 启动环境，headless 导出后自动退出，不进入回放循环
set -euo pipefail

BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
IRL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=dance_final_defaults.sh
source "$IRL_ROOT/scripts/dance_final_defaults.sh"

MOTION="${MOTION:-$DANCE_FINAL_MOTION}"
if [[ "$MOTION" != /* ]]; then
  MOTION="$(cd "$(dirname "$MOTION")" && pwd)/$(basename "$MOTION")"
fi

RUN_DIR="${RUN_DIR:-$DANCE_FINAL_RUN}"
CHECKPOINT="${CHECKPOINT:-$DANCE_FINAL_CHECKPOINT}"
PLAY_TASK="${PLAY_TASK:-$DANCE_FINAL_TASK}"
EXPERIMENT_NAME="${EXPERIMENT_NAME:-x2_flat}"
NUM_ENVS="${NUM_ENVS:-1}"
EXPORT_GPU="${EXPORT_GPU:-0}"

# 1=复制到 IRL artifacts/04_deploy/<motion_name>/
COPY_TO_ARTIFACTS="${COPY_TO_ARTIFACTS:-1}"
DEPLOY_NAME="${DEPLOY_NAME:-dance}"
DEPLOY_DIR="${DEPLOY_DIR:-$IRL_ROOT/artifacts/04_deploy/$DEPLOY_NAME}"

export OMNI_KIT_ACCEPT_EULA=YES
export CUDA_VISIBLE_DEVICES="$EXPORT_GPU"

ONNX_SRC="$BM_REPO/logs/rsl_rl/$EXPERIMENT_NAME/$RUN_DIR/exported/policy.onnx"

echo "[export_policy_onnx] GPU=$EXPORT_GPU task=$PLAY_TASK"
echo "[export_policy_onnx] run=$RUN_DIR ckpt=$CHECKPOINT"
echo "[export_policy_onnx] motion=$MOTION"
echo "[export_policy_onnx] output=$ONNX_SRC"
nvidia-smi -L 2>/dev/null || true

if ! conda run --no-capture-output -n beyondmimic python - <<'PY'
import os, sys, glob
import torch
if not torch.cuda.is_available():
    print(f"[ERROR] PyTorch 无法使用 CUDA（CUDA_VISIBLE_DEVICES={os.environ.get('CUDA_VISIBLE_DEVICES', '')!r}）")
    broken = any("??.??" in open(f).read() for f in glob.glob("/proc/driver/nvidia/gpus/*/information"))
    if broken:
        print("  运行诊断：~/work/hy/IRL/scripts/diagnose_cuda_gpus.sh")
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
  --headless \
  --num_envs="$NUM_ENVS" \
  --motion_file "$MOTION" \
  --load_run "$RUN_DIR" \
  --checkpoint "$CHECKPOINT" \
  --export_only \
  "$@"

if [[ ! -f "$ONNX_SRC" ]]; then
  echo "[ERROR] 未找到导出文件: $ONNX_SRC"
  exit 1
fi

echo "[export_policy_onnx] OK: $ONNX_SRC ($(du -h "$ONNX_SRC" | cut -f1))"

if [[ "$COPY_TO_ARTIFACTS" == "1" ]]; then
  mkdir -p "$DEPLOY_DIR"
  cp -f "$ONNX_SRC" "$DEPLOY_DIR/policy.onnx"
  echo "[export_policy_onnx] copied -> $DEPLOY_DIR/policy.onnx"
fi

conda run --no-capture-output -n beyondmimic python - <<PY
import onnx

path = "$ONNX_SRC"
model = onnx.load(path)
meta = {p.key: p.value for p in model.metadata_props}
required = [
    "joint_names",
    "joint_stiffness",
    "joint_damping",
    "default_joint_pos",
    "observation_names",
    "action_scale",
    "anchor_body_name",
    "body_names",
]
missing = [k for k in required if k not in meta]
print("[export_policy_onnx] metadata keys:", ", ".join(sorted(meta)))
if missing:
    print("[WARN] missing metadata:", ", ".join(missing))
    raise SystemExit(1)
print("[export_policy_onnx] metadata check passed")
PY
