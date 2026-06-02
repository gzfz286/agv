# MQTT 云端通讯链路第一阶段设计

## 目标

第一阶段只跑通“云端调度服务 -> MQTT Broker -> 机器人 -> ROS2 任务系统 -> 状态回传”的最小闭环，不改变现有 AGV 的底盘、导航、MCU、UI、任务执行逻辑。

机器人新增一个独立云桥节点，作为 MQTT 客户端连接云端。云桥节点负责把 MQTT 任务消息转换成现有 ROS2 `/start_task` 服务调用，并把 ROS2 状态话题转换成 MQTT 上报消息。现有 `agv_task`、`agv_nav`、`agv_wheel_zlac8015`、`agv_mcu_bridge`、`agv_ui` 不作为第一阶段修改对象。

## 范围

第一阶段包含：

- 新增独立 ROS2 Python 包 `agv_cloud_bridge`。
- 新增 MQTT 桥接节点 `mqtt_bridge_node`。
- 新增桥接配置 `config/cloud_bridge.yaml`。
- 新增独立启动文件 `launch/cloud_bridge.launch.py`。
- 新增本地联调工具 `tools/mqtt_server`，用于启动测试 MQTT Broker 或模拟云端调度。
- 新增文档说明 MQTT 架构、Topic、流程、联调方法。

第一阶段不包含：

- 不修改 `agv_task` 任务执行逻辑。
- 不修改 Nav2 编排逻辑。
- 不修改底盘、雷达、MCU、UI 行为。
- 不让云端直接发送 `/cmd_vel` 速度控制。
- 不把 MQTT 云桥默认接入 `agv_full.launch.py`。
- 不实现完整小程序后台、用户、订单、预约和统计系统。
- 不提供生产 MQTT Broker 运维脚本；生产环境应使用华为云 IoTDA、EMQX 或 Mosquitto。

## 架构

```text
第三方小程序 / 华为平板
  -> 小程序后台 / 云端调度服务
  -> MQTT Broker
  -> agv_cloud_bridge
  -> ROS2 /start_task /cancel_task
  -> agv_task / Nav2 / MCU / 底盘

ROS2 /task_status /battery_state /safety_state /robot_mode /odom
  -> agv_cloud_bridge
  -> MQTT Broker
  -> 云端调度服务
  -> 小程序 / 平板 / 物业后台
```

## 新增 ROS2 包

新增包名：`agv_cloud_bridge`

包类型：`ament_python`

核心文件：

```text
src/agv_cloud_bridge/
  package.xml
  setup.py
  resource/agv_cloud_bridge
  agv_cloud_bridge/__init__.py
  agv_cloud_bridge/mqtt_bridge_node.py
  agv_cloud_bridge/protocol.py
  agv_cloud_bridge/task_mapper.py
  config/cloud_bridge.yaml
  launch/cloud_bridge.launch.py
  test/test_protocol.py
  test/test_task_mapper.py
```

`mqtt_bridge_node.py` 是唯一运行节点。它同时是 ROS2 节点和 MQTT 客户端。

## 运行方式

第一阶段云桥单独启动：

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch agv_cloud_bridge cloud_bridge.launch.py
```

现有 AGV 启动方式保持不变：

```bash
ros2 launch agv_bringup agv_full.launch.py
```

后续稳定后可以考虑在 `agv_full.launch.py` 中增加 `enable_cloud_bridge:=true` 参数，但第一阶段不做默认接入。

## MQTT Topic

下行 Topic：

```text
robot/{robot_id}/down/task/assign
robot/{robot_id}/down/task/cancel
robot/{robot_id}/down/config/update
```

上行 Topic：

```text
robot/{robot_id}/up/heartbeat
robot/{robot_id}/up/status
robot/{robot_id}/up/task/ack
robot/{robot_id}/up/task/progress
robot/{robot_id}/up/task/finish
robot/{robot_id}/up/task/fail
robot/{robot_id}/up/fault
robot/{robot_id}/up/telemetry
```

## MQTT 消息格式

任务下发：

```json
{
  "command_id": "cmd_001",
  "task_id": "task_10001",
  "robot_id": "RBT-001",
  "task_type": "delivery",
  "map_id": "default",
  "name": "配送到 1802",
  "waypoints": [
    {
      "name": "1802门口",
      "x": 5.0,
      "y": 1.5,
      "theta": 1.57,
      "pos_tol": 0.2,
      "heading_tol": 0.2,
      "actions": [
        {
          "type": "open_door",
          "name": "开仓门",
          "params": { "door_id": 1 },
          "timeout_ms": 5000,
          "critical": true
        }
      ]
    }
  ],
  "on_fail": "retry",
  "max_retries": 2
}
```

任务确认：

```json
{
  "command_id": "cmd_001",
  "task_id": "task_10001",
  "robot_id": "RBT-001",
  "accepted": true,
  "detail": "task started",
  "ts": 1760000000.0
}
```

心跳：

```json
{
  "robot_id": "RBT-001",
  "online": true,
  "ros_connected": true,
  "mqtt_connected": true,
  "current_task_id": "task_10001",
  "task_state": "running",
  "battery_soc": 86.0,
  "ts": 1760000000.0
}
```

## ROS2 接口

云桥只调用：

- `/start_task`，`agv_msgs/srv/StartTask`
- `/cancel_task`，`agv_msgs/srv/CancelTask`

云桥只订阅：

- `/task_status`，`agv_msgs/msg/TaskStatus`
- `/battery_state`，`agv_msgs/msg/BatteryState`
- `/safety_state`，`agv_msgs/msg/SafetyState`
- `/robot_mode`，`agv_msgs/msg/RobotMode`
- `/odom`，`nav_msgs/msg/Odometry`

第一阶段不订阅 `/scan` 和 `/map`，避免上传大流量数据。

## 任务映射

`task_mapper.py` 负责把云端 JSON 转为 `agv_msgs/msg/Task`：

- `task_id` -> `Task.id`
- `name` -> `Task.name`
- `task_type=delivery` -> `Task.MODE_DELIVERY`
- `task_type=cruise` -> `Task.MODE_CRUISE`
- `map_id` -> `Task.map_id`
- `waypoints[]` -> `Task.waypoints[]`
- `actions[]` -> `Waypoint.actions_on_arrival[]`
- `on_fail=retry|skip|abort` -> `Task.FAIL_RETRY|FAIL_SKIP|FAIL_ABORT`

动作类型映射：

```text
delay -> TYPE_DELAY
open_door -> TYPE_OPEN_DOOR
close_door -> TYPE_CLOSE_DOOR
push_out -> TYPE_PUSH_OUT
retract -> TYPE_RETRACT
rotate -> TYPE_ROTATE
wait_signal -> TYPE_WAIT_SIGNAL
sound_cue -> TYPE_SOUND_CUE
custom -> TYPE_CUSTOM
```

`params` 字段序列化为 `Action.params_json`。

## 幂等与安全

第一阶段实现轻量幂等：

- 每条下行任务必须带 `command_id`。
- 云桥保存最近 N 个已处理 `command_id`。
- 重复 `command_id` 不重复调用 `/start_task`，只重新发布 ack。
- 收到与当前执行任务不同的新任务时，如果 `/start_task` 返回 `task already running`，则回传拒绝。
- MQTT 断线不会取消正在执行的 ROS2 任务。
- MQTT 重新连接后继续上报当前 ROS2 状态。

生产安全要求在配置中预留：

- MQTT host、port、username、password。
- TLS enable、CA certificate path。
- robot_id。
- keepalive。
- Topic prefix。

第一阶段本地联调可以允许明文连接测试 Broker，但配置默认应能切换 TLS。

## 本地联调工具

新增 `tools/mqtt_server`：

```text
tools/mqtt_server/
  docker-compose.yml
  scheduler_mock.py
  README.md
```

`docker-compose.yml` 用于启动本地 MQTT Broker。优先选择 Mosquitto，轻量够用；如果需要 Dashboard 后续可换 EMQX。

`scheduler_mock.py` 用于模拟云端调度服务：

- 发布 `robot/{robot_id}/down/task/assign`。
- 发布 `robot/{robot_id}/down/task/cancel`。
- 订阅 `robot/{robot_id}/up/#` 并打印机器人回传状态。

## 第一阶段验收

在不修改现有 AGV 启动逻辑的情况下，完成以下验证：

1. `agv_full.launch.py` 仍可按原方式启动。
2. 单独启动 `agv_cloud_bridge` 后可连接测试 MQTT Broker。
3. `scheduler_mock.py` 下发任务后，云桥调用 `/start_task`。
4. `/task_status` 变化能通过 MQTT 回传。
5. 下发 cancel 后，云桥调用 `/cancel_task`。
6. MQTT Broker 停止后，现有 AGV 不退出、不停车、不影响本地 UI。
7. MQTT Broker 恢复后，云桥自动重连并继续上报心跳。

## 后续阶段

第二阶段可考虑：

- 接入华为云 IoTDA 或生产 EMQX。
- 使用 TLS/证书认证。
- 引入离线任务缓存。
- 接入小程序后台真实订单。
- 在 `agv_full.launch.py` 增加可选 `enable_cloud_bridge` 参数。
- 上传更完整的诊断摘要，而不是原始大流量地图/雷达数据。
