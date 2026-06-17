#!/usr/bin/env bash
# 查看 BeyondMimic 训练曲线（episode length / top1_bin）
# 用法：RUN=2026-06-16_16-59-40 ./scripts/watch_train_curve.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
PYTHON="${PYTHON:-$HOME/miniconda3/envs/beyondmimic/bin/python3}"

export BM_REPO
export RUN="${RUN:-}"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(conda run -n beyondmimic which python3 2>/dev/null || true)"
fi
if [[ -z "$PYTHON" || ! -x "$PYTHON" ]]; then
  echo "[ERROR] 未找到 beyondmimic python" >&2
  exit 1
fi

exec "$PYTHON" "$ROOT/scripts/watch_train_curve.py"
