#!/usr/bin/env bash
# 打包真机部署资产：policy.onnx + motion npz + metadata
set -euo pipefail

IRL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=dance_final_defaults.sh
source "$IRL_ROOT/scripts/dance_final_defaults.sh"
DEPLOY_DIR="${DEPLOY_DIR:-$IRL_ROOT/artifacts/04_deploy/dance}"
POLICY="${POLICY:-$DEPLOY_DIR/policy.onnx}"
MOTION="${MOTION:-$DANCE_FINAL_MOTION}"
OUT="${OUT:-$DEPLOY_DIR/x2_dance_deploy_bundle}"
START_STEP="${START_STEP:-0}"  # 定稿 23s 从第 0 帧开舞

mkdir -p "$OUT"
[[ -f "$POLICY" ]] || { echo "[ERROR] 缺少 $POLICY，先 export_policy_onnx.sh"; exit 1; }
[[ -f "$MOTION" ]] || { echo "[ERROR] 缺少 $MOTION"; exit 1; }

cp -f "$POLICY" "$OUT/policy.onnx"
cp -f "$MOTION" "$OUT/motion.npz"

conda run --no-capture-output -n beyondmimic python - <<PY
import json, onnx
from pathlib import Path
out = Path("$OUT")
m = onnx.load(str(out / "policy.onnx"))
meta = {p.key: p.value for p in m.metadata_props}
info = {
    "robot": "lingxi_X2 / agibot x2",
    "task": "BeyondMimic MotionTrackingController",
    "policy_file": "policy.onnx",
    "motion_file": "motion.npz",
    "motion_start_frame_hint": "$START_STEP",
    "observation_names": meta.get("observation_names", "").split(","),
    "joint_names": meta.get("joint_names", "").split(","),
    "anchor_body_name": meta.get("anchor_body_name"),
    "body_names": meta.get("body_names", "").split(","),
    "control_rate_hz": 50,
    "notes": [
        "motion 已内嵌 ONNX forward()；motion.npz 供核对/备用",
        "真机需 legged_control2 + humanoid_controller (agibot/x2)",
        "ONNX 31 DOF 含 head；ioai robot_description 默认 28 DOF，需厂商对齐",
    ],
}
(out / "deploy_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"[OK] deploy_info.json ({len(info['joint_names'])} joints)")
PY

tar -czf "${OUT}.tar.gz" -C "$(dirname "$OUT")" "$(basename "$OUT")"
echo "[package] 目录: $OUT"
echo "[package] 压缩包: ${OUT}.tar.gz"
du -h "$OUT/policy.onnx" "${OUT}.tar.gz"
