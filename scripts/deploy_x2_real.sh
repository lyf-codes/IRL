#!/usr/bin/env bash
# 智元灵犀 X2 真机 BeyondMimic 部署（humanoid_controller + agibot/x2）
# 前置：onboard/开发机已 colcon build humanoid_controller，且 legged_control2 可用
set -euo pipefail

IRL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POLICY="${POLICY:-$IRL_ROOT/artifacts/04_deploy/dance/policy.onnx}"
START_STEP="${START_STEP:-0}"              # 定稿 23s motion 从第 0 帧开舞
ORG="${ORG:-agibot}"
ROBOT_TYPE="${ROBOT_TYPE:-x2}"
NET_IF="${NET_IF:-}"                       # 智元文档为准，例 eth0；humanoid 部分版本经 ros2_control 硬件插件配置
ROBOT_IP="${ROBOT_IP:-192.168.123.164}"    # 以厂商文档为准
EXT_POS_CORR="${EXT_POS_CORR:-0}"          # 有外部位姿校正(LiDAR odom)时设 1

if [[ ! -f "$POLICY" ]]; then
  echo "[ERROR] 缺少 policy: $POLICY"
  exit 1
fi

if [[ ! -f "$HOME/colcon_ws/install/setup.bash" ]]; then
  echo "[ERROR] 未找到 ~/colcon_ws/install/setup.bash"
  echo "        真机 deploy 与 sim2sim 相同栈：需 humanoid_controller + legged_control2"
  echo "        见: ./scripts/check_x2_deploy_ready.sh"
  exit 1
fi

# shellcheck disable=SC1091
source /opt/ros/humble/setup.bash 2>/dev/null || source /opt/ros/jazzy/setup.bash
# shellcheck disable=SC1091
source "$HOME/colcon_ws/install/setup.bash"

echo "=========================================="
echo " X2 真机 motion tracking deploy"
echo " policy=$POLICY"
echo " start_step=$START_STEP org=$ORG robot=$ROBOT_TYPE"
echo "=========================================="
echo ""
echo "安全确认:"
echo "  [ ] 吊绳/护具已装"
echo "  [ ] 场地清空，急停在手边 (joy: L1+Circle → damping)"
echo "  [ ] 先 standby (L1+Cross)，再 R1+Triangle 切 motion_tracking"
echo ""
read -r -p "确认继续? [y/N] " ans
[[ "${ans,,}" == "y" || "${ans,,}" == "yes" ]] || { echo "已取消"; exit 0; }

if [[ -n "$NET_IF" ]]; then
  echo "[deploy] 网卡 $NET_IF → ping $ROBOT_IP"
  ping -c 1 -W 2 "$ROBOT_IP" || echo "[WARN] ping 失败，请检查网线/IP"
fi

EXTRA=()
[[ "$EXT_POS_CORR" == "1" ]] && EXTRA+=(ext_pos_corr:=true)

# real.launch.py: organization/robot_type/policy_path/start_step
exec ros2 launch humanoid_controller real.launch.py \
  organization:="$ORG" \
  robot_type:="$ROBOT_TYPE" \
  policy_path:="$POLICY" \
  start_step:="$START_STEP" \
  "${EXTRA[@]}" \
  "$@"
