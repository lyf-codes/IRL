#!/usr/bin/env bash
# 将智元灵犀 X2 注册到 GMR（软链接资产，不复制 URDF/mesh）
set -euo pipefail

X2_ASSET_DIR="${X2_ASSET_DIR:-/home/lyf/work/hy/robot_asset/X2}"
GMR_ROOT="${GMR_ROOT:-$HOME/repos/GMR}"
LINK_NAME="lingxi_X2"

if [[ ! -f "$X2_ASSET_DIR/x2_ultra.xml" ]]; then
  echo "[错误] 未找到 X2 MuJoCo 模型: $X2_ASSET_DIR/x2_ultra.xml"
  exit 1
fi

mkdir -p "$GMR_ROOT/assets"
ln -sfn "$X2_ASSET_DIR" "$GMR_ROOT/assets/$LINK_NAME"

echo "==> GMR 资产链接: $GMR_ROOT/assets/$LINK_NAME -> $X2_ASSET_DIR"
echo "==> 机器人 id: $LINK_NAME"
echo "==> 在 config/pipeline.yaml 中设置: robot.gmr_robot_id: $LINK_NAME"
