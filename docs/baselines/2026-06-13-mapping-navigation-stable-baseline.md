# 2026-06-13 建图导航稳定基线

## 基线标识

- 基线名称: `mapping-navigation-stable-20260613`
- 计划 Git 标签: `baseline/mapping-navigation-stable-20260613`
- 日期: 2026-06-13
- 时区: Asia/Shanghai
- 现场目标机: `100.102.111.2`
- 现场结论: 建图、保存地图、启动导航、连续导航到目标点已达到理想状态；最终验证中车辆直线到达目标，未再出现严重 S 形、原地打转或导航启动失败。

## 这版要锁住的行为

1. 建图保存后，导航能够正常启动，不再因为地图保存文件不完整导致失败。
2. 同一张地图重复加载时不会再次触发轮式里程计 reset、定位重启或 TF 短暂丢失。
3. UI 侧不会重复触发导航启动，导航启动链路由任务管理/导航编排统一负责。
4. 到达目标附近不会被 Nav2 的原地朝向旋转逻辑反复拉入打转。
5. 未接 TOF 的现场调试状态下，防撞 stale 不再阻断导航。
6. ZLAC 轮控的加减速斜坡为 `600 ms`，用于避免重车角速度滞后引起的 S 形过冲。

## 关键参数

- `src/agv_wheel_zlac8015/config/zlac_wheel.yaml`
  - `accel_time_ms: 600`
  - `decel_time_ms: 600`
  - `max_rpm: 44`
  - `max_v_mps: 0.33`
  - `wheel_base_m: 0.41`
  - `odom_yaw_scale: 1.26856`

- `src/agv_nav/config/nav2_params.yaml`
  - `FollowPath.use_rotate_to_heading: false`
  - `velocity_smoother.feedback: "OPEN_LOOP"`

- 启动参数/现场状态
  - `tof_safety_enabled:=false`
  - `tof_fail_closed_on_stale:=false`
  - 安全/健康检查仍保留，只有未接 TOF 的 stale 阻断被关闭。

## 现场问题与最终根因

导航启动失败的主要原因是地图加载和导航启动之间存在竞争。地图已经加载后又被重复加载，导致轮式里程计 reset、定位节点重启、TF 短暂丢失，Nav2 已接受的目标被破坏。当前版本通过同图加载幂等处理和 UI 去重启动修复。

严重 S 形的最终根因是 ZLAC 驱动 `1200 ms` 加减速斜坡过慢。日志显示 `cmd_vel.wz` 已限制到约 `0.28 rad/s`，但 IMU/odom 实际角速度仍可冲到约 `0.74 rad/s`；甚至命令接近 0 后，底盘仍继续大角速度旋转。上层角度闭环因此反向纠偏，形成 S 形振荡。现场将 `accel_time_ms/decel_time_ms` 调整为 `600 ms` 后，车辆直线导航稳定。

## 后续开发必须保护的回归点

- 不要把 ZLAC `accel_time_ms/decel_time_ms` 随手调回 `1200 ms`。
- 不要重新启用 `velocity_smoother` 的 `CLOSED_LOOP`，该模式曾导致底盘角速度被异常放大并原地转圈。
- 不要在导航目标已下发后重复调用同一地图的强制 reload/reset 流程。
- 不要恢复 UI 侧重复 `requestStartNavigation()` 的路径。
- 修改导航、建图、地图保存、轮控、TF、定位相关代码后，至少重复验证:
  - 新建地图并保存；
  - 从保存地图启动导航；
  - 同一目标连续导航；
  - 斜向目标导航；
  - 观察是否出现 S 形、原地打转、目标误完成、TF dropout。

## 本地验证命令

```bash
python -m pytest src/agv_wheel_zlac8015/test/test_wheel_calibration_config.py src/agv_wheel_zlac8015/test/test_wheel_safety_source.py -q
```

当前结果: `9 passed`

## 目标机验证

- 目标机源码配置已同步到:
  - `/home/ok/agv_ws/src/agv_wheel_zlac8015/config/zlac_wheel.yaml`
- install 配置为 source 配置的符号链接:
  - `/home/ok/agv_ws/install/agv_wheel_zlac8015/share/agv_wheel_zlac8015/config/zlac_wheel.yaml`
- 运行时参数确认:
  - `accel_time_ms = 600`
  - `decel_time_ms = 600`

## 备注

这是后续功能开发的稳定起点。后续任何功能添加都应基于该基线向前推进；如果导航行为退化，优先回到本基线对比导航链路、轮控参数和地图加载时序。
