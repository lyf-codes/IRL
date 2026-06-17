#!/usr/bin/env bash
# Isaac Lab 2.1 + Isaac Sim 4.5（BeyondMimic / X2 训练前置）
# 用法：在本机终端直接运行（不要后台），可实时看到全部输出：
#   bash scripts/setup_isaac_lab.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ISAACLAB_DIR="${ISAACLAB_DIR:-$HOME/IsaacLab}"
CONDA_ENV="${CONDA_ENV:-beyondmimic}"
ISAACLAB_TAG="${ISAACLAB_TAG:-v2.1.0}"
LOG="${LOG:-$ROOT/artifacts/setup_isaac_lab.log}"

mkdir -p "$(dirname "$LOG")"
log() { echo "$@" | tee -a "$LOG"; }
run() { log "+ $*"; "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; }

log "========================================"
log " Isaac Lab 安装日志: $LOG"
log " 开始时间: $(date -Iseconds)"
log "========================================"

export OMNI_KIT_ACCEPT_EULA=YES

# --- 1. 环境检查 ---
log "[1/6] 检查系统依赖..."
ldd --version 2>&1 | head -1 | tee -a "$LOG" || true
nvidia-smi --query-gpu=index,name,memory.total --format=csv,noheader 2>&1 | tee -a "$LOG" || true

if ! command -v cmake >/dev/null; then
  log "[错误] 缺少 cmake，请运行: sudo apt install cmake build-essential"
  exit 1
fi

# --- 2. Conda 环境 ---
log "[2/6] 创建 conda 环境: $CONDA_ENV (Python 3.10)"
if conda env list | awk '{print $1}' | grep -qx "$CONDA_ENV"; then
  log "  环境已存在，跳过 conda create"
else
  conda create -n "$CONDA_ENV" python=3.10 -y 2>&1 | tee -a "$LOG"
fi

# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "$CONDA_ENV"

run python -V
run pip install --upgrade pip wheel setuptools

# --- 3. PyTorch (CUDA 12.1，驱动 550) ---
log "[3/6] 安装 PyTorch 2.5.1 (cu121)..."
run pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu121

# --- 4. Isaac Sim 4.5 ---
log "[4/6] 安装 Isaac Sim 4.5 pip 包（体积大，需耐心等待）..."
run pip install 'isaacsim[all,extscache]==4.5.0' --extra-index-url https://pypi.nvidia.com

# --- 5. Isaac Lab 源码 v2.1.0 ---
log "[5/6] 克隆 Isaac Lab $ISAACLAB_TAG ..."
if [[ ! -d "$ISAACLAB_DIR/.git" ]]; then
  run git clone --depth 1 --branch "$ISAACLAB_TAG" https://github.com/isaac-sim/IsaacLab.git "$ISAACLAB_DIR"
else
  log "  已存在: $ISAACLAB_DIR"
  git -C "$ISAACLAB_DIR" fetch --depth 1 origin tag "$ISAACLAB_TAG" 2>&1 | tee -a "$LOG" || true
  git -C "$ISAACLAB_DIR" checkout "$ISAACLAB_TAG" 2>&1 | tee -a "$LOG" || true
fi

cd "$ISAACLAB_DIR"
log "  安装 Isaac Lab 扩展 + rsl_rl..."
# flatdict 在 pip 隔离构建时会因 pkg_resources 失败，先预装
pip install 'setuptools<81' 2>&1 | tee -a "$LOG" || true
pip install --no-build-isolation flatdict==4.0.1 2>&1 | tee -a "$LOG" || true
./isaaclab.sh --install rsl_rl 2>&1 | tee -a "$LOG"
# 若核心包仍缺失则补装
if ! python -c "import isaaclab" 2>/dev/null; then
  log "  补装 isaaclab 核心包..."
  pip install -e "$ISAACLAB_DIR/source/isaaclab" 2>&1 | tee -a "$LOG"
fi

# --- 6. BeyondMimic 扩展 ---
BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
log "[6/6] 安装 BeyondMimic (whole_body_tracking)..."
if [[ -d "$BM_REPO/source/whole_body_tracking" ]]; then
  run pip install -e "$BM_REPO/source/whole_body_tracking"
  "$ROOT/scripts/setup_beyondmimic_x2.sh" 2>&1 | tee -a "$LOG"
else
  log "  [跳过] 未找到 $BM_REPO，稍后手动: pip install -e source/whole_body_tracking"
fi

# --- 验证 ---
log ""
log "========================================"
log " 验证安装..."
python -c 'import isaaclab; print("isaaclab OK:", isaaclab.__file__)' 2>&1 | tee -a "$LOG"
python -c 'import whole_body_tracking; print("whole_body_tracking OK")' 2>&1 | tee -a "$LOG" || log "whole_body_tracking: 待安装"
log ""
log " 完成时间: $(date -Iseconds)"
log " 激活环境: conda activate $CONDA_ENV"
log " 日志: $LOG"
log "========================================"
