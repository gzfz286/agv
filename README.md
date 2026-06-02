# AGV 上位机（第二版）— ROS 2 Humble + Qt 6 触屏 UI

10 寸触屏全屏卡片化界面 + ROS 2 节点架构 + 真实硬件驱动。
运行在 Ubuntu 22.04 + ROS 2 Humble。

## 一句话上手

```bash
./remote_setup.sh                                       # 装依赖 + 构建
source /opt/ros/humble/setup.bash && source install/setup.bash

# 全 stub（无硬件，演示用）
ros2 launch agv_bringup agv_full.launch.py

# 真硬件全开（首次部署需先接驱动 + 装依赖，详见各包 README）
ros2 launch agv_bringup agv_full.launch.py use_real_hw:=true

# 灵活组合：真轮 + stub 雷达 + stub 相机
ros2 launch agv_bringup agv_full.launch.py \
    use_real_wheel:=true use_real_lidar:=false use_real_camera:=false
```

## 包清单

| 包 | 状态 | 说明 |
|---|---|---|
| `agv_msgs`         | ✅ | 自定义 msg/srv |
| `agv_ui`           | ✅ | Qt 6 浅色卡片化触屏 UI |
| `agv_task`         | ✅ | 任务调度器 + 9 种动作 |
| `stub_drivers`     | ✅ | 4 个 stub 节点（fallback） |
| `agv_wheel_zlac8015` | ✅ | ZLAC8015D RS485 真实驱动（完整实现） |
| `rplidar_ros`      | ✅ **NEW** | Slamtec 官方 ROS2 驱动（A1/A2/A3/S1/S2/S3/T1/C1） |
| `agv_lidar_s3`     | ✅ **NEW** | 双 S3 雷达 bringup（前左+后右对角）+ scan_merger |
| `agv_lidar_m10`    | ⚠️ 保留 | 已被 S3 取代，bringup 不再 include；保留代码作回退 |
| `agv_camera_orbbec` | 🔄 launch 包装 | OrbbecSDK_ROS2 单独安装 |
| `agv_bringup`      | ✅ | 顶层 launch 含 use_real_hw 开关 |
| `agv_canopen_wheel`| 🔄 占位 | 弃用（改用 RS485） |
| `agv_mcu_bridge`   | ✅ | AMKN8638 JSON 串口桥（仓门舵机 + 推杆电机） |
| `agv_slam`         | ✅ | slam_toolbox（async mapping + localization 服务式切换） |
| `agv_nav`          | ✅ | Nav2 编排（NavigateToPose action 接入 task_manager） |

## 真实硬件首次部署清单

按顺序做：

**1. 部署工程**
```powershell
# Windows 端
.\deploy_to_target.ps1
```

**2. 装系统依赖**
工控机已经在 P1 装过；P2 加了几个包，跑：
```bash
ssh ok@192.168.4.26
cd ~/agv_ws
./scripts/install_deps.sh
```

**3. 配置串口设备别名**（强烈推荐）
插上所有 USB 串口设备后跑：
```bash
udevadm info -a -n /dev/ttyUSB0 | grep -E "idVendor|idProduct|KERNELS"
```
看清每个设备的 VID/PID 和 USB 总线位置。两台 S3 共享 VID:PID（CP210x），靠 `KERNELS=="*1-X*"` 区分前后雷达 — 编辑 `scripts/99-agv-serial.rules` 把 `KERNELS` 后缀改成你实际插的 USB 口。然后：
```bash
./scripts/install_udev.sh
ls -l /dev/agv_*    # 确认: agv_wheel agv_mcu agv_lidar_front agv_lidar_rear
```

**4. 接入 ZLAC8015D 轮毂驱动器**
- 接好 RS485 总线（A/B 接对应端子，地线接 SGND）
- 给驱动器 24-48V 供电（通常 24V Li-ion）
- 测试通讯：
```bash
source install/setup.bash
ros2 run agv_wheel_zlac8015 zlac_probe /dev/agv_wheel
# 应该看到: bus_voltage 数值，速度反馈 0.00 m/s（电机不转）
```
确认能正常通讯后再启动整套。

**5. 校准机械参数**
编辑 `src/agv_wheel_zlac8015/config/zlac_wheel.yaml`：
- `wheel_radius_m` 用卡尺量轮子半径
- `wheel_base_m` 量两轮中心距
- `left_invert/right_invert` 试跑 cmd_vel（线速度 0.1 m/s）看车是不是真往前走，方向反了就翻这两个 bool

**6. 启动**
```bash
ros2 launch agv_bringup agv_full.launch.py use_real_wheel:=true
```

UI 上电量卡片现在会显示**真实电池电压**（来自驱动器母线电压），位置卡片会显示**真实里程计**坐标（来自电机编码器）。

## ROS 话题/服务（含 P2 新增）

| 话题/服务 | 类型 | 来源（P1 / P2） |
|---|---|---|
| `/scan` | sensor_msgs/LaserScan | stub_lidar / **agv_lidar_s3** scan_merger（双 S3 合并，base_link 帧） |
| `/scan_front` | sensor_msgs/LaserScan | **agv_lidar_s3** 前雷达原始扫描（laser_front_link） |
| `/scan_rear`  | sensor_msgs/LaserScan | **agv_lidar_s3** 后雷达原始扫描（laser_rear_link） |
| `/goal_pose`  | geometry_msgs/PoseStamped | UI → Nav2 bt_navigator（手动指点导航） |
| `/navigate_to_pose` (action) | nav2_msgs/NavigateToPose | **agv_task** → Nav2（任务式逐点导航） |
| `/start_navigation` `/stop_navigation` | std_srvs/Trigger | UI → **agv_nav** orchestrator |
| `/imu/data` | sensor_msgs/Imu | stub_imu |
| `/odom` | nav_msgs/Odometry | stub_wheel / **zlac_wheel** |
| `/cmd_vel` | geometry_msgs/Twist | UI/Nav → wheel |
| `/robot_pose` | geometry_msgs/Pose2D | wheel → UI |
| `/battery_state` | agv_msgs/BatteryState | stub_mcu / **zlac_wheel**（母线电压换算） |
| `/wheel_emergency_stop` | std_srvs/Trigger | UI → **zlac_wheel** |
| `/wheel_clear_alarm` | std_srvs/Trigger | UI → **zlac_wheel** |
| `/diagnostics_zlac` | diagnostic_msgs/DiagnosticArray | **zlac_wheel** |
| `/camera/depth/image_raw` | sensor_msgs/Image | **orbbec_camera**（present:=true） |
| `/camera/color/image_raw` | sensor_msgs/Image | **orbbec_camera** |
| `/camera/depth/points` | sensor_msgs/PointCloud2 | **orbbec_camera** |
| 其他 | 同 P1 | 同 P1 |

## 后续路线

- **P2.1** — 接入真实雷达 ✅（已替换为双 Slamtec S3，对角安装）
- **P3** — 接入 AMKN8638 串口 ✅（JSON 行协议，仓门/推杆动作）
- **P4** — slam_toolbox 建图 ✅（mapping + localization 服务式切换）
- **P5** — Nav2 导航 ✅（task_manager 接 NavigateToPose；详见 [agv_nav/README.md](src/agv_nav/README.md)）
- **P6** — 真实硬件全联调

## 电装 AGV 取放样项目

电装项目对外兼容 `AGV 控制系统 API V1.4`。调度系统通过 `/api/v1/agv/tasks` 下发 `MOVE`、`PICK`、`UNLOAD` 步骤式任务；调度系统不直接调用箱体 `door/slot/xyz` 底层动作。

当前提交范围是 API/status foundation；实际导航联动、下位机动作序列、Qt 设置页和手动测试页在后续计划中实现。

电装项目实际箱体为 7 个真实仓位。对外状态接口为了兼容 V1.4 的 `cabins[]` 结构，返回 1-7 真实仓位和第 8 个虚拟禁用仓。`targetCabin` 与 `sourceCabin` 只接受 1-7。

下位机必须在 `E:\项目\电装项目\下位机` 内独立修改。不要修改原地产项目：

- `E:\项目\地产机器人\上位机(第二版)`
- `E:\项目\地产机器人\下位机(FreeRTOS)\...`
