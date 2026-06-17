#!/usr/bin/env bash
# 诊断双 GPU 笔记本上 CUDA 101 / invalid device ordinal
set -uo pipefail

echo "=== nvidia-smi 可见 GPU ==="
nvidia-smi -L 2>&1 || true

echo
echo "=== 驱动识别的全部 GPU（含不可用的）==="
for f in /proc/driver/nvidia/gpus/*/information; do
  [[ -f "$f" ]] || continue
  bus=$(basename "$(dirname "$f")")
  name=$(grep '^Model:' "$f" | sed 's/Model:[[:space:]]*//')
  bios=$(grep '^Video BIOS:' "$f" | sed 's/Video BIOS:[[:space:]]*//')
  echo "  $bus  $name  BIOS=$bios"
done

echo
echo "=== PCI 上的 NVIDIA 设备 ==="
lspci | grep -i nvidia || true

echo
echo "=== PyTorch CUDA（当前 shell）==="
echo "  CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset}"
echo "  LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-unset}"
if command -v python >/dev/null 2>&1; then
  python - <<'PY' 2>&1 || true
import torch
ok = torch.cuda.is_available()
print(f"  torch.cuda.is_available() = {ok}")
if ok:
    print(f"  device0 = {torch.cuda.get_device_name(0)}")
PY
else
  echo "  (未找到 python，请先 conda activate beyondmimic)"
fi

echo
broken=0
while IFS= read -r line; do
  if [[ "$line" == *"??.??"* ]]; then
    broken=1
    break
  fi
done < <(grep -h '^Video BIOS:' /proc/driver/nvidia/gpus/*/information 2>/dev/null || true)

if [[ "$broken" -eq 1 ]]; then
  echo ">>> 诊断：存在 Video BIOS=??.?? 的 GPU（通常 2080 Ti / eGPU 未正常初始化）"
  echo ">>> 这会导致 cuInit 失败，4050 和 2080 都无法被 PyTorch / Isaac Sim 使用。"
  echo
  echo "修复方案（任选其一）："
  echo "  A) 检查 2080 Ti 外接供电/线缆，重启机器"
  echo "  B) 暂时从 PCI 移除故障卡（需 sudo，之后可用 4050）："
  echo "       sudo bash -c 'echo 1 > /sys/bus/pci/devices/0000:22:00.0/remove'"
  echo "     若仍失败，重载驱动："
  echo "       sudo modprobe -r nvidia_uvm nvidia_drm nvidia_modeset nvidia && sudo modprobe nvidia"
  echo "  C) 2080 恢复后，训练用 PLAY_GPU=1 / CUDA_VISIBLE_DEVICES=1，回放窗口用 PLAY_GPU=0"
fi
