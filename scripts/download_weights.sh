#!/usr/bin/env bash
# 下载 GVHMR 推理所需权重（Google Drive 部分）
# SMPL/SMPLX 人体模型需官网注册后手动下载
set -euo pipefail

GVHMR_ROOT="${GVHMR_ROOT:-$HOME/repos/GVHMR}"
GMR_ROOT="${GMR_ROOT:-$HOME/repos/GMR}"
CKPT_ROOT="$GVHMR_ROOT/inputs/checkpoints"

# Google Drive 文件 ID（来自 GVHMR 官方 Drive 文件夹）
declare -A GDRIVE_FILES=(
  ["gvhmr/gvhmr_siga24_release.ckpt"]="1c9iCeKFN4Kr6cMPJ9Ss6Jdc3SZFnO5NP"
  ["hmr2/epoch=10-step=25000.ckpt"]="1X5hvVqvqI9tvjUCb2oAlZxtgIKD9kvsc"
  ["vitpose/vitpose-h-multi-coco.pth"]="1sR8xZD9wrZczdDVo6zKscNLwvarIRhP5"
  ["yolo/yolov8x.pt"]="1_HGm-lqIH83-M1ML4bAXaqhm_eT2FKo5"
  ["dpvo/dpvo.pth"]="1DE5GVftRCfZOTMp8YWF0xkGudDxK0nr0"
)

# 大文件完整性校验（SHA256），防止 gdown 断线后产生损坏文件
declare -A EXPECTED_SHA256=(
  ["vitpose/vitpose-h-multi-coco.pth"]="50e33f4077ef2a6bcfd7110c58742b24c5859b7798fb0eedd6d2215e0a8980bc"
)
declare -A EXPECTED_BYTES=(
  ["vitpose/vitpose-h-multi-coco.pth"]="2549075546"
)
declare -A HF_MIRROR=(
  ["vitpose/vitpose-h-multi-coco.pth"]="https://huggingface.co/camenduru/GVHMR/resolve/main/vitpose/vitpose-h-multi-coco.pth"
)

echo "==> GVHMR 权重目录: $CKPT_ROOT"
mkdir -p "$CKPT_ROOT"/{gvhmr,hmr2,vitpose,yolo,dpvo,body_models/smplx,body_models/smpl}

# 修正旧版脚本产生的嵌套目录
if [[ -d "$CKPT_ROOT/checkpoints" ]]; then
  echo "==> 合并旧下载目录 checkpoints/checkpoints -> checkpoints"
  shopt -s dotglob nullglob
  for item in "$CKPT_ROOT/checkpoints"/*; do
    name="$(basename "$item")"
    if [[ -d "$item" ]]; then
      mkdir -p "$CKPT_ROOT/$name"
      mv -f "$item"/* "$CKPT_ROOT/$name/" 2>/dev/null || true
    else
      mv -f "$item" "$CKPT_ROOT/" 2>/dev/null || true
    fi
  done
  rm -rf "$CKPT_ROOT/checkpoints"
  shopt -u dotglob nullglob
fi

# 安装 gdown
if ! conda run -n IRL python -c "import gdown" 2>/dev/null; then
  echo "==> 安装 gdown"
  conda run -n IRL pip install -q gdown
fi

GDOWN="${GDOWN:-$HOME/miniconda3/envs/IRL/bin/gdown}"
MAX_RETRIES="${MAX_RETRIES:-10}"

verify_file() {
  local rel_path="$1"
  local out_path="$CKPT_ROOT/$rel_path"
  local expected_sha="${EXPECTED_SHA256[$rel_path]:-}"
  local expected_size="${EXPECTED_BYTES[$rel_path]:-}"

  [[ -n "$expected_sha" || -n "$expected_size" ]] || return 0
  [[ -f "$out_path" ]] || return 1

  if [[ -n "$expected_size" ]]; then
    local actual_size
    actual_size="$(stat -c '%s' "$out_path")"
    if [[ "$actual_size" != "$expected_size" ]]; then
      echo "  [损坏] $rel_path 大小不符: ${actual_size} != ${expected_size}"
      return 1
    fi
  fi

  if [[ -n "$expected_sha" ]]; then
    local actual_sha
    actual_sha="$(sha256sum "$out_path" | awk '{print $1}')"
    if [[ "$actual_sha" != "$expected_sha" ]]; then
      echo "  [损坏] $rel_path SHA256 不符"
      return 1
    fi
  fi
  return 0
}

download_one() {
  local rel_path="$1"
  local file_id="$2"
  local out_path="$CKPT_ROOT/$rel_path"
  local out_dir
  out_dir="$(dirname "$out_path")"
  mkdir -p "$out_dir"

  if [[ -f "$out_path" ]]; then
    if verify_file "$rel_path"; then
      echo "  [跳过] 已存在且校验通过: $rel_path"
      return 0
    fi
    echo "  [重下] 已存在但校验失败，删除: $rel_path"
    rm -f "$out_path" "$out_dir"/*.part 2>/dev/null || true
  fi

  echo "  [下载] $rel_path"
  local attempt=1
  while (( attempt <= MAX_RETRIES )); do
    echo "    第 ${attempt}/${MAX_RETRIES} 次尝试..."
    if "$GDOWN" "https://drive.google.com/uc?id=${file_id}" -O "$out_path" --continue --no-cookies; then
      if verify_file "$rel_path"; then
        return 0
      fi
      echo "    下载完成但校验失败，删除后重试..."
      rm -f "$out_path" "$out_dir"/*.part 2>/dev/null || true
    fi
    echo "    失败，10 秒后重试..."
    sleep 10
    ((attempt++))
  done
  echo "  [失败] $rel_path (已重试 ${MAX_RETRIES} 次，可重新运行本脚本续传)"
  return 1
}

echo "==> 逐个下载预训练权重（支持断点续传，中断后重新运行即可）"
failed=0
for rel_path in "${!GDRIVE_FILES[@]}"; do
  download_one "$rel_path" "${GDRIVE_FILES[$rel_path]}" || failed=1
done

echo ""
echo "==> 检查必需文件"
missing=0
check_file() {
  if [[ -f "$1" ]]; then
    echo "  [OK] $1"
  else
    echo "  [缺失] $1"
    missing=1
  fi
}

check_file "$CKPT_ROOT/gvhmr/gvhmr_siga24_release.ckpt"
check_file "$CKPT_ROOT/hmr2/epoch=10-step=25000.ckpt"
check_file "$CKPT_ROOT/vitpose/vitpose-h-multi-coco.pth"
check_file "$CKPT_ROOT/yolo/yolov8x.pt"

echo ""
echo "==> SMPL/SMPLX 人体模型（需手动）"
echo "  1. 注册并下载 SMPL-X: https://smpl-x.is.tue.mpg.de/"
echo "     放到: $CKPT_ROOT/body_models/smplx/SMPLX_NEUTRAL.npz"
echo "  2. 注册并下载 SMPL: https://smpl.is.tue.mpg.de/"
echo "     放到: $CKPT_ROOT/body_models/smpl/SMPL_NEUTRAL.pkl"
echo ""
echo "  GMR 重定向还需: $GMR_ROOT/assets/body_models/smplx/SMPLX_NEUTRAL.pkl"
echo "  固定机位跳舞视频用 -s 参数，dpvo.pth 可选"

if [[ $failed -eq 1 || $missing -eq 1 ]]; then
  echo ""
  echo "[提示] 部分文件未下载完成，重新运行: ./scripts/download_weights.sh"
  if [[ ! -f "$CKPT_ROOT/hmr2/epoch=10-step=25000.ckpt" ]]; then
    echo ""
    echo "hmr2 (2.7GB) 常因 Google Drive 网络不稳定失败，建议浏览器手动下载："
    echo "  https://drive.google.com/file/d/1X5hvVqvqI9tvjUCb2oAlZxtgIKD9kvsc/view"
    echo "  保存到: $CKPT_ROOT/hmr2/epoch=10-step=25000.ckpt"
    part_size="$(find "$CKPT_ROOT/hmr2" -name '*.part' -printf '%s\n' 2>/dev/null | head -1)"
    if [[ -n "${part_size:-}" ]]; then
      echo "  (当前断点缓存约 $(( part_size / 1024 / 1024 )) MB，手动下载完成后可删除 *.part 文件)"
    fi
  fi
  if ! verify_file "vitpose/vitpose-h-multi-coco.pth" 2>/dev/null; then
    echo ""
    echo "vitpose (2.4GB) 损坏或不完整，建议浏览器手动下载（与 hmr2 相同方式）："
    echo "  Google Drive: https://drive.google.com/file/d/1sR8xZD9wrZczdDVo6zKscNLwvarIRhP5/view"
    echo "  HuggingFace:  ${HF_MIRROR[vitpose/vitpose-h-multi-coco.pth]}"
    echo "  保存到: $CKPT_ROOT/vitpose/vitpose-h-multi-coco.pth"
    echo "  期望大小: ${EXPECTED_BYTES[vitpose/vitpose-h-multi-coco.pth]} 字节"
    echo "  期望 SHA256: ${EXPECTED_SHA256[vitpose/vitpose-h-multi-coco.pth]}"
  fi
  exit 1
fi

echo ""
echo "Google Drive 权重下载完成。"
