# IRL — 从人类跳舞视频到人形机器人真机

将单条人类跳舞 MP4 视频，串联为可复现的端到端流水线：

**MP4 → GVHMR（3D 人体）→ GMR（重定向到机器人）→ BeyondMimic / TWIST（RL 训练）→ 真机部署**

本项目本身是一个**编排框架**，负责统一配置、步骤调度与产物管理；核心算法能力来自各开源子项目。

---

## 流水线概览

```mermaid
flowchart LR
    A[跳舞 MP4] --> B[GVHMR]
    B --> C[GMR]
    C --> D[Isaac Lab RL 训练]
    D --> E[真机部署]
```

| 步骤 | 工具 | 作用 | 主要输出 |
|------|------|------|----------|
| `gvhmr` | [GVHMR](https://github.com/zju3dv/GVHMR) | 从单目视频恢复 3D 人体运动 | `hmr4d_results.pt` |
| `gmr` | [GMR](https://github.com/YanjieZe/GMR) | 重定向到人形机器人关节轨迹 | `*.pkl` |
| `train` | [BeyondMimic](https://github.com/HybridRobotics/whole_body_tracking) 或 [TWIST](https://github.com/YanjieZe/TWIST) | 仿真中 RL 运动跟踪 | checkpoint / wandb run |
| `deploy` | [motion_tracking_controller](https://github.com/HybridRobotics/motion_tracking_controller) 或 TWIST deploy | 生成真机启动脚本 | `launch_*.sh` |

---

## 项目结构

```
IRL/
├── config/
│   └── pipeline.yaml          # 总配置
├── data/
│   └── dance.mp4              # 输入视频（自行放置）
├── pipeline/
│   ├── cli.py                 # 命令行入口
│   ├── config.py
│   ├── runner.py
│   └── steps/                 # gvhmr / gmr / train / deploy
├── scripts/
│   ├── run_pipeline.sh        # 便捷启动脚本
│   └── sim_play_motion.sh     # MuJoCo 仿真回放（验证重定向动作）
├── artifacts/                 # 中间产物（自动生成）
└── requirements.txt
```

---

## 前置依赖

### 1. 克隆外部仓库

```bash
mkdir -p ~/repos && cd ~/repos

git clone https://github.com/zju3dv/GVHMR.git
git clone https://github.com/YanjieZe/GMR.git
git clone https://github.com/HybridRobotics/whole_body_tracking.git
git clone https://github.com/HybridRobotics/motion_tracking_controller.git
git clone https://github.com/YanjieZe/TWIST.git   # 可选，切换训练后端时用
```

然后在 `config/pipeline.yaml` 的 `external_repos` 中填写实际路径。

### 2. 各步骤环境（建议独立 conda 环境）

| 步骤 | 推荐环境 | 核心依赖 |
|------|----------|----------|
| GVHMR | `gvhmr` | PyTorch、SMPL-X、GVHMR 官方安装说明 |
| GMR | `gmr` | MuJoCo、GMR 依赖 |
| 训练（默认） | `beyondmimic` | **Isaac Sim 4.5 + Isaac Lab 2.1 + RSL-RL** |
| 训练（备选） | `twist` | Isaac Gym + `legged_gym` |
| 部署 | `deploy` | ROS2（BeyondMimic）或 Unitree SDK2（TWIST） |

> **默认训练后端 BeyondMimic 基于 Isaac Lab**，不是 Isaac Gym。  
> 安装参考：[Isaac Lab 官方文档](https://isaac-sim.github.io/IsaacLab/main/source/setup/installation/index.html)

### 3. 安装本编排器

```bash
cd /path/to/IRL
pip install -r requirements.txt
```

---

## 快速开始

### 1. 准备视频

将跳舞视频放到 `data/dance.mp4`，或在 `config/pipeline.yaml` 中修改 `input.video`。

拍摄建议：全身入画、固定机位、30fps+、少遮挡；原地跳舞比大范围移动更利于单目重建。

### 2. 修改配置

编辑 `config/pipeline.yaml`，至少确认：

```yaml
input:
  video: ./data/dance.mp4

external_repos:
  gvhmr: ~/repos/GVHMR
  gmr: ~/repos/GMR
  beyondmimic: ~/repos/whole_body_tracking

robot:
  gmr_robot_id: unitree_g1   # 或你已在 GMR 注册的机器人 id

steps:
  train:
    backend: beyondmimic
    beyondmimic:
      wandb_entity: your_wandb_entity   # 必填
```

### 3. 干跑（只打印命令，不执行）

```bash
./scripts/run_pipeline.sh run --dry-run
```

### 4. 分步执行

```bash
# 视频感知 + 重定向
./scripts/run_pipeline.sh run --to gmr

# 仅训练
./scripts/run_pipeline.sh run --from train --to train

# 全流程（deploy 默认关闭）
./scripts/run_pipeline.sh run

# 查看产物状态
./scripts/run_pipeline.sh status
```

等价的 Python 调用：

```bash
python -m pipeline.cli run --dry-run
python -m pipeline.cli run --from gmr --to train -c config/pipeline.yaml
python -m pipeline.cli status
```

---

## 产物目录

以视频 `dance.mp4` 为例，默认 `motion_name = dance`：

```
artifacts/
├── 01_gvhmr/dance/hmr4d_results.pt
├── 02_retarget/dance/
│   ├── dance.pkl              # 机器人参考轨迹
│   ├── dance.mp4              # GMR 预览视频（如有）
│   └── retarget_meta.json
├── 03_train/dance/
│   └── train_meta.json
├── 04_deploy/dance/
│   ├── launch_beyondmimic.sh  # 或 launch_twist.sh
│   └── deploy_meta.json
└── dance/manifest.yaml        # 流水线执行记录
```

某步输出已存在时会自动跳过；强制重跑加 `--force`。

---

## 各步骤说明

### GVHMR — 视频 → 3D 人体

调用 GVHMR 官方 demo：

```bash
python tools/demo/demo.py --video=<your.mp4> -s
```

输出 `hmr4d_results.pt`，并复制到 `artifacts/01_gvhmr/`。

### GMR — 3D 人体 → 机器人轨迹

调用 GMR 官方脚本（带 `--save_path`）：

```bash
python scripts/gvhmr_to_robot.py \
  --gvhmr_pred_file <hmr4d_results.pt> \
  --robot unitree_g1 \
  --save_path <output.pkl> \
  --record_video
```

> GMR 默认会打开 MuJoCo 可视化窗口逐帧重定向。无显示器环境需配置虚拟显示或修改 GMR 为 headless。

自定义 URDF：在 [GMR](https://github.com/YanjieZe/GMR) 中注册机器人后，将 `robot.gmr_robot_id` 改为对应 id。

### 仿真验证 — MuJoCo 回放

GMR 完成后，用 MuJoCo 交互式回放 `dance.pkl`，检查脚是否着地、关节是否超限、动作是否自然。机器人 id 与动作路径自动读取 `config/pipeline.yaml`。

**交互式回放（推荐）：**

```bash
cd /path/to/IRL
./scripts/sim_play_motion.sh
```

会打开 MuJoCo 窗口，按原 fps 播放当前 `robot.gmr_robot_id` 对应的动作；关闭窗口即结束。

常用选项：

```bash
# 循环播放
./scripts/sim_play_motion.sh --loop

# 快速过一遍（不限速）
./scripts/sim_play_motion.sh --fast

# 录制仿真视频
./scripts/sim_play_motion.sh --record
# 默认输出: artifacts/02_retarget/<motion_name>/<motion_name>_sim.mp4
```

验证时建议关注：脚是否滑步、膝/髋是否接近限位、大幅手臂动作时肩肘是否自然、躯干是否稳定。

### Train — RL 运动跟踪

**默认：BeyondMimic（Isaac Lab）**

1. 在 Isaac Lab 环境中安装扩展：

   ```bash
   cd ~/repos/whole_body_tracking
   python -m pip install -e source/whole_body_tracking
   ```

2. 将 GMR 的 `.pkl` 转为 NPZ 并注册到 WandB（具体脚本以 BeyondMimic 仓库为准）

3. 训练示例：

   ```bash
   python scripts/rsl_rl/train.py \
     --task=Tracking-Flat-G1-v0 \
     --registry_name {org}-org/wandb-registry-motions/{motion_name} \
     --headless --logger wandb
   ```

**备选：TWIST（Isaac Gym）**

在 config 中设置 `steps.train.backend: twist`，使用 `legged_gym` 训练流程。

### Deploy — 真机部署

deploy 步骤**不自动阻塞运行**，而是生成启动脚本到 `artifacts/04_deploy/`。

启用前在 config 中：

```yaml
steps:
  deploy:
    enabled: true
    backend: beyondmimic   # 或 twist
    beyondmimic:
      policy_path: /path/to/policy.onnx
```

- **BeyondMimic**：依赖 ROS2 + `motion_tracking_controller`
- **TWIST**：需两个终端分别启动低层策略与高层动作库；机器人先进入开发模式（L2+R2）

---

## 配置参考

### 切换训练后端

```yaml
steps:
  train:
    backend: beyondmimic   # Isaac Lab（推荐）
    # backend: twist       # Isaac Gym（备选）
```

### Conda 环境

```yaml
runtime:
  use_conda: true   # 各步骤通过 conda run -n <env> 执行

steps:
  gvhmr:
    conda_env: gvhmr
  gmr:
    conda_env: gmr
  train:
    conda_env: beyondmimic
```

### 指定配置文件

```bash
CONFIG=my_dance.yaml ./scripts/run_pipeline.sh run
```

---

## 常见问题

**Q: 训练是不是 Isaac Lab？**  
A: 默认 `backend: beyondmimic` 使用 **Isaac Lab 2.1 + Isaac Sim 4.5**。`backend: twist` 才是 Isaac Gym。

**Q: 单目跳舞视频效果差怎么办？**  
A: 瓶颈通常在 GVHMR 3D 恢复和 GMR 重定向，而非 RL。可尝试：固定机位、提高分辨率、同一动作多拍几条、有条件时使用多视角。

**Q: GMR 的 pkl 怎么给 BeyondMimic 用？**  
A: 需按 [whole_body_tracking](https://github.com/HybridRobotics/whole_body_tracking) 的预处理流程转为 NPZ 并上传 WandB registry。`pipeline/steps/train.py` 中的预处理命令需与你本地 BeyondMimic 版本对齐。

**Q: 某步失败了怎么续跑？**  
A: 修复问题后从该步重跑，例如 `./scripts/run_pipeline.sh run --from gmr --force`。

---

## 相关开源项目

| 项目 | 链接 |
|------|------|
| GVHMR | https://github.com/zju3dv/GVHMR |
| GMR | https://github.com/YanjieZe/GMR |
| BeyondMimic | https://github.com/HybridRobotics/whole_body_tracking |
| motion_tracking_controller | https://github.com/HybridRobotics/motion_tracking_controller |
| TWIST | https://github.com/YanjieZe/TWIST |
| 人形学习资源合集 | https://github.com/YanjieZe/awesome-humanoid-robot-learning |

---

## License

本编排框架代码可自由使用。各外部子项目请遵循其各自的开源协议。
