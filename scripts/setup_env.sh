#!/usr/bin/env bash
# 创建 IRL conda 环境并安装 GVHMR + GMR + 编排器
# 安装顺序：先固定 PyTorch 2.3+cu121，再装 GVHMR 依赖，最后装 GMR
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPOS_DIR="${REPOS_DIR:-$HOME/repos}"
PIP="conda run --no-capture-output -n IRL pip"
PYTORCH_INDEX="--extra-index-url https://download.pytorch.org/whl/cu121"

echo "==> 项目目录: $ROOT"
echo "==> 外部仓库目录: $REPOS_DIR"

# 1. 创建 conda 环境
if conda env list | awk '{print $1}' | grep -qx IRL; then
  echo "==> conda 环境 IRL 已存在"
else
  echo "==> 创建 conda 环境 IRL (Python 3.10)"
  conda env create -f "$ROOT/environment.yml"
fi

# 2. 编排器
echo "==> 安装 IRL 编排器"
$PIP install -r "$ROOT/requirements.txt"

# 3. 克隆仓库
for repo in GMR GVHMR; do
  url="https://github.com/YanjieZe/${repo}.git"
  [[ "$repo" == "GVHMR" ]] && url="https://github.com/zju3dv/GVHMR.git"
  if [[ ! -d "$REPOS_DIR/$repo" ]]; then
    echo "==> 克隆 $repo"
    git clone --depth 1 "$url" "$REPOS_DIR/$repo"
  fi
done

# 4. 先装 PyTorch（GVHMR 指定版本，避免 GMR 拉到 torch 2.12）
echo "==> 安装 PyTorch 2.3.0+cu121"
$PIP install $PYTORCH_INDEX \
  torch==2.3.0+cu121 torchvision==0.18.0+cu121 \
  --retries 10 --timeout 120

# 5. chumpy 需关闭 build isolation
echo "==> 安装 chumpy"
$PIP install --no-build-isolation chumpy==0.70 || \
  $PIP install --no-build-isolation "git+https://github.com/mattloper/chumpy.git"

# 6. GVHMR 其余依赖
echo "==> 安装 GVHMR 依赖"
$PIP install $PYTORCH_INDEX -r "$REPOS_DIR/GVHMR/requirements.txt" --retries 10 --timeout 120
$PIP install -e "$REPOS_DIR/GVHMR"

# 7. GMR（torch 已固定，不会升级）
echo "==> 安装 GMR"
$PIP install -e "$REPOS_DIR/GMR" --retries 10 --timeout 120

mkdir -p "$REPOS_DIR/GVHMR/inputs/checkpoints" "$REPOS_DIR/GVHMR/outputs"

# 8. GVHMR demo 合并视频需要 ffmpeg（imageio-ffmpeg 已随 GVHMR 依赖安装）
echo "==> 配置 ffmpeg"
FFMPEG_BIN="$(conda run -n IRL python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")"
ln -sf "$FFMPEG_BIN" "$HOME/miniconda3/envs/IRL/bin/ffmpeg"

# 9. 更新 pipeline 配置中的仓库路径
python3 - <<PY
from pathlib import Path
import yaml

cfg_path = Path("$ROOT/config/pipeline.yaml")
data = yaml.safe_load(cfg_path.read_text())
data["external_repos"]["gvhmr"] = "$REPOS_DIR/GVHMR"
data["external_repos"]["gmr"] = "$REPOS_DIR/GMR"
cfg_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
print("==> 已更新 config/pipeline.yaml 中的仓库路径")
PY

echo ""
echo "=========================================="
echo "IRL 环境安装完成"
echo "  conda activate IRL"
echo ""
echo "验证："
echo "  conda run -n IRL python -c \"import torch; print(torch.__version__, torch.cuda.is_available())\""
echo ""
echo "还需手动："
echo "  1. GVHMR 权重 + SMPL/SMPLX -> $REPOS_DIR/GVHMR/inputs/checkpoints/"
echo "  2. BeyondMimic (Isaac Lab) 需单独环境"
echo "=========================================="
