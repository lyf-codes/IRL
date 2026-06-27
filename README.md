# IRL — 智元灵犀 X2 舞蹈定稿

本仓库保存 **23s 定稿舞蹈** 的 motion、导出策略与真机部署包，以及仿真回放 / ONNX 导出 / 真机 launch 脚本。

训练 checkpoint 不在本仓库内，位于 BeyondMimic 日志目录（见下文「定稿配置」）。

---

## 定稿配置

| 项 | 值 |
|----|-----|
| 机器人 | 智元灵犀 X2（BeyondMimic `Tracking-Flat-X2-Easy-Extend-Loose-v0`） |
| Motion | 23.0s / 1150 帧 @ 50Hz |
| 训练 Run | `2026-06-25_18-24-49` |
| Checkpoint | `model_45500.pt` |
| 控制频率 | 50 Hz（decimation=4，sim dt=0.005） |

默认值集中在 `scripts/dance_final_defaults.sh`，所有脚本通过 `source` 该文件共享配置。

Checkpoint 路径：

```
~/repos/whole_body_tracking/logs/rsl_rl/x2_flat/2026-06-25_18-24-49/model_45500.pt
```

---

## 目录结构

```
IRL/
├── README.md
├── scripts/
│   ├── dance_final_defaults.sh   # 定稿默认值（motion / run / checkpoint / task）
│   ├── sim_play_policy.sh        # Isaac Sim 策略回放
│   ├── export_policy_onnx.sh     # headless 导出 ONNX
│   ├── package_x2_deploy_bundle.sh
│   ├── check_x2_deploy_ready.sh  # 真机前置检查
│   ├── check_x2_deploy_ready.py
│   └── deploy_x2_real.sh         # 真机 ros2 launch
└── artifacts/
    ├── 03_train/dance/
    │   ├── dance_final.npz         # 定稿 reference motion
    │   └── dance_final_meta.json
    └── 04_deploy/dance/
        ├── policy.onnx             # 导出策略（~2.1 MB）
        └── x2_dance_deploy_bundle.tar.gz   # 真机交付压缩包
```

解压 `x2_dance_deploy_bundle.tar.gz` 后包含：

| 文件 | 说明 |
|------|------|
| `policy.onnx` | 策略网络 + deploy metadata + 内嵌 motion |
| `motion.npz` | 与定稿 motion 相同，供核对 / 备用 |
| `deploy_info.json` | 关节名、观测项、控制频率等摘要 |

---

## 环境与安装

本节记录 **本机实测可用** 的软件栈与版本，便于换机复现仿真回放与 ONNX 导出。版本号来自 conda 环境 `beyondmimic`（2026-06 快照）。

### 系统与硬件

| 项 | 要求 / 实测 |
|----|-------------|
| 操作系统 | **Ubuntu 22.04 LTS**（GLIBC ≥ 2.34，Isaac Sim pip 安装需要） |
| GPU | NVIDIA，支持 **CUDA 12.1**；需可用 Vulkan |
| NVIDIA 驱动 | **550.107.02**（本机验证；Windows 上 CUDA 12 需 ≥ 552.86） |
| 磁盘 | Isaac Sim 首次拉取扩展约 **10GB+**；建议预留 30GB |
| 内存 | 建议 **32GB+**（训练时 2048 env 需更大显存/内存） |

### 版本锁定（conda 环境 `beyondmimic`）

| 组件 | 版本 | 说明 |
|------|------|------|
| Python | **3.10.20** | Isaac Lab 要求 3.10 |
| Isaac Sim | **4.5.0.0** | pip 包 `isaacsim-*` |
| Isaac Lab | **2.1.0**（pip 包 `isaaclab` **0.36.21**） | 与 Isaac Sim 4.5 配套 |
| isaaclab-tasks | 0.10.31 | |
| isaaclab-rl | 0.1.4 | |
| isaaclab-assets | 0.2.2 | |
| PyTorch | **2.5.1+cu121** | |
| torchvision | **0.20.1+cu121** | |
| CUDA（PyTorch） | **12.1** | `nvidia-cuda-runtime-cu12` 12.1.105 |
| rsl-rl-lib | **2.3.1** | PPO 训练 / 推理 |
| whole_body_tracking | **0.1.0** | BeyondMimic 扩展（editable 安装） |
| onnx | **1.16.1** | 导出与 metadata 校验 |
| numpy | 1.26.4 | |
| gymnasium | 1.3.0 | |
| hydra-core | 1.3.2 | |
| wandb | 0.27.2 | 训练日志（回放/导出不强制） |
| omniverse-kit | 106.5.0.162521 | Isaac Sim 内核 |

> pip 包小版本可能随时间漂移；若遇兼容问题，优先对齐 **Isaac Sim 4.5.0 + Isaac Lab 2.1.0 + PyTorch 2.5.1 cu121** 这一组。

### 外部仓库与路径

本仓库 **不包含** 仿真与训练代码，依赖以下目录（可按习惯调整，脚本通过环境变量覆盖）：

| 路径 | 用途 |
|------|------|
| `~/repos/whole_body_tracking` | BeyondMimic 源码 + X2 任务 + checkpoint 日志 |
| `~/IsaacLab` | Isaac Lab 源码（可选；pip 安装后用于 `./isaaclab.sh` 辅助） |
| `~/work/hy/robot_asset/X2` | 智元 X2 URDF（需软链到 BM 扩展 assets） |
| `~/colcon_ws` | 真机 ROS2 工作区（humanoid_controller） |

BeyondMimic 中 X2 资产软链（本机示例）：

```bash
ln -sf ~/work/hy/robot_asset/X2 \
  ~/repos/whole_body_tracking/source/whole_body_tracking/whole_body_tracking/assets/x2_description
```

Checkpoint 不在 IRL 仓库内：

```
~/repos/whole_body_tracking/logs/rsl_rl/x2_flat/2026-06-25_18-24-49/model_45500.pt
```

### 安装：仿真 / 导出（`beyondmimic`）

参考 [Isaac Lab 安装文档](https://isaac-sim.github.io/IsaacLab/main/source/setup/installation/index.html)（pip 方式 + Isaac Sim 4.5）。

```bash
# 1. Conda 环境
conda create -n beyondmimic python=3.10 -y
conda activate beyondmimic
pip install --upgrade pip

# 2. PyTorch（CUDA 12.1）
pip install torch==2.5.1 torchvision==0.20.1 \
  --index-url https://download.pytorch.org/whl/cu121

# 3. Isaac Sim 4.5（首次较慢，需接受 EULA）
pip install 'isaacsim[all,extscache]==4.5.0' --extra-index-url https://pypi.nvidia.com

# 4. Isaac Lab 2.1（在 IsaacLab 源码目录）
git clone https://github.com/isaac-sim/IsaacLab.git ~/IsaacLab
cd ~/IsaacLab && git checkout v2.1.0
./isaaclab.sh --install          # 或按官方文档 pip 安装 isaaclab 套件

# 5. BeyondMimic 扩展
git clone https://github.com/HybridRobotics/whole_body_tracking.git ~/repos/whole_body_tracking
# 配置 X2 URDF 软链（见上表）
conda activate beyondmimic
pip install -e ~/repos/whole_body_tracking/source/whole_body_tracking

# 6. 导出专用（与训练脚本一致）
pip install onnx==1.16.1
```

**环境变量（脚本已内置，手动运行时需设置）：**

```bash
export OMNI_KIT_ACCEPT_EULA=YES    # 非交互接受 Isaac Sim EULA
export BM_REPO=~/repos/whole_body_tracking
export CUDA_VISIBLE_DEVICES=0      # 回放/导出默认 GPU 0
```

**安装验证：**

```bash
conda activate beyondmimic

# CUDA
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"

# Isaac Lab
python -c "import isaaclab; print('isaaclab', isaaclab.__version__)"

# BeyondMimic X2 任务
python -c "import whole_body_tracking; print('whole_body_tracking OK')"

# ONNX
python -c "import onnx; print('onnx', onnx.__version__)"

# 快速仿真（可选，首次启动较慢）
cd ~/repos/whole_body_tracking
python scripts/rsl_rl/play.py --help
```

通过后在本仓库运行：

```bash
cd ~/work/hy/IRL
./scripts/sim_play_policy.sh
./scripts/export_policy_onnx.sh
```

### 安装：真机部署栈

| 组件 | 版本 / 说明 |
|------|-------------|
| 操作系统 | **Ubuntu 22.04**（ROS2 Humble）或支持 Jazzy 的版本 |
| ROS2 | **Humble**（优先）或 **Jazzy** |
| legged_control2 | 向 Qiayuan / 智元索取 deb 或 Docker，**无公开 pip 包** |
| humanoid_controller | [motion_tracking_controller](https://github.com/HybridRobotics/motion_tracking_controller) 生态 |
| robot_description | agibot / **x2**（智元 IO-AI 28 DOF URDF） |
| Python（检查用） | `onnx` 用于 `./scripts/check_x2_deploy_ready.sh` |

**编译示例（开发机 / onboard）：**

```bash
# ROS2
source /opt/ros/humble/setup.bash

# 克隆并编译（路径以厂商文档为准）
mkdir -p ~/colcon_ws/src && cd ~/colcon_ws/src
# git clone humanoid_controller、robot_description 等

cd ~/colcon_ws
colcon build --symlink-install --packages-up-to humanoid_controller robot_description
source install/setup.bash
```

**真机 Python 依赖（仅 check 脚本）：**

```bash
conda create -n deploy python=3.10 -y   # 或系统 Python
pip install onnx==1.16.1
```

### DOF 对齐（仿真 → 真机）

ONNX 策略为 **31 DOF**（含 `head_yaw_joint`、`head_pitch_joint`）。智元 IO-AI 默认 URDF 为 **28 DOF**（无头）。上真机前需与厂商确认 ros2_control 关节映射，或采用 head 锁定策略。

---

## 工作流

```mermaid
flowchart LR
    A[dance_final.npz] --> B[sim_play_policy.sh]
    C[checkpoint] --> B
    B --> D{满意?}
    D -->|是| E[export_policy_onnx.sh]
    E --> F[policy.onnx]
    F --> G[package_x2_deploy_bundle.sh]
    G --> H[x2_dance_deploy_bundle.tar.gz]
    H --> I[scp 到 onboard]
    I --> J[deploy_x2_real.sh]
```

### 1. 仿真回放

在 Isaac Sim 窗口中播放定稿 motion + 训练策略：

```bash
./scripts/sim_play_policy.sh
```

常用环境变量：

```bash
# 循环播放
PLAY_LOOP=1 ./scripts/sim_play_policy.sh

# 指定 GPU
PLAY_GPU=0 ./scripts/sim_play_policy.sh

# 只播某一段（帧号，-2 = 播到结尾）
MOTION_START_FRAME=0 MOTION_END_FRAME=-2 ./scripts/sim_play_policy.sh

# 换 checkpoint 做对比
RUN_DIR=2026-06-25_18-24-49 CHECKPOINT=model_45000.pt ./scripts/sim_play_policy.sh
```

额外参数会透传给 `play.py`（例如 `--headless` 无窗口回放）。

### 2. 导出 ONNX

Headless 加载 checkpoint，导出后自动退出（不进入回放循环）：

```bash
./scripts/export_policy_onnx.sh
```

输出：

- 源文件：`~/repos/whole_body_tracking/logs/rsl_rl/x2_flat/<run>/exported/policy.onnx`
- 复制到：`artifacts/04_deploy/dance/policy.onnx`

导出后会校验 ONNX metadata（`joint_names`、`observation_names`、`action_scale` 等）。

### 3. 打包部署包

```bash
./scripts/package_x2_deploy_bundle.sh
```

生成 `artifacts/04_deploy/dance/x2_dance_deploy_bundle/` 及同名 `.tar.gz`。

### 4. 真机前置检查

```bash
./scripts/check_x2_deploy_ready.sh
```

检查 policy 是否存在、ONNX metadata、ROS2 / colcon_ws 是否就绪，并打印联调步骤清单。

### 5. 真机 launch

```bash
# 开发机（已编译 humanoid_controller）
./scripts/deploy_x2_real.sh
```

常用环境变量：

| 变量 | 默认 | 说明 |
|------|------|------|
| `POLICY` | `artifacts/04_deploy/dance/policy.onnx` | 策略路径 |
| `START_STEP` | `0` | motion 起始帧（定稿从第 0 帧开舞） |
| `ORG` | `agibot` | launch 参数 organization |
| `ROBOT_TYPE` | `x2` | launch 参数 robot_type |
| `ROBOT_IP` | `192.168.123.164` | 联调 ping 目标（以厂商文档为准） |
| `EXT_POS_CORR` | `0` | 设为 `1` 启用外部位姿校正 |

**手柄流程**（humanoid_controller 默认）：

1. **L1 + Cross** → standby
2. **R1 + Triangle** → motion_tracking（开始跟舞）
3. **L1 + Circle** → damping（急停）

---

## 策略与 ONNX 说明

- **观测维度**：170（policy 组：`command`、`motion_anchor_pos_b/ori_b`、`base_lin_vel/ang_vel`、`joint_pos/vel`、`actions`）
- **动作维度**：31（关节位置 residual，经 PD 跟踪）
- **Anchor body**：`torso_link`
- **Motion 内嵌**：ONNX `forward()` 含 reference motion 推进；`motion.npz` 为外部备份

重新导出 ONNX 后，若真机已在运行旧策略，需重新 scp 并重启 controller。

---

## 真机联调清单

1. onboard 安装 `legged_control2`（向 Qiayuan / 智元索取 Humble 或 Jazzy 包 / Docker）
2. `colcon build`：`humanoid_controller` + `robot_description`（agibot/x2）
3. 网线连接 X2，PC 设静态 IP（常见 `192.168.123.11/24`，以智元文档为准）
4. `ping 192.168.123.164` 通
5. 拷贝部署包：

   ```bash
   scp artifacts/04_deploy/dance/x2_dance_deploy_bundle.tar.gz user@onboard:/path/
   ```

6. onboard 解压，确认 `policy.onnx` 路径
7. `./scripts/deploy_x2_real.sh` 或等价 `ros2 launch humanoid_controller real.launch.py ...`
8. 首次务必 **吊绳**、清空场地、**低增益试 2s**，确认急停可用后再全片播放

---

## 常见问题

**Q: CUDA 不可用 / 仿真启动失败？**

- 确认 `conda activate beyondmimic` 且 `torch.cuda.is_available()` 为 True
- 检查 shell 是否残留 `CUDA_VISIBLE_DEVICES` 指向无效 GPU
- 多卡机器上回放 / 导出脚本默认使用 GPU 0

**Q: 找不到 checkpoint？**

Checkpoint 在 BeyondMimic 仓库日志中，不在 IRL 仓库。确认路径：

```bash
ls ~/repos/whole_body_tracking/logs/rsl_rl/x2_flat/2026-06-25_18-24-49/model_45500.pt
```

训练 checkpoint 每 500 iter 存一次；若无精确 iter 文件，取最近的 `model_XXXXX.pt`。

**Q: 23s 末段略弱？**

策略主要在 20s 片段上微调，23s 多出的 3s 可能跟踪略松。可在 BeyondMimic 仓库用 `dance_final.npz` 续训后再重新导出。

**Q: 如何覆盖定稿配置？**

编辑 `scripts/dance_final_defaults.sh`，或单次运行时覆盖环境变量：

```bash
DANCE_FINAL_CHECKPOINT=model_45000.pt ./scripts/sim_play_policy.sh
```

---

## 相关开源项目

| 项目 | 链接 |
|------|------|
| BeyondMimic (whole_body_tracking) | https://github.com/HybridRobotics/whole_body_tracking |
| motion_tracking_controller | https://github.com/HybridRobotics/motion_tracking_controller |
| Isaac Lab | https://isaac-sim.github.io/IsaacLab/ |

---

## 安全

舞蹈策略 **未在真机充分验证前**，不要直接上电全动作。

- 首次运行：吊绳、护具、清空场地
- 急停随时可用：**L1 + Circle → damping**
- 先 standby，再切 motion_tracking；异常立即切 damping
