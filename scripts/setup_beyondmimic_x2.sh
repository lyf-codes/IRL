#!/usr/bin/env bash
# 将智元 X2 接入 BeyondMimic（whole_body_tracking）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BM_REPO="${BM_REPO:-$HOME/repos/whole_body_tracking}"
X2_ASSET="${X2_ASSET:-/home/lyf/work/hy/robot_asset/X2}"
BM_ASSETS="$BM_REPO/source/whole_body_tracking/whole_body_tracking/assets"

echo "==> BeyondMimic 仓库: $BM_REPO"
if [[ ! -d "$BM_REPO/source/whole_body_tracking" ]]; then
  echo "[错误] 未找到 whole_body_tracking，请先 clone:"
  echo "  git clone https://github.com/HybridRobotics/whole_body_tracking.git $BM_REPO"
  exit 1
fi

echo "==> 链接 X2 资产"
mkdir -p "$BM_ASSETS"
ln -sfn "$X2_ASSET" "$BM_ASSETS/x2_description"
ls -la "$BM_ASSETS/x2_description/x2_ultra_simple_collision.urdf"

echo ""
echo "==> 下一步（需已安装 Isaac Lab 2.1 + Isaac Sim 4.5）"
echo "  conda activate beyondmimic   # 或你的 Isaac Lab 环境名"
echo "  cd $BM_REPO"
echo "  python -m pip install -e source/whole_body_tracking"
echo ""
echo "==> 动作预处理（IRL 项目内）"
echo "  cd $ROOT"
echo "  python scripts/gmr_pkl_to_beyondmimic_csv.py -c config/pipeline.yaml"
echo "  cd $BM_REPO"
echo "  python scripts/csv_to_npz_x2.py --headless \\"
echo "    --input_file $ROOT/artifacts/03_train/dance/dance.csv \\"
echo "    --input_fps 30 --output_fps 50 \\"
echo "    --output_file $ROOT/artifacts/03_train/dance/dance.npz"
echo ""
echo "==> 训练"
echo "  python scripts/rsl_rl/train.py --task=Tracking-Flat-X2-v0 --headless \\"
echo "    --motion_file $ROOT/artifacts/03_train/dance/dance.npz \\"
echo "    --num_envs 2048 --max_iterations 30000 --logger wandb"
echo ""
echo "任务已注册: Tracking-Flat-X2-v0"
