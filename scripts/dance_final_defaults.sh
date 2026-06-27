#!/usr/bin/env bash
# 23s 定稿资产默认值（sim_play / export / deploy 共用）
DANCE_FINAL_ROOT="${DANCE_FINAL_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
DANCE_FINAL_MOTION="${DANCE_FINAL_MOTION:-$DANCE_FINAL_ROOT/artifacts/03_train/dance/dance_final.npz}"
DANCE_FINAL_RUN="${DANCE_FINAL_RUN:-2026-06-25_18-24-49}"
DANCE_FINAL_CHECKPOINT="${DANCE_FINAL_CHECKPOINT:-model_45500.pt}"
DANCE_FINAL_TASK="${DANCE_FINAL_TASK:-Tracking-Flat-X2-Easy-Extend-Loose-v0}"
DANCE_FINAL_FRAMES=1150
DANCE_FINAL_DURATION_S=23.0
