# 深度相机速度链避障设计

日期：2026-05-13

## 背景

第二版上位机已经具备稳定的建图、地图加载、导航编排和双 S3 激光雷达局部避障能力。当前需求是在不改变建图和导航主链路的前提下，增加深度相机近距离避障能力，并尽量复用旧项目 `E:\项目\地产机器人\上位机` 中已经验证过的 Orbbec 深度相机启动方式和深度避障逻辑。

本次选择先不把深度相机接入 Nav2 `local_costmap`。深度相机只作为速度输出链路上的近距离保护层使用，避免深度噪声、相机 TF 偏差或 USB 抖动直接污染 Nav2 局部代价地图。

## 目标

1. 保持现有建图、定位、地图加载和 Nav2 参数行为不变。
2. 复用旧项目中的 Orbbec 深度相机启动配置和深度避障核心逻辑。
3. 在导航速度链中增加深度相机主动减速、轻微避让和急停能力。
4. 相机不可用、深度帧超时或功能关闭时，默认透传原有速度命令，恢复到当前激光导航行为。
5. 将功能部署到目标机 `ok@192.168.0.120`，完成构建和基础运行校验。

## 非目标

1. 本次不接入 Nav2 `local_costmap`。
2. 本次不接入 Nav2 `global_costmap`。
3. 本次不调整现有建图、定位、激光雷达、任务点和导航目标逻辑。
4. 本次不改变现有轮毂驱动最终订阅 `/cmd_vel` 的执行接口。
5. 本次不承诺工业安全认证级防护能力，深度避障是运行保护增强层。

## 总体方案

采用“速度链夹层”方案：

```text
Nav2 controller
  -> /cmd_vel_nav
  -> depth_nav_avoidance_node
  -> /cmd_vel_depth_avoid
  -> Nav2 velocity_smoother
  -> /cmd_vel
  -> wheel driver
```

其中：

- `depth_nav_avoidance_node` 订阅 `/camera/depth/image_raw` 和 `/cmd_vel_nav`。
- 节点把深度图划分为左前、正前、右前三个区域，提取稳健距离值。
- 正前距离进入减速阈值时降低线速度。
- 正前距离进入避让阈值且一侧更空旷时，在小范围内叠加角速度。
- 正前距离进入急停阈值时输出零速度。
- 深度帧不新鲜时透传 `/cmd_vel_nav`，不阻断原有激光导航。

最终 `/cmd_vel` 接口保持不变，现有 `stub_wheel`、`agv_wheel_zlac8015`、导航诊断和 UI 基础行为继续沿用。

## 深度相机 SDK 复用

第二版已有 `agv_camera_orbbec` 包作为 Orbbec 启动包装层，但实际 Orbbec SDK 驱动仍是弱依赖。实施时按旧项目方式处理：

1. 复制旧项目中已经使用的 Orbbec 启动参数到第二版 `agv_camera_orbbec`。
2. 优先使用旧项目的 `gemini_330_series.launch.py` 兼容启动方式，保留 depth、point cloud、IMU 相关参数。
3. 目标机若已有 `orbbec_camera`、`orbbec_camera_msgs`、`orbbec_description` 源码或安装产物，则复用目标机现有 SDK。
4. 目标机若缺少 SDK，则部署脚本在 `~/agv_ws/src` 下放置旧项目 SDK 包，并安装 Orbbec 依赖和 udev 规则后重新构建。

相机启动失败时，只影响深度避障增强层，不影响激光建图和导航主链路。

## ROS2 组件

新增或修改的组件如下：

- `src/agv_nav/agv_nav/depth_avoidance_core.py`
  - 纯逻辑模块，负责深度图单位转换、三分区距离提取、速度裁剪决策。
- `src/agv_nav/agv_nav/depth_nav_avoidance_node.py`
  - ROS2 节点，负责订阅深度图和导航速度，发布避障后的导航速度。
- `src/agv_nav/setup.py`
  - 注册 `depth_nav_avoidance_node` console script。
- `src/agv_nav/config/nav2_params.yaml`
  - 仅增加深度避障节点参数块，不修改 Nav2 costmap 数据源。
- `src/agv_nav/agv_nav/nav_orchestrator_node.py`
  - 启动 Nav2 时改为使用本包内的自定义导航启动文件，确保速度链可插入。
- `src/agv_nav/launch/navigation_with_depth_avoidance.launch.py`
  - 基于 Nav2 bringup 结构启动 controller、planner、BT、行为树、velocity_smoother，同时插入深度避障节点。
- `src/agv_camera_orbbec/launch/orbbec.launch.py`
  - 对齐旧项目 Orbbec 安全启动参数。
- `src/agv_bringup/launch/agv_full.launch.py`
  - 保持 `use_real_camera` 开关，实机运行时可启用相机。

## 参数默认值

初始参数采用旧项目保守值：

```yaml
depth_nav_avoidance_node:
  ros__parameters:
    enabled: true
    slow_distance: 0.9
    avoid_distance: 0.6
    stop_distance: 0.35
    side_clearance: 0.20
    max_avoid_angular_z: 0.25
    min_depth: 0.2
    max_depth: 1.5
    depth_timeout_s: 1.0
```

约束：

- `slow_distance > avoid_distance > stop_distance`
- 仅处理前向深度区域
- 输出角速度叠加上限必须小于或等于 `max_avoid_angular_z`
- 深度过期时透传原速度

## 验证策略

本次测试以“证明没有改变主导航”和“证明速度链已插入”为主：

1. 纯逻辑测试覆盖深度图三分区提取、减速、避让、急停、深度过期透传。
2. 源码合同测试确认 `local_costmap` 和 `global_costmap` 仍只使用 `/scan`。
3. 源码合同测试确认自定义 Nav2 启动文件中存在：
   - controller 输出 `/cmd_vel_nav`
   - 深度避障节点输出 `/cmd_vel_depth_avoid`
   - velocity_smoother 输入 `/cmd_vel_depth_avoid`
   - velocity_smoother 输出 `/cmd_vel`
4. 目标机部署后校验：
   - `ros2 launch agv_bringup agv_full.launch.py use_real_hw:=true use_real_camera:=true` 可启动。
   - `/camera/depth/image_raw` 存在或相机缺失时系统不崩溃。
   - `/cmd_vel_nav`、`/cmd_vel_depth_avoid`、`/cmd_vel` 链路存在。
   - 相机功能关闭或深度过期时，导航仍按当前激光链路运行。

## 回退策略

提供三层回退：

1. 启动时设置 `use_real_camera:=false`，不启动相机。
2. 设置 `depth_nav_avoidance_node.enabled:=false`，深度避障节点透传速度。
3. 若目标机部署异常，恢复上一版 `~/agv_ws` 备份或重新下发当前主分支构建。

## 验收标准

1. 第二版项目本地测试通过。
2. 目标机 `ok@192.168.0.120` 能完成同步、构建和启动校验。
3. 建图、地图加载和原导航入口保持原样。
4. 不接入 `local_costmap` 的约束由测试锁定。
5. 深度相机可用时，导航速度能根据近距离障碍物进入 `normal`、`slow`、`avoid_left`、`avoid_right` 或 `stop` 状态。
6. 深度相机不可用时，系统退回当前激光导航能力。
