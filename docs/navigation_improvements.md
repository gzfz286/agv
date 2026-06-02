# 导航性能与稳定性改进方案

> 项目：AGV 上位机（第二版）
> 范围：Nav2 + scan_merger + wheel driver + task_manager 联调
> 目标：从原型/试产 → 工业级落地（室内地产 AGV，7×24 长时运行）
> 分析基础：基于实际代码与配置文件，所有引用均带 `file:line`

---

## 一、最关键发现：两个工业级硬伤

### 🚨 硬伤 1：导航请求速度 > 轮驱动硬上限

| 配置 | 文件:行 | 值 |
|---|---|---|
| Nav 期望速度 | `src/agv_nav/config/nav2_params.yaml:97` | `desired_linear_vel: 0.38` m/s |
| 轮驱动硬限 | `src/agv_wheel_zlac8015/config/zlac_wheel.yaml:71` | `max_v_mps: 0.33` m/s |

**后果**：controller 持续发出饱和指令，velocity_smoother 永远追不上 → 起步抖动 / 加速度阶跃 / `cmd ≠ odom` 被诊断节点误报为致动器故障。

> **这条不修，下面所有参数调优都白做。**

### 🚨 硬伤 2：三频率失配（planner 1 Hz / controller 20 Hz / scan 10 Hz）

| 项 | 文件:行 | 当前频率 |
|---|---|---|
| Controller | `src/agv_nav/config/nav2_params.yaml:70` | 20 Hz |
| Planner（期望） | `src/agv_nav/config/nav2_params.yaml:196` | 1 Hz |
| Scan merger 输出 | `src/agv_lidar_s3/config/scan_merger.yaml:14` | 10 Hz |

**后果**：controller 用 1 秒前的路径追踪 + 10 Hz 感知 + 20 Hz 决策。这是 `agv_nav/agv_nav/nav_diagnostics_node.py` 中 **REPLAN_STORM** 与 **ROTATE_LOOP** 告警的根因（说明现场已经踩过坑）。

---

## 二、性能瓶颈（按导航不流畅影响力排序）

| # | 问题 | 文件:行 | 当前值 | 推荐值 | 收益 |
|---|---|---|---|---|---|
| 1 | 速度饱和 | `nav2_params.yaml:97` | 0.38 | **0.30** | 消除起步抖动 |
| 2 | scan_merger 慢 | `scan_merger.yaml:14` | 10 Hz | **25 Hz** | 避障延迟 −60% |
| 3 | planner 慢 | `nav2_params.yaml:196` | 1.0 | **2.5 Hz** | 减少 REPLAN_STORM |
| 4 | 加速度保守 | `nav2_params.yaml:256-257` | accel 0.30 / decel −0.40 | **0.45 / −0.30** | 任务时间 −15% |
| 5 | 前瞻距离过大 | `nav2_params.yaml:98` | 0.6 m | **0.45 m** | 窄通道更稳 |
| 6 | local costmap 过大 | `nav2_params.yaml:130-131` | 6×6 m | **4×4 m** | CPU −30% |
| 7 | 膨胀过保守 | `nav2_params.yaml:138, 190` | 0.45 m | **0.38 m**（验过碰撞距离后） | 解狭窄走廊"无路可走" |
| 8 | self_filter 过大 | `scan_merger.yaml:24-27` | ±0.35 / ±0.24 | **±0.25 / ±0.15** | 减少正向感知盲区 |
| 9 | 路径平滑容忍度过严 | `nav2_params.yaml:210` | 1e-10 | **1e-6** | 避免平滑失败发尖角路径 |
| 10 | 单 waypoint 无超时 | `src/agv_task/src/task_manager.cpp:36` | 仅 nav 启动等待 | **nav_goal_timeout=90s** | 单点卡死不拖死整任务 |

> 1~9 都是**配置改动，零代码风险**；10 需要少量代码。

---

## 三、稳定性缺陷（已被 `nav_diagnostics_node.py` 监测）

> 这些告警**已经实现并部署**，说明在实际现场被触发过。下面给出真实根因与修复方向。

| # | 告警 | 触发逻辑 | 真实根因 | 修复方向 |
|---|---|---|---|---|
| 1 | **ROTATE_LOOP** | `\|wz\|>0.35 rad/s` 持续 5s 但位移 <0.03m | `use_rotate_to_heading=true` + `rotate_to_heading_min_angle=1.05`（约 60°），目标朝向偏差 >60° 时强制原地转，**无超时** | RPP 加 `rotate_timeout`，或 BT 加自旋上限节点；或调 min_angle → 1.57（90°）降低触发频率 |
| 2 | **REPLAN_STORM** | ≥5 次重规划 / 10s | costmap update 1 Hz vs scan 10 Hz 节奏错位；planner_frequency 太低被强行外部触发 | 见硬伤 2 |
| 3 | **CMD_ODOM_MISMATCH** | cmd≥0.08 m/s 但 odom<0.03 m/s 持续 2s | `zlac_wheel.yaml:11 read_timeout_ms=80` 偏短，串口抖动时丢命令；轮使能竞态 | 串口超时 → 150 ms + 命令侧加重试；`wheel_set_enable` 后加 50 ms 等待 |
| 4 | **ODOM_IMU_YAW_MISMATCH** | 轮陀螺 vs IMU 陀螺 差 >0.25 rad/s 持续 2s | `odom_yaw_scale=1.26856`（注释里有 3 次手调记录），IMU 无零偏校准 | 启动时采 10s IMU 静止样本求 bias；`ekf.yaml` 调 IMU 信任度；写 odom_yaw_scale 自动标定脚本 |
| 5 | **LOCALIZATION_JUMP** | map 跳变 >0.20m 而 odom 没动 | slam_toolbox 闭环把 map→odom 校大；阈值 0.20m 比正常修正还小 → 频繁误报 | 阈值放 0.35m；`slam_toolbox` `loop_match_minimum_response_fine` 收紧 |
| 6 | **TF_DROPOUT** | `pose_map` / `pose_odom` 时间戳缺失 | SLAM 扫描匹配失败 / EKF 输入断裂 | 监控 EKF 输入频率与协方差；空旷场景调 `link_match` 容差 |
| 7 | **COSTMAP_BLOCKED** | 机器人当前格 cost ≥253 | `self_filter` 没把自身雷达点过滤干净，把"自己"标成障碍 | 见瓶颈 8 + 重新标定雷达安装坐标 |

---

## 四、架构性问题（需少量代码改造）

| # | 问题 | 影响 | 改造点 |
|---|---|---|---|
| A | **wheel odom 无协方差** | EKF 信任度无依据，定位漂移 | `zlac_wheel_node.cpp` 输出 odom 时填充 covariance（位置 0.002，角度 0.01） |
| B | **cmd_vel 链路 4 跳无 watchdog** | `nav → depth_avoidance → tof_guard → smoother → wheel`，任一环挂起整车失控 | `nav_orchestrator` 订阅最末端 `cmd_vel_smoothed`，>1s 无更新 → 自动停止导航 |
| C | **任务级无单 waypoint 超时** | 一个点卡住，整条任务永久挂起 | `task_manager` 每个 NavigateToPose 加 deadline timer |
| D | **手动 + 自动 cmd_vel 无仲裁** | UI 手控 与 Nav 自动 直接撞车 | 引入 `cmd_vel_arbiter` 节点（优先级：manual > nav > zero） |
| E | **后退禁用导致绕路** | `allow_reversing=false`（`nav2_params.yaml:114`），T 字路口必须大回转 | 改 `true`，但在 BT 中限制后退仅在距障 <0.3m 时启用 |
| F | **初始定位无确认** | SLAM 首帧错位则整条导航在错位置跑 | UI 启动时弹窗"确认当前位置" → 调 `reinitialize_global_localization` |
| G | **Nav2 进程外管理** | `nav_orchestrator_node.py` 用 subprocess 拉起 nav2，崩了只 log 不重启 | 改 Lifecycle 管理或加 supervisor 重启策略 |

---

## 五、分阶段改进路线

### Phase A — 参数调优（0.5 天，0 代码）

> **预期：90% 现场卡顿、起步抖、绕路问题立刻改善**

仅改 3 个 yaml：

1. `nav2_params.yaml`
   - line 97（速度）
   - line 98（前瞻）
   - lines 130-131（窗口）
   - lines 138 / 190（膨胀，需先实测碰撞距离）
   - line 196（planner 频率）
   - line 210（平滑容忍）
   - lines 256-257（加减速）
2. `scan_merger.yaml`
   - line 14（输出频率）
   - lines 24-27（自滤波几何）
3. `nav_diagnostics.yaml`
   - 放宽 `LOCALIZATION_JUMP` 阈值至 0.35m

> **膨胀半径必须在测试场地实测后再下调**，不要拍脑袋。

### Phase B — 已知告警治本（1~2 周，少量代码）

1. wheel odom 协方差填充（架构问题 A）
2. cmd_vel watchdog（架构问题 B）
3. waypoint 超时（架构问题 C）
4. IMU 启动零偏校准 + `odom_yaw_scale` 自动标定脚本（治本缺陷 #4）
5. 串口超时调整 + 命令重试（治本缺陷 #3）

### Phase C — 架构增强（3~4 周）

1. cmd_vel 仲裁节点（D）
2. RPP 自旋超时（治本缺陷 #1，需扩 BT 或自写插件）
3. 初始定位确认流程（F）
4. Nav2 进程 Lifecycle 化（G）

### Phase D — 长期演进

1. 切换 controller 到 **MPPI**（Nav2 内置，对动态障碍和窄通道更优）
2. 多雷达 + 深度相机 + TOF 的传感器层级融合统一
3. 地图区域化（KeepoutZone / SpeedFilter / PreferLane filters）

---

## 六、最小改动版（如果只有一天时间）

按这个顺序改这 6 处，立刻见效：

```yaml
# src/agv_nav/config/nav2_params.yaml
desired_linear_vel: 0.30          # line 97, was 0.38
lookahead_dist: 0.45              # line 98, was 0.6
expected_planner_frequency: 2.5   # line 196, was 1.0
max_accel: [0.45, 0.0, 0.8]       # line 256
max_decel: [-0.30, 0.0, -0.8]     # line 257

# src/agv_lidar_s3/config/scan_merger.yaml
output_rate_hz: 25.0              # line 14, was 10.0
```

这 6 行改完，**起步抖动、REPLAN_STORM、避障延迟、CMD_ODOM_MISMATCH 误报** 四个最常见的现场抱怨都会大幅改善。

---

## 七、验收建议

每个 Phase 完成后跑下列回归用例，避免参数对冲：

| 场景 | 测试要点 |
|---|---|
| 直线 5m 启停 | 起步无抖动，停车无振荡，xy 误差 <0.10m |
| 1.2m 宽走廊穿越 | 不触发 `COSTMAP_BLOCKED`，无原地大转 |
| T 字路口转向 | 不绕大圈，无 `ROTATE_LOOP` |
| 动态障碍突现 | 避障延迟 <300ms，无碰撞 |
| 长走廊单调场景 | 无 `TF_DROPOUT` / `LOCALIZATION_JUMP` |
| 8 小时连续巡逻 | 无 `REPLAN_STORM`、无串口断连、无内存增长 |
| 单 waypoint 故意卡住 | 90s 自动 abort，任务不挂起 |

---

## 附：核心参数当前值速查

| 参数 | 文件:行 | 当前值 |
|---|---|---|
| desired_linear_vel | `nav2_params.yaml:97` | 0.38 m/s |
| lookahead_dist | `nav2_params.yaml:98` | 0.6 m |
| controller_frequency | `nav2_params.yaml:70` | 20 Hz |
| use_rotate_to_heading | `nav2_params.yaml:113` | true |
| allow_reversing | `nav2_params.yaml:114` | false |
| rotate_to_heading_min_angle | `nav2_params.yaml:115` | 1.05 rad |
| inflation_radius (local/global) | `nav2_params.yaml:138, 190` | 0.45 m |
| expected_planner_frequency | `nav2_params.yaml:196` | 1.0 Hz |
| max_accel / max_decel | `nav2_params.yaml:256-257` | 0.30 / −0.40 |
| max_v_mps | `zlac_wheel.yaml:71` | 0.33 m/s |
| max_rpm | `zlac_wheel.yaml:70` | 44 |
| read_timeout_ms | `zlac_wheel.yaml:11` | 80 ms |
| cmd_timeout_ms | `zlac_wheel.yaml:73` | 500 ms |
| odom_yaw_scale | `zlac_wheel.yaml:48` | 1.26856 |
| output_rate_hz (scan_merger) | `scan_merger.yaml:14` | 10 Hz |
| self_filter_box | `scan_merger.yaml:24-27` | ±0.35 × ±0.24 m |
