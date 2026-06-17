#!/usr/bin/env bash
# 便捷入口：在项目根目录执行
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CONFIG="${CONFIG:-config/pipeline.yaml}"

if [[ $# -eq 0 ]]; then
  echo "用法:"
  echo "  $0 run [--dry-run] [--from gvhmr] [--to train] [--force]"
  echo "  $0 status"
  echo ""
  echo "示例:"
  echo "  $0 run --dry-run"
  echo "  $0 run --from gmr --to train"
  echo "  CONFIG=my.yaml $0 run"
  exit 1
fi

python -m pipeline.cli -c "$CONFIG" "$@"
