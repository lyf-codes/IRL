#!/usr/bin/env bash
# MuJoCo 仿真验证：回放 GMR 重定向动作
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CONFIG="${CONFIG:-config/pipeline.yaml}"

conda run --no-capture-output -n IRL python scripts/sim_play_motion.py -c "$CONFIG" "$@"
