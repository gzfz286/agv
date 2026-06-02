# agv_nav — Nav2 集成

围绕 `nav2_bringup` 的「服务式编排」+ 参数文件 + 地图目录。

## 调用关系

```
UI 按钮 ──> /start_navigation (std_srvs/Trigger)
              │
              v
       nav_orchestrator ──subprocess──> ros2 launch nav2_bringup navigation_launch.py
              │                                params_file:=nav2_params.yaml
              │                                map:=     (slam_toolbox 提供 /map)
              │
              │   actions/topics
              └─ /scan        <── agv_lidar_s3 scan_merger (base_link, 30 m)
                 /odom        <── EKF (agv_slam)
                 /map         <── slam_toolbox localization mode
                 /goal_pose   <── agv_ui (RosBridge::publishNavGoal)
                 /navigate_to_pose action  <── agv_task task_manager
```

任务调度（`agv_task/task_manager`）通过 **NavigateToPose action** 驱动每个航点；
UI 直接发 `/goal_pose` 用于"单次去某点"的手动调试场景。两条路径共用同一个 Nav2 实例。

## 服务

| 服务 | 类型 | 行为 |
|---|---|---|
| `/start_navigation` | `std_srvs/Trigger` | 拉起 Nav2（planner+controller+bt_navigator+costmaps+behaviors+waypoint_follower+velocity_smoother） |
| `/stop_navigation`  | `std_srvs/Trigger` | SIGTERM 整棵子进程树 |

加载地图与启用定位由 `agv_slam` 的 `/load_map` 完成（slam_toolbox localization mode 作为 `/map` 源）。

## 关键参数（`config/nav2_params.yaml`）

| 段 | 值 | 注 |
|---|---|---|
| 机器人 footprint | `robot_radius: 0.30 m` | 圆形；车体若是矩形可改 `footprint` 多边形 |
| 控制器 | `RegulatedPurePursuitController` | 适合差速 AGV，弯道自动减速 |
| 期望线速度 | 0.38 m/s | `velocity_smoother` 限到 ±0.45，直线加速度 0.30 m/s²，轮驱硬限约 0.32 m/s |
| 期望角速度 | 上限 0.8 rad/s | velocity_smoother 限定，原地旋转更平稳 |
| goal_checker | `xy_tol=0.20`, `yaw_tol=3.14` | 点击地图目标按位置点处理，不强制最终朝向 |
| local costmap | 6×6 m rolling | S3 30 m 范围下，留点空间给规划器看远处 |
| obstacle/raytrace range | 30 m | 与 `scan_merger.yaml output_range_max` 对齐 |
| global_costmap layers | static + obstacle + inflation | static_layer 订 `/map`；map_subscribe_transient_local=true |

## 兜底防撞链路

近场兜底防撞不接入 Nav2 costmap，而是作为速度链路保护层：

```text
Nav2 controller -> /cmd_vel_nav
  -> depth_nav_avoidance_node
  -> /cmd_vel_depth_avoid
  -> motion_policy_node
  -> /cmd_vel_motion_policy
  -> tof_safety_guard_node
  -> /cmd_vel_tof_guard
  -> safety_velocity_arbiter_node
  -> /cmd_vel_safe
  -> velocity_smoother
  -> /cmd_vel
```

`tof_safety_guard_node` 订阅 `/tof_safety_state`。前方低于
`stop_distance_m` 时先输出零速度；如果后方 TOF 数据新鲜且距离大于
`release_distance_m`，会以 `reverse_speed_mps` 低速后退
`reverse_duration_s`，随后释放给 Nav2 继续按当前目标重规划。

## 地图目录

`~/agv_ws/maps/` 由 `agv_slam` orchestrator 创建。`save_map`/`load_map` 服务读写
`<name>.pgm/.yaml/.posegraph/.data` 四件套。本包的 `maps/` 子目录留空，
作为打包阶段的样例位置（不要 commit 实地图）。

## 运行流程

```bash
# 1. 启 bringup（含 SLAM 编排、nav 编排，但不直接拉起 nav2）
ros2 launch agv_bringup agv_full.launch.py use_real_hw:=true

# 2. UI -> 「加载地图」 -> 选 ~/agv_ws/maps/floor1.posegraph
#    (内部走 /load_map -> slam_toolbox localization mode)

# 3. UI -> 「启动导航」按钮
#    (内部走 /start_navigation -> nav_orchestrator 拉起 Nav2)

# 4. UI 点图发目标
#    (内部走 publishNavGoal -> /goal_pose -> bt_navigator)
#    或：UI -> 「开始任务」 -> task_manager NavigateToPose action 逐点跑
```

## 调试单点

```bash
# 列 Nav2 暴露的 action
ros2 action list | grep navigate

# 命令行直接发目标到 map 坐标 (3.0, 1.5)
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: 'map'}, pose: {position: {x: 3.0, y: 1.5, z: 0.0}, orientation: {w: 1.0}}}}"

# 看 costmap
ros2 topic echo --no-arr /local_costmap/costmap | head
ros2 run rviz2 rviz2 -d ~/.rviz2/agv_nav.rviz
```

## TODO / 已知边界

- **车体 footprint**：当前是 0.30 m 圆。前后对角挂 S3 后，最大半径有点变。
  量好后可改成多边形（`footprint: "[[0.30,0.20],[0.30,-0.20],...]"`）。
- **Waypoint 自定 tolerance**：`agv_msgs/Waypoint.position_tolerance_m` 与
  `heading_tolerance_rad` 目前只用作日志输出；Nav2 BT 默认使用全局 goal_checker。
  若需要每点不同精度，要换 BT XML 接入 `GoalCheckerSelector`。
- **/map 缺失时启动 Nav2**：global_costmap 的 static_layer 会反复警告。
  实际部署建议：UI 上先加载地图（走 /load_map），再点"启动导航"。
