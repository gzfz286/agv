# 电装 AGV 取放样箱体与 API 设计

Date: 2026-05-16

## 目标

在 `E:\项目\电装项目` 内独立规划电装 AGV 取放样项目。AGV 底盘、导航、上下位机通信、安全状态、任务系统继续沿用地产机器人项目能力；箱体机构、手动测试、设置页面、任务动作和外部 API 按电装项目重新设计。

外部系统对接以 `AGV 控制系统 API 文档 V1.4.pdf` 为主协议。内部采用方案 C：上位机对外提供稳定任务 API，上位机内部编排箱体动作，下位机提供原子 RPC，并预留下位机 `sequence` 流程下沉能力。

## 项目边界

- 上位机目录：`E:\项目\电装项目\上位机(第二版)`
- 下位机目录：`E:\项目\电装项目\下位机`
- 不修改原地产项目：
  - `E:\项目\地产机器人\上位机(第二版)`
  - `E:\项目\地产机器人\下位机(FreeRTOS)\...`

当前电装下位机只复制了 `targets\AMKN8638` 目标目录，Keil 工程仍通过 `..\..\source`、`..\..\libapp`、`..\..\FreeRTOS` 引用完整 SDK 根目录。实施前必须先把完整 FreeRTOS SDK 复制到电装下位机目录内，让源码、库、target 全部自洽，后续只改电装目录。

## 资料输入

- `E:\项目\电装项目\资料\AGV 控制系统 API 文档 V1.4.pdf`：外部调度 API 主协议。
- `E:\项目\电装项目\资料\UML244R驱动器说明书V3.1版(用在上下仓门)`：上仓门、下仓门步进驱动。
- `E:\项目\电装项目\资料\MD-2865-使用说明书(1)(用在xyz轴).pdf` 和 `md_2865-485通讯手册(用在xyz轴).pdf`：XYZ 轴 485 驱动。
- `E:\项目\电装项目\资料\无刷电机接线(用在7个仓和xyz托盘滚轮).png`：7 仓滚轮和 XYZ 托盘滚轮接线。
- `E:\项目\电装项目\IO表确认.docx`、安全回路和控制回路资料：IO 映射、急停、原点、限位、激光到位传感器依据。

## 外部 API

对外实现 V1.4，不新增另一套主业务接口。调度系统只调用 AGV 任务语义，不直接调用箱体底层动作。

需要实现的接口：

- `GET /api/v1/agv/map`
- `GET /api/v1/agv/map/geometry`
- `GET /api/v1/agv/map/dock-points`
- `GET /api/v1/agv/fleet/status`
- `GET /api/v1/agv/vehicles/{vehicleId}/status`
- `POST /api/v1/agv/tasks`
- `GET /api/v1/agv/tasks/{taskId}`
- `POST /api/v1/agv/task/pause`
- `POST /api/v1/agv/task/resume`
- `POST /api/v1/agv/task/stop`
- `POST /api/v1/agv/vehicles/{vehicleId}/reset-cargo-state`

任务约束按 V1.4：

- 单车同一时间只允许一个未结束任务；否则返回 `AGV_BUSY`。
- `SAMPLE_IN` 只允许 `MOVE` 和一个 `PICK`。
- `SAMPLE_OUT` 只允许 `MOVE` 和一个 `UNLOAD`。
- `MOVE_ONLY` 不允许 `PICK` 或 `UNLOAD`。
- 同一任务不得同时出现 `PICK` 和 `UNLOAD`。

电装项目实际有 7 个仓位。为兼容 V1.4 中 `cabins[]` 的 1-8 结构，状态接口返回 8 个 `cabins` 条目，其中 1-7 为真实仓位，8 为虚拟禁用仓：

```json
{ "loc": 8, "status": "EMPTY", "rfid": "", "code": "", "disabled": true, "fullSensor": false }
```

`targetCabin` 和 `sourceCabin` 只接受 1-7。请求 8 时返回 `CABIN_DISABLED`。

## RFID 与样品码策略

V1.4 要求任务完成结果返回 `rfid` 和 `code`。电装机械需求中尚未把 RFID 读头列为箱体硬件，所以本设计按可配置策略处理：

- 若车体安装 RFID 读头，则 `PICK` 在工件入仓后读取 RFID，并把实际读数写入 `result.picked[].rfid`。
- 若车体未安装 RFID 读头，系统配置为 `rfid_required=false` 时，`PICK` 可完成，结果中的 `rfid` 和 `code` 使用空字符串；调度侧根据自己的台体记录核对。
- 若车体未安装 RFID 读头，但系统配置为 `rfid_required=true`，`PICK` 在读码步骤返回 `DEVICE_NOT_READY`。
- `UNLOAD` 若请求带 `rfid`，优先按仓位业务绑定匹配；若只带 `sourceCabin`，按仓位出样并回填该仓记录中的 `rfid/code`。

## 上位机架构

新增或扩展上位机模块：

- `agv_api_server`：HTTP REST API，负责 Bearer Token、V1.4 请求/响应格式、错误码、任务查询。
- `cabin_task_manager`：单车任务锁、任务状态机、步骤状态、任务结果、RFID/样品码绑定。
- `cabin_sequence_manager`：把 `PICK` 和 `UNLOAD` 转成箱体动作序列。
- `cabin_state_store`：7 个真实仓位的业务状态、传感器状态、禁用状态、RFID、样品码、重置记录。
- `mcu_bridge`：继续负责串口桥接、`SafetyState`、TOF/急停状态、`McuRpc`，并扩展电装箱体 RPC builder。

上位机数据流：

```text
调度 REST API
  -> agv_api_server
  -> cabin_task_manager
  -> nav task / cabin_sequence_manager
  -> mcu_bridge McuRpc
  -> 下位机 cabin RPC
  -> 电机、传感器、门、滚轮
```

## PICK 流程

`PICK` 表示 AGV 已到取样点或任务内先执行 `MOVE` 到点位后取样。调度负责外部取样台交互，AGV 只执行车体动作。

流程：

1. 校验任务状态、点位、层、目标仓位、仓位禁用、仓位满位状态。
2. 校验车体条件：安全状态正常，XYZ 已回零或可回零，原点开关无异常，激光传感器在线。
3. 打开上/下仓门。
4. XYZ 平台移动到目标仓位。
5. XYZ 平台与对应仓托盘对接。
6. XYZ 滚轮与目标仓滚轮同步向仓内转运。
7. 激光距离传感器检测工件到位后停止滚轮。
8. 读取或接收 RFID/样品码，写入仓位业务状态。
9. 关门。
10. 更新任务结果：`result.picked[]` 含 `stepId`、`cabinLoc`、`rfid`、`code`。

## UNLOAD 流程

`UNLOAD` 表示 AGV 已到返样点或任务内先执行 `MOVE` 到点位后放样。

流程：

1. 按 `sourceCabin` 或 `rfid` 定位样品；处理 `NO_SAMPLE`、`RFID_DUPLICATE`、`CABIN_EMPTY`。
2. 校验安全状态、XYZ 回零/位置状态、原点开关状态、激光传感器状态。
3. 打开上/下仓门。
4. XYZ 平台移动并对接指定仓位。
5. 仓滚轮与 XYZ 滚轮反向运动，将工件回收到 XYZ 平台。
6. XYZ 平台将工件送到输送带/返样口。
7. 传感器确认离仓/交出完成后停止。
8. 清空对应仓位业务绑定。
9. 关门。
10. 更新任务结果：`result.unloaded[]` 含 `stepId`、`cabinLoc`、`rfid`、`code`。

## 下位机 RPC

保留换行分隔 JSON RPC：

```json
{"cmd":"rpc","device":"door","op":"open","id":1}
{"cmd":"rpc","device":"slot","op":"roll_in","id":3}
{"cmd":"rpc","device":"xyz","op":"move_slot","slot":3}
{"cmd":"rpc","device":"sensor","op":"laser_status"}
```

设备划分：

- `door`：上门、下门，UML244R 485 步进，支持 `open/close/stop/status/home`。
- `slot`：7 个仓托盘无刷滚轮，支持 `roll_in/roll_out/stop/status`。
- `xyz`：X/Y/Z1/Z2 四个 MD-2865 485 步进、XYZ 托盘滚轮、有刷电机，支持 `home/move_slot/move_abs/dock/undock/roller_in/roller_out/stop/status`。
- `sensor`：激光到位、仓位满位、门状态、XYZ 原点开关、限位状态。
- `config`：硬件配置读写、保存、默认值恢复。
- `sequence`：预留 `pick/place/stop/status`，早期可只返回 `NOT_SUPPORTED` 或用于小范围联调。
- `system`：复位、版本、健康状态。

下位机响应格式继续使用 JSON line：

```json
{"type":"rpc","ok":1,"device":"xyz","op":"move_slot","detail":"queued"}
{"type":"event","device":"sensor","event":"laser","slot":3,"arrived":true}
{"type":"event","device":"xyz","event":"home","ok":1,"x":true,"y":true,"z1":true,"z2":true}
```

## XYZ 原点开关检测

XYZ 原点开关是安全联锁，不只是调试信息。

设计要求：

- X、Y、Z1、Z2 分别配置原点输入；Z 轴双电机必须分别检测。
- 上电后 `xyz` 状态为 `homed=false`，未回零前禁止 `move_slot/dock/roller_in/roller_out` 等自动流程动作。
- `xyz/home` 时按安全顺序执行回零，实时读取原点开关；任一轴超时、原点信号抖动异常、Z1/Z2 不一致，立即停止所有 XYZ 电机并返回 `DEVICE_NOT_READY` 或 `TIMEOUT`。
- 回零完成后保存当前位置基准，状态返回 `x_home/y_home/z1_home/z2_home`。
- 自动流程开始前再次检查原点链路健康；如果配置要求每次任务前复位，则先执行 `xyz/home`。
- 设置页提供原点输入配置、常开/常闭极性、回零速度、回零超时、Z 双电机同步允许误差。
- 手动页提供原点状态灯和单独回零按钮；回零按钮需要二次确认。
- `pickupReadiness.details` 增加 `xyzHomed`、`originSwitchOk`、`laserReady`，并参与 `ready` 计算。

## 设置页面

AGV 导航相关设置保留，箱体设置替换地产项目仓门/推杆配置。

箱体设置内容：

- 门：上门、下门驱动地址、方向、开关位置、速度、超时、原点/限位输入。
- 7 仓滚轮：电机通道、方向、速度、默认运行时间、满位传感器、禁用开关。
- XYZ：X/Y/Z1/Z2 驱动地址、方向、速度、加速度、绝对位置、7 个仓位坐标、对接位置、输送带位置。
- XYZ 原点：X/Y/Z1/Z2 原点输入、极性、回零速度、回零超时、Z 同步误差。
- XYZ 托盘滚轮和有刷电机：通道、方向、速度、运行时间、停止条件。
- 激光传感器：到位阈值、超时、滤波次数。
- 安全：硬件急停保持配置入口，测试阶段默认 `HARD_ESTOP_EN = 0`，代码保留。

配置保存原则：

- 上位机设置页用于编辑和下发。
- 下位机 W25Q flash 是硬件参数权威存储。
- 上位机可缓存最近一次读取值，但不得成为唯一来源。

## 手动页面

左侧 AGV 底盘手动控制不变。右侧改为箱体调试区域：

- 门测试：上门开/关/停，下门开/关/停。
- 仓位测试：1-7 仓滚轮正转、反转、停止，满位状态显示。
- XYZ 测试：回零、移动到仓位、对接/脱离、移动到输送带、X/Y/Z 单轴点动、停止。
- 原点和限位：X/Y/Z1/Z2 原点开关、限位、Z 同步状态灯。
- 托盘滚轮和有刷电机：正转、反转、停止。
- 传感器：激光距离/到位状态、RFID 状态、急停/安全状态。

所有可能造成机构运动的按钮需要按压保持或二次确认。任一停止按钮应调用 `system/stop_all` 或相关设备 `stop`，同时发布任务取消/暂停需要的内部事件。

## 状态与错误

沿用 V1.4 错误码：

- 仓位业务：`CABIN_FULL`、`CABIN_EMPTY`、`CABIN_DISABLED`、`NO_SAMPLE`、`RFID_DUPLICATE`、`RFID_MISMATCH`
- 任务状态：`AGV_BUSY`、`TASK_NOT_FOUND`、`TASK_IN_PROGRESS`、`INVALID_STATE`、`INVALID_STEP`
- 点位参数：`BAD_POINT`、`INVALID_LAYER`、`INVALID_PARAM`
- 设备与通信：`DEVICE_NOT_READY`、`TIMEOUT`、`NETWORK_ERROR`、`SYS_ERROR`

内部设备错误映射到 V1.4 错误码。例如 XYZ 原点未完成映射为 `DEVICE_NOT_READY`，回零超时映射为 `TIMEOUT`，激光传感器离线映射为 `DEVICE_NOT_READY`。

## 安全与暂停

- `pause`：暂停当前任务。若正在导航，则暂停导航；若正在箱体动作，则上位机发 `stop` 或安全暂停，任务进入 `PAUSED`。
- `resume`：仅 `PAUSED` 可恢复。恢复前重新检查安全状态、门状态、XYZ 原点状态和当前步骤可恢复点。
- `stop`：终止任务，立即停止底盘和箱体运动，任务进入 `CANCELLED`。
- 急停或 TOF 安全停车：底盘和箱体动作停止，任务进入 `ERROR` 或保持可人工处理状态，具体按安全事件严重度映射。

## 实施顺序

1. 独立化下位机完整 SDK 到电装目录。
2. 梳理 IO 表，确认门、7 仓滚轮、XYZ、激光、RFID、原点开关、限位、急停输入输出。
3. 定义下位机电装箱体配置结构和 W25Q flash 版本。
4. 实现下位机原子 RPC：`door/slot/xyz/sensor/config/system`。
5. 扩展上位机 `mcu_bridge` RPC builder 和事件解析。
6. 实现 `cabin_state_store` 和 V1.4 API 状态查询。
7. 实现 `POST /api/v1/agv/tasks` 的任务校验和 MOVE/PICK/UNLOAD 编排。
8. 改造手动页面和设置页面。
9. 联调 PICK/UNLOAD 单步动作，再联调完整任务。
10. 动作稳定后评估是否把常用流程下沉到下位机 `sequence`。

## 验证策略

- 上位机单元测试：V1.4 参数校验、错误码、任务状态机、仓位分配、RFID 匹配。
- 上位机源检查测试：`mcu_bridge` 是否只发送电装 RPC，不再发送地产 `bay/pusher` 语义。
- 下位机源检查测试：配置结构、W25Q 保存、RPC 分发、原点开关联锁、硬急停保留。
- 硬件联调：先无负载测试门、滚轮、XYZ 单轴、原点开关，再测试对接和转运。
- API 联调：用 HTTP 客户端创建 `MOVE_ONLY`、`SAMPLE_IN`、`SAMPLE_OUT`，检查任务查询和车队状态返回。
