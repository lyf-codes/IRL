#!/usr/bin/env bash
# 实时查看训练终端输出（需 train_x2_easy.sh 已启动并写入 train_live.log）
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG="${1:-$ROOT/artifacts/03_train/logs/train_live.log}"
if [[ ! -e "$LOG" ]]; then
  echo "[ERROR] 未找到 $LOG，请先在另一终端运行 ./scripts/train_x2_easy.sh" >&2
  exit 1
fi
echo ">>> tail -f $LOG"
exec tail -f "$LOG"
