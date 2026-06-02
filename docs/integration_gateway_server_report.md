# AGV 服务器架构与第三方集成对接报表

日期：2026-05-31

## 1. 建设目标

本项目现场会同时对接调度系统、物流柜、门禁、乘梯系统、小程序后台等多个集成方。各方协议形态不同，有 HTTP API，也有 MQTT。若让各集成方直接访问 AGV，会造成协议分散、权限难控、问题难排查、车端代码不断膨胀。

推荐采用“内网服务器/边缘工控机 + MQTT Broker + Integration Gateway 网关程序 + AGV 标准协议”的统一架构。所有外部系统只对接我方服务器网关，AGV 只执行我方标准任务、状态和事件协议。

核心目标：

- 第三方协议统一收敛到服务端网关。
- AGV 车端不直接承载各厂家私有协议。
- 调度、物流柜、门禁、乘梯、小程序后台可并存接入。
- 所有任务、事件、日志和异常在服务器侧集中留痕。
- 后续多车、多柜、多电梯、多楼层扩展时，不破坏车端控制链路。

## 2. 总体架构

```mermaid
flowchart LR
    S["调度系统\nHTTP API / V1.4"] --> G["Integration Gateway\n我方集成网关"]
    M["小程序后台\nHTTP API 或 MQTT"] --> G
    C["物流柜\nMQTT"] --> B["MQTT Broker\n我方消息中心"]
    D["门禁\nMQTT"] --> B
    E["乘梯系统\nHTTP API / MQTT转API"] --> G
    B <--> G
    G <--> A["AGV\n标准 MQTT 客户端"]
    A --> N["导航 / 避障 / 取放货 / 充电"]
```

现场服务器建议部署：

```text
现场内网服务器 / 边缘工控机
├─ MQTT Broker
│  ├─ 物流柜 MQTT 消息
│  ├─ 门禁 MQTT 消息
│  ├─ 小程序后台 MQTT 消息
│  └─ AGV 标准 MQTT 消息
│
├─ Integration Gateway 网关程序
│  ├─ HTTP API 服务
│  ├─ 调度系统 V1.4 适配器
│  ├─ 物流柜 MQTT 适配器
│  ├─ 门禁 MQTT 适配器
│  ├─ 乘梯协议适配器
│  ├─ 小程序后台适配器
│  ├─ AGV 标准协议客户端
│  └─ 任务编排 / 状态缓存 / 日志
│
└─ 配置与运维
   ├─ 车辆配置
   ├─ 点位配置
   ├─ 集成商连接参数
   ├─ Token / 账号 / 密钥
   └─ 日志与任务记录
```

## 3. Broker 与网关职责区分

MQTT Broker 不是业务系统，它只负责消息发布、订阅和转发。Broker 不理解“取货、开门、呼梯、对接”等业务含义。

Integration Gateway 是业务网关，负责解析各集成方协议、判断任务上下文、协调资源、转换成 AGV 标准协议，并将 AGV 状态转换回各方协议。

| 模块 | 主要职责 | 是否包含业务逻辑 |
|---|---|---|
| MQTT Broker | MQTT 连接管理、Topic 转发、QoS、账号鉴权 | 否 |
| Integration Gateway | 协议转换、任务编排、状态聚合、异常处理 | 是 |
| AGV 车端 | 导航、避障、取放货、充电、安全控制 | 只处理车端标准任务 |

## 4. 当前代码落点

服务端网关代码位于：

```text
gateway/services/integration_gateway/
```

已建立的关键模块：

| 文件 | 作用 |
|---|---|
| `app/server/gateway_http.py` | 网关 HTTP 入口，接收调度系统 V1.4 请求 |
| `app/adapters/scheduler_v14.py` | 调度系统 V1.4 协议校验与请求归一化 |
| `app/adapters/skygrid_cabinet.py` | 物流柜 MQTT 协议适配 |
| `app/core/agv_standard_protocol.py` | 服务端侧 AGV 标准 MQTT 协议 |
| `app/clients/mqtt_agv_client.py` | 网关作为 MQTT 客户端向 AGV 发命令 |
| `app/main.py` | 网关服务启动入口 |

AGV 车端代码位于：

```text
src/agv_api/agv_api/
```

已建立的关键模块：

| 文件 | 作用 |
|---|---|
| `standard_protocol.py` | AGV 端标准 MQTT 协议 |
| `mqtt_bridge_core.py` | 处理网关下发的标准命令 |
| `mqtt_bridge_node.py` | AGV MQTT 桥接节点 |
| `api_node.py` | AGV 本地 V1.4 API，并可选启动 MQTT 桥接 |

当前已支持的 AGV 标准命令：

```text
command = api.forward
```

该命令用于让网关把已校验的 HTTP 语义转发给 AGV 车端本地 API。后续可扩展为更细粒度的标准命令，例如 `task.create`、`task.pause`、`task.cancel`、`dock.start`、`charge.start`。

## 5. 标准 AGV MQTT 协议

标准 Topic：

```text
agv/{vehicleId}/commands
agv/{vehicleId}/acks
agv/{vehicleId}/status
agv/{vehicleId}/events
```

命令示例：

```json
{
  "protocol": "agv-standard",
  "version": "1.0",
  "requestId": "uuid",
  "vehicleId": "AGV-01",
  "command": "api.forward",
  "data": {
    "method": "POST",
    "path": "/api/v1/agv/tasks",
    "body": {
      "vehicleId": "AGV-01",
      "missionType": "MOVE_ONLY",
      "steps": [
        {
          "id": "S1",
          "type": "MOVE",
          "params": {
            "pointId": "DP005",
            "layer": "NONE"
          }
        }
      ]
    }
  },
  "timestamp": "2026-05-31T10:30:00Z"
}
```

ACK 示例：

```json
{
  "protocol": "agv-standard",
  "version": "1.0",
  "requestId": "uuid",
  "vehicleId": "AGV-01",
  "ok": true,
  "data": {
    "status": 200,
    "payload": {
      "ok": true,
      "data": {
        "taskId": "TASK_2001"
      },
      "message": "task created",
      "timestamp": "2026-05-31T10:30:01Z"
    }
  },
  "timestamp": "2026-05-31T10:30:01Z"
}
```

## 6. 对接方接入方式

### 6.1 调度系统

协议形式：HTTP API。

推荐由调度系统调用网关提供的 `AGV 控制系统 API V1.4`，例如：

```text
GET  /api/v1/agv/fleet/status
GET  /api/v1/agv/vehicles/{vehicleId}/status
POST /api/v1/agv/tasks
GET  /api/v1/agv/tasks/{taskId}
POST /api/v1/agv/task/pause
POST /api/v1/agv/task/resume
POST /api/v1/agv/task/stop
```

网关职责：

- 校验 `vehicleId`、`missionType`、`steps`、`layer`、`targetCabin`、`sourceCabin`。
- 拒绝非法任务，例如同一任务同时出现 `PICK` 和 `UNLOAD`。
- 将合法任务转成 AGV 标准 MQTT 命令。
- 等待 AGV ACK 后，将结果按 V1.4 格式返回给调度系统。

典型流程：

```mermaid
sequenceDiagram
    participant Scheduler as 调度系统
    participant Gateway as 我方网关
    participant Broker as MQTT Broker
    participant AGV as AGV

    Scheduler->>Gateway: POST /api/v1/agv/tasks
    Gateway->>Gateway: 校验 V1.4 任务
    Gateway->>Broker: publish agv/AGV-01/commands
    Broker->>AGV: api.forward
    AGV->>AGV: 本地 API dispatch
    AGV->>Broker: publish agv/AGV-01/acks
    Broker->>Gateway: ACK
    Gateway->>Scheduler: V1.4 响应
```

### 6.2 物流柜

协议形式：MQTT。

当前已按物流柜协议建立 `skygrid_cabinet.py` 适配器。物流柜与我方 Broker 通信，网关订阅物流柜 Topic 并解析业务消息。

物流柜侧可能涉及：

- 通知 AGV 已到柜口。
- 通知包裹/样品到达。
- 接收 AGV 装载完成或失败事件。

网关职责：

- 订阅物流柜 `command` / `events` Topic。
- 校验 `device_id`、`method`、`bid`、`tid`、业务字段。
- 根据物流柜事件创建或推进 AGV 任务。
- 将 AGV 结果转换为物流柜协议的 ACK 或事件。

典型流程：

```text
物流柜出货准备完成
  -> Broker
  -> Gateway 解析物流柜事件
  -> Gateway 判断是否需要 AGV 前往柜口
  -> Gateway 下发 AGV 标准任务
  -> AGV 到位/取货完成
  -> Gateway 回复物流柜 package_load_robot 结果
```

### 6.3 门禁

协议形式：优先 MQTT，也可按现场协议转换为 API。

门禁不应直接控制 AGV。门禁只提供门状态和开门请求结果，网关负责决定何时申请开门、等待开门完成、超时处理。

建议 Topic：

```text
access/{doorId}/commands
access/{doorId}/acks
access/{doorId}/status
access/{doorId}/events
```

网关职责：

- 在 AGV 到达门前点时申请开门。
- 等待门禁返回 `OPENED` 或 `FAILED`。
- 超时则停止或暂停 AGV 任务。
- 门通过后可通知门禁关门，或仅监听门禁自动关门事件。

### 6.4 乘梯系统

协议形式：现场可能是 HTTP API，也可能是 MQTT 转 API。

乘梯是资源独占流程，必须由网关统一编排，不能由 AGV 自行和电梯系统松散交互。

建议流程：

```text
1. AGV 接近候梯点
2. Gateway 申请电梯资源锁
3. Gateway 调用乘梯系统呼梯
4. 电梯到达并开门
5. Gateway 放行 AGV 进梯
6. AGV 到轿厢内点位
7. Gateway 请求目标楼层
8. 电梯到达目标楼层并开门
9. Gateway 放行 AGV 出梯
10. Gateway 释放电梯资源锁
```

网关必须处理：

- 电梯资源锁。
- 呼梯超时。
- 开门超时。
- AGV 未能进梯/出梯。
- 电梯异常恢复。
- 人工接管。

### 6.5 小程序后台

协议形式：可 HTTP API 或 MQTT。

小程序后台建议只承担远程查看、人工触发任务、异常确认、运维配置等功能，不直接控制底盘速度。

可开放能力：

- 查看车辆在线状态。
- 查看当前任务。
- 创建简单任务。
- 暂停/恢复/取消任务。
- 查看告警与日志。
- 手动确认异常处理完成。

网关职责：

- 校验用户权限。
- 将小程序动作转换为标准任务或任务控制命令。
- 限制高风险动作，例如禁止远程直接下发底盘速度。

## 7. 多协议统一收敛流程

所有集成方进入网关后，建议统一转换为内部事件或任务：

```text
第三方协议消息
  -> adapter 解析
  -> 统一内部事件
  -> 任务编排 / 资源锁 / 状态判断
  -> AGV 标准协议
  -> AGV 执行
  -> AGV ACK / status / event
  -> 网关状态更新
  -> 转换回第三方协议响应
```

建议内部事件类型：

| 事件 | 说明 |
|---|---|
| `task.requested` | 外部系统请求创建任务 |
| `task.accepted` | 网关已接受任务 |
| `task.rejected` | 任务被拒绝 |
| `vehicle.status.updated` | AGV 状态更新 |
| `vehicle.arrived` | AGV 到达点位 |
| `cabinet.ready` | 物流柜准备完成 |
| `access.opened` | 门禁开门完成 |
| `elevator.ready` | 电梯到达并可进/出 |
| `task.completed` | 任务完成 |
| `task.failed` | 任务失败 |

## 8. 安全与权限

推荐安全策略：

- 第三方系统只访问网关，不直接访问 AGV。
- AGV 主动连接 Broker，减少 AGV 入站端口。
- Broker 开启账号密码，后续可升级 TLS。
- 每类集成商使用独立账号和 Topic 权限。
- 调度系统 HTTP API 使用 Bearer Token。
- 小程序后台按用户角色授权。
- 高风险命令需要二次确认或仅允许现场账号。
- 网关记录所有任务、命令、ACK、异常和操作人。

Topic 权限示例：

| 客户端 | 可发布 | 可订阅 |
|---|---|---|
| AGV | `agv/+/acks`, `agv/+/status`, `agv/+/events` | `agv/+/commands` |
| Gateway | `agv/+/commands`, 第三方 ACK/事件 | `agv/+/acks`, 第三方 Topic |
| 物流柜 | 物流柜事件 | 物流柜命令 |
| 门禁 | 门禁状态/ACK | 门禁命令 |
| 小程序后台 | 小程序请求 | 小程序状态/事件 |

## 9. 状态、日志与运维

服务器侧应集中保存：

- AGV 在线/离线状态。
- Broker 连接状态。
- 第三方系统连接状态。
- 当前任务和历史任务。
- 每条任务的外部请求、内部任务、AGV ACK。
- 物流柜/门禁/电梯交互记录。
- 错误码、超时、人工干预记录。

建议日志字段：

```text
timestamp
requestId
traceId
sourceSystem
vehicleId
taskId
eventType
protocol
topic/path
payloadSummary
result
errorCode
errorMsg
```

## 10. 部署建议

### 10.1 单车单现场

```text
1 台内网服务器/工控机
1 个 Broker
1 个 Gateway
1 台 AGV
若干第三方系统
```

适合早期联调和首个现场。

### 10.2 多车扩展

```text
1 台或 2 台内网服务器
1 个 Broker 集群或单 Broker
1 个 Gateway
多台 AGV
```

Topic 以 `vehicleId` 区分：

```text
agv/AGV-01/commands
agv/AGV-02/commands
agv/AGV-03/commands
```

### 10.3 高可靠部署

后续可增加：

- Broker 持久化。
- Gateway 进程守护。
- 数据库保存任务状态。
- 断线重连。
- 任务恢复。
- 双网口隔离第三方网络与 AGV 网络。
- 网关健康检查接口。

## 11. 测试方案

### 11.1 协议单元测试

验证每个 adapter 是否正确解析、校验、构建响应。

当前已有：

```text
gateway/services/integration_gateway/tests/test_scheduler_v14_protocol.py
gateway/services/integration_gateway/tests/test_skygrid_cabinet_protocol.py
gateway/services/integration_gateway/tests/test_mqtt_agv_client.py
src/agv_api/test/test_mqtt_bridge_core.py
```

### 11.2 网关联调测试

使用模拟 AGV 或测试 Broker：

```text
调度系统模拟请求
  -> Gateway
  -> Broker
  -> 模拟 AGV ACK
  -> Gateway 返回调度响应
```

### 11.3 现场联调测试

推荐顺序：

1. Broker 连通性测试。
2. AGV 订阅 `agv/{vehicleId}/commands`。
3. Gateway 发布 `api.forward`。
4. AGV 返回 ACK。
5. 调度系统创建 `MOVE_ONLY`。
6. 再联调物流柜、门禁、乘梯。
7. 最后联调完整业务流程。

## 12. 分阶段实施计划

### 第一阶段：协议与链路打通

已完成基础：

- 调度 V1.4 网关适配。
- 物流柜 MQTT 协议适配。
- 网关 HTTP 到 AGV MQTT 标准链路。
- AGV MQTT 桥接基础。

还需完善：

- 网关真实运行配置。
- Broker 账号和 Topic 权限。
- AGV 目标机启用 MQTT 桥接。
- 现场服务启动脚本。

### 第二阶段：任务真正执行

当前 `api.forward` 可复用 AGV 本地 API 状态机。下一步应将 `POST /api/v1/agv/tasks` 与真实 `task_manager/start_task`、导航点、取放货动作打通，使调度任务真正触发导航和机构动作。

### 第三阶段：外部资源编排

补齐：

- 门禁 adapter。
- 乘梯 adapter。
- 资源锁。
- 超时处理。
- 人工接管流程。

### 第四阶段：生产运维能力

补齐：

- 任务数据库。
- Web 管理页。
- 日志查询。
- 告警通知。
- 多车调度状态。
- 断线恢复。

## 13. 关键边界结论

- 网关是服务器上的业务程序，不是 Broker。
- Broker 是消息中转，网关是业务大脑。
- 第三方系统只对接网关，不直接访问 AGV。
- AGV 只处理我方标准协议，不承载各厂家私有协议。
- 调度系统可以走 HTTP；物流柜、门禁、小程序后台可走 MQTT；乘梯可按现场协议适配。
- 所有协议最终都收敛为 AGV 标准任务、状态和事件。
- 服务器侧是集成边界，AGV 侧是执行边界。

