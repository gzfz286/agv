# 电装箱体 IO 与动作实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在电装项目目录内实现箱体 IO、RS485 驱动、TOF 到位检测、手动测试、设置页配置，以及导航点相关箱体动作的第一版可测闭环。

**Architecture:** 下位机继续使用现有 AMKN8638 JSON RPC 框架，新增 `door`、`xyz`、`slot`、`sensor`、`sequence` 设备处理。上位机通过 `agv_mcu_bridge` 统一发送 RPC 和解析事件，Qt 设置页/手动页只调用已有 `mcu_rpc` 服务，不直接碰串口。任务系统先把导航点动作映射为明确的箱体 RPC，外部 V1.4 API 后续通过同一套任务动作进入，不单独开第二套控制链路。

**Tech Stack:** STM32F407 + AMKN8638 FreeRTOS 下位机，JSON line RPC，Modbus RTU RS485，W25Q flash 配置，ROS2 Python/C++，Qt Widgets，pytest 源码级测试，PowerShell 本地验证。

---

## 范围

本计划实现第一版可测硬件闭环：

- `RS485_1` 控制上下仓门 UML244R 与 XYZ 四个 MD-2865。
- `RS485_2` 读取 HL-LAS1-4M TOF 距离。
- `DAC1/AO1` 输出公共无刷速度参考 `BLDC_SPEED_REF`。
- `DO1-DO8` 控制外部 PhotoMOS/模拟开关/继电器，实现 8 路无刷蓝线通断。
- `DO9-DO16` 控制 8 路无刷白线方向下拉。
- `DIN1-DIN4` 读取 X/Y/Z1/Z2 原点。
- 设置页可配置地址、速度、阈值、极性。
- 手动页可测试门、XYZ、7 仓滚轮、TOF、原点。
- 导航点动作可调用取样/放样相关箱体动作。

不在本计划内：

- 不修改原地产项目目录。
- 不直接使用 AMKN8638 DO 串接 `0-5V` 速度线；DO 只控制外部通断器件。
- 不把 `RS485_2` 与步进驱动混用。
- 不做完整调度系统重构；外部 API 仍复用现有任务入口。

## 文件结构

新增：

- `src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py`：上位机 Denso 箱体 RPC 构造与事件解析测试。
- `src/agv_task/test/test_denso_cabin_actions_source.py`：导航点动作接入源码测试。
- `src/agv_ui/test/test_denso_cabin_ui_source.py`：设置页/手动页箱体控件源码测试。
- `src/agv_msgs/msg/DensoCabinState.msg`：Denso 箱体状态消息。
- `E:\项目\电装项目\下位机\source\denso_cabin.h`：下位机箱体配置、状态、命令接口声明。
- `E:\项目\电装项目\下位机\source\denso_cabin.c`：下位机箱体 IO、TOF、RS485 驱动封装和基础动作。

修改：

- `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py`：增加 IO/TOF/sequence RPC 构造与事件解析。
- `src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py`：识别 Denso 箱体事件并保留 RPC 响应。
- `src/agv_msgs/CMakeLists.txt`：安装 `DensoCabinState.msg`。
- `src/agv_task/src/action_dispatcher.cpp`：将 `TYPE_CUSTOM` 中的 Denso 箱体动作转为 MCU RPC。
- `src/agv_task/config/tasks.yaml`：示例导航点动作改为电装箱体动作。
- `src/agv_ui/include/agv_ui/RosBridge.h`、`src/agv_ui/src/RosBridge.cpp`：增加箱体 RPC 便捷调用。
- `src/agv_ui/include/agv_ui/pages/SettingsPage.h`、`src/agv_ui/src/pages/SettingsPage.cpp`：设置页改为电装箱体配置。
- `src/agv_ui/include/agv_ui/pages/ManualPage.h`、`src/agv_ui/src/pages/ManualPage.cpp`：手动页增加 7 仓与 XYZ 测试。
- `E:\项目\电装项目\下位机\source\protocol.h`、`E:\项目\电装项目\下位机\source\protocol.c`：注册 Denso RPC 设备。
- `E:\项目\电装项目\下位机\source\configpara.h`、`E:\项目\电装项目\下位机\source\UserVars.h`、`E:\项目\电装项目\下位机\source\UserVars.c`：保存 Denso 配置。
- `E:\项目\电装项目\下位机\AMKN8638.uvprojx`：加入 `denso_cabin.c`。

---

### Task 1: 上位机 Denso RPC 协议补全

**Files:**
- Modify: `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py`
- Test: `src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py`：

```python
import json

from agv_mcu_bridge.denso_cabin_protocol import (
    build_config_rpc,
    build_sequence_rpc,
    build_slot_rpc,
    build_tof_rpc,
    build_xyz_rpc,
    try_parse_denso_status_event,
)


def line_dict(line: bytes) -> dict:
    return json.loads(line.decode("ascii"))


def test_builds_slot_roller_blue_gate_and_direction_rpc():
    assert line_dict(build_slot_rpc("roll", slot=3, direction="in", speed_mv=2500)) == {
        "cmd": "rpc",
        "device": "slot",
        "op": "roll",
        "id": 3,
        "direction": "in",
        "speed_mv": 2500,
    }
    assert line_dict(build_slot_rpc("stop", slot=3)) == {
        "cmd": "rpc",
        "device": "slot",
        "op": "stop",
        "id": 3,
    }


def test_builds_xyz_home_and_move_slot_rpc():
    assert line_dict(build_xyz_rpc("home")) == {"cmd": "rpc", "device": "xyz", "op": "home"}
    assert line_dict(build_xyz_rpc("move_slot", slot=7)) == {
        "cmd": "rpc",
        "device": "xyz",
        "op": "move_slot",
        "slot": 7,
    }


def test_builds_tof_and_sequence_rpc():
    assert line_dict(build_tof_rpc("read", sensor=21)) == {
        "cmd": "rpc",
        "device": "sensor",
        "op": "tof_read",
        "id": 21,
    }
    assert line_dict(build_sequence_rpc("pickup", slot=2)) == {
        "cmd": "rpc",
        "device": "sequence",
        "op": "pickup",
        "slot": 2,
    }


def test_builds_config_set_rpc_for_common_speed_and_thresholds():
    payload = line_dict(build_config_rpc(
        "set",
        bldc_speed_mv=2500,
        tof_full_mm=120,
        tof_present_mm=350,
        stable_samples=3,
    ))
    assert payload == {
        "cmd": "rpc",
        "device": "config",
        "op": "set",
        "bldc_speed_mv": 2500,
        "tof_full_mm": 120,
        "tof_present_mm": 350,
        "stable_samples": 3,
    }


def test_parses_denso_status_event():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "x_home": 1,
        "y_home": 1,
        "z1_home": 0,
        "z2_home": 1,
        "tof_mm": 123,
        "slot": 4,
        "roller_running": 1,
    })
    assert event is not None
    assert event.origin_switch_ok is False
    assert event.tof_mm == 123
    assert event.slot == 4
    assert event.roller_running is True
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
$env:PYTHONPATH='src\agv_mcu_bridge;'+$env:PYTHONPATH
python -m pytest src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py -q
```

Expected: FAIL，提示 `build_config_rpc`、`build_sequence_rpc`、`build_tof_rpc` 或 `try_parse_denso_status_event` 不存在。

- [ ] **Step 3: 实现协议函数**

在 `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py` 增加：

```python
@dataclass(frozen=True)
class DensoStatusEvent:
    x_home: bool
    y_home: bool
    z1_home: bool
    z2_home: bool
    tof_mm: int
    slot: int
    roller_running: bool

    @property
    def origin_switch_ok(self) -> bool:
        return self.x_home and self.y_home and self.z1_home and self.z2_home


def build_tof_rpc(op: str, *, sensor: int | None = None) -> bytes:
    rpc_op = "tof_read" if op == "read" else op
    return _rpc("sensor", rpc_op, id=sensor)


def build_sequence_rpc(op: str, *, slot: int | None = None) -> bytes:
    return _rpc("sequence", op, slot=slot)


def build_config_rpc(op: str, **params) -> bytes:
    return _rpc("config", op, **params)


def try_parse_denso_status_event(payload: dict) -> DensoStatusEvent | None:
    if not isinstance(payload, Mapping):
        return None
    if payload.get("type") != "event":
        return None
    if payload.get("device") != "denso" or payload.get("event") != "status":
        return None
    return DensoStatusEvent(
        x_home=_coerce_bool(payload.get("x_home", payload.get("x", False))),
        y_home=_coerce_bool(payload.get("y_home", payload.get("y", False))),
        z1_home=_coerce_bool(payload.get("z1_home", payload.get("z1", False))),
        z2_home=_coerce_bool(payload.get("z2_home", payload.get("z2", False))),
        tof_mm=int(payload.get("tof_mm", 0) or 0),
        slot=int(payload.get("slot", 0) or 0),
        roller_running=_coerce_bool(payload.get("roller_running", False)),
    )
```

并把 `build_slot_rpc` 扩展为接受 `direction` 与 `speed_mv`：

```python
def build_slot_rpc(
    op: str,
    *,
    slot: int | None = None,
    speed: int | None = None,
    direction: str | None = None,
    speed_mv: int | None = None,
) -> bytes:
    return _rpc("slot", op, id=slot, speed=speed, direction=direction, speed_mv=speed_mv)
```

- [ ] **Step 4: 运行测试确认通过**

Run:

```powershell
$env:PYTHONPATH='src\agv_mcu_bridge;'+$env:PYTHONPATH
python -m pytest src/agv_mcu_bridge/test/test_denso_cabin_protocol.py src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py -q
```

Expected: PASS。

- [ ] **Step 5: 提交**

```powershell
git add src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py
git commit -m "feat: extend denso cabin rpc protocol"
```

---

### Task 2: 下位机 Denso 箱体配置和 IO 安全默认

**Files:**
- Create: `E:\项目\电装项目\下位机\source\denso_cabin.h`
- Create: `E:\项目\电装项目\下位机\source\denso_cabin.c`
- Modify: `E:\项目\电装项目\下位机\source\UserVars.h`
- Modify: `E:\项目\电装项目\下位机\source\UserVars.c`
- Modify: `E:\项目\电装项目\下位机\source\configpara.h`
- Modify: `E:\项目\电装项目\下位机\AMKN8638.uvprojx`
- Test: `src/agv_mcu_bridge/test/test_lower_denso_io_source.py`

- [ ] **Step 1: 写源码级失败测试**

创建 `src/agv_mcu_bridge/test/test_lower_denso_io_source.py`：

```python
from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_denso_cabin_sources_exist_and_are_in_keil_project():
    assert (LOWER / "source" / "denso_cabin.h").exists()
    assert (LOWER / "source" / "denso_cabin.c").exists()
    project = (LOWER / "AMKN8638.uvprojx").read_text(encoding="utf-8", errors="ignore")
    assert "denso_cabin.c" in project


def test_denso_io_map_uses_specified_do_din_and_dac():
    text = read("source/denso_cabin.c")
    for token in [
        "DENSO_SLOT_COUNT 7",
        "DENSO_ROLLER_COUNT 8",
        "DO1",
        "DO8",
        "DO9",
        "DO16",
        "DIN1",
        "DIN4",
        "DENSO_BLDC_SPEED_DAC_CH 1",
    ]:
        assert token in text


def test_denso_stop_all_clears_all_blue_gates_before_direction_changes():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_StopAllRollers" in text
    stop_idx = text.index("DensoCabin_StopAllRollers")
    assert text.index("DensoCabin_SetRollerDir", stop_idx) > stop_idx
    assert text.count("DensoCabin_SetBlueGate") >= 8


def test_denso_config_is_persisted_in_uservars():
    header = read("source/UserVars.h")
    source = read("source/UserVars.c")
    assert "DensoCabinConfig_t" in header
    assert "denso_cabin_cfg" in source
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_io_source.py -q
```

Expected: FAIL，因为 `denso_cabin.h/c` 还不存在。

- [ ] **Step 3: 新增 Denso 配置头文件**

创建 `E:\项目\电装项目\下位机\source\denso_cabin.h`，至少包含：

```c
#ifndef __DENSO_CABIN_H__
#define __DENSO_CABIN_H__

#include "config.h"

#define DENSO_SLOT_COUNT          7
#define DENSO_ROLLER_COUNT        8
#define DENSO_XYZ_AXIS_COUNT      4
#define DENSO_BLDC_SPEED_DAC_CH   1

typedef struct {
    INT8U  rs485_drive_uart;
    INT8U  rs485_tof_uart;
    INT8U  xyz_addr[DENSO_XYZ_AXIS_COUNT];
    INT8U  door_upper_addr;
    INT8U  door_lower_addr;
    INT8U  tof_cabin_end_addr;
    INT16U bldc_speed_mv;
    INT16U tof_present_mm;
    INT16U tof_full_mm;
    INT16U tof_clear_mm;
    INT8U  stable_samples;
    INT8U  home_polarity_mask;
    INT8U  door_polarity_mask;
    INT8U  roller_dir_invert_mask;
} DensoCabinConfig_t;

typedef struct {
    INT8U x_home;
    INT8U y_home;
    INT8U z1_home;
    INT8U z2_home;
    INT16U tof_mm;
    INT8U active_slot;
    INT8U roller_running;
    INT8U fault;
} DensoCabinState_t;

extern DensoCabinConfig_t denso_cabin_cfg;
extern DensoCabinState_t denso_cabin_state;

void DensoCabin_SetDefaults(void);
void DensoCabin_Init(void);
void DensoCabin_Poll10ms(void);
void DensoCabin_StopAllRollers(void);
INT8U DensoCabin_SetCommonSpeedMv(INT16U mv);
INT8U DensoCabin_RunRollers(INT8U slot, INT8U inbound);
INT8U DensoCabin_StopRollers(INT8U slot);
INT8U DensoCabin_ReadHomeInputs(void);

#endif
```

- [ ] **Step 4: 新增 Denso IO 实现**

创建 `E:\项目\电装项目\下位机\source\denso_cabin.c`，核心要求：

```c
#include "denso_cabin.h"
#include "AMKN8638_IOConfig.h"
#include "io_app.h"

DensoCabinConfig_t denso_cabin_cfg;
DensoCabinState_t denso_cabin_state;

static const INT16U s_blue_gate_do[DENSO_ROLLER_COUNT] = {
    DO1, DO2, DO3, DO4, DO5, DO6, DO7, DO8
};

static const INT16U s_dir_do[DENSO_ROLLER_COUNT] = {
    DO9, DO10, DO11, DO12, DO13, DO14, DO15, DO16
};

static const INT16U s_home_di[DENSO_XYZ_AXIS_COUNT] = {
    DIN1, DIN2, DIN3, DIN4
};

void DensoCabin_SetDefaults(void)
{
    denso_cabin_cfg.rs485_drive_uart = 2;
    denso_cabin_cfg.rs485_tof_uart = 5;
    denso_cabin_cfg.xyz_addr[0] = 1;
    denso_cabin_cfg.xyz_addr[1] = 2;
    denso_cabin_cfg.xyz_addr[2] = 3;
    denso_cabin_cfg.xyz_addr[3] = 4;
    denso_cabin_cfg.door_upper_addr = 11;
    denso_cabin_cfg.door_lower_addr = 12;
    denso_cabin_cfg.tof_cabin_end_addr = 21;
    denso_cabin_cfg.bldc_speed_mv = 2500;
    denso_cabin_cfg.tof_present_mm = 350;
    denso_cabin_cfg.tof_full_mm = 120;
    denso_cabin_cfg.tof_clear_mm = 600;
    denso_cabin_cfg.stable_samples = 3;
    denso_cabin_cfg.home_polarity_mask = 0x00;
    denso_cabin_cfg.door_polarity_mask = 0x00;
    denso_cabin_cfg.roller_dir_invert_mask = 0x00;
}

static void DensoCabin_SetBlueGate(INT8U roller_index, INT8U on)
{
    if (roller_index >= DENSO_ROLLER_COUNT) return;
    IO_WriteBit(s_blue_gate_do[roller_index], on ? 1 : 0);
}

void DensoCabin_StopAllRollers(void)
{
    INT8U i;
    for (i = 0; i < DENSO_ROLLER_COUNT; ++i) {
        DensoCabin_SetBlueGate(i, 0);
    }
    denso_cabin_state.roller_running = 0;
    denso_cabin_state.active_slot = 0;
}

static void DensoCabin_SetRollerDir(INT8U roller_index, INT8U inbound)
{
    INT8U value;
    if (roller_index >= DENSO_ROLLER_COUNT) return;
    value = inbound ? 1 : 0;
    if (denso_cabin_cfg.roller_dir_invert_mask & (1U << roller_index)) {
        value = value ? 0 : 1;
    }
    IO_WriteBit(s_dir_do[roller_index], value);
}
```

`IO_WriteBit(...)` 是当前下位机已有的单 IO 写函数，项目内 `protocol.c` 和 `user_xyapp.c` 已使用该函数。蓝线通断和方向输出都必须通过 `DensoCabin_SetBlueGate(...)`、`DensoCabin_SetRollerDir(...)` 两层封装，不允许业务流程直接写 DO。

- [ ] **Step 5: 接入 UserVars/flash 配置**

在 `UserVars.h` 声明 `denso_cabin_cfg`，在 `UserVars.c` 定义默认值，确保 `configpara.h` 的保存/恢复路径包含该结构体。不要删除已有地产项目配置字段；新增 Denso 字段即可。

- [ ] **Step 6: 加入 Keil 工程**

修改 `E:\项目\电装项目\下位机\AMKN8638.uvprojx`，将 `source\denso_cabin.c` 加入与 `protocol.c` 同组或用户应用组。

- [ ] **Step 7: 运行源码测试**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_io_source.py -q
```

Expected: PASS。

- [ ] **Step 8: 提交**

上位机测试提交：

```powershell
git add src/agv_mcu_bridge/test/test_lower_denso_io_source.py
git commit -m "test: guard denso lower io mapping"
```

下位机文件不在上位机 git 仓库中时，记录变更清单到提交说明或单独备份。

---

### Task 3: 下位机 RPC 设备处理

**Files:**
- Modify: `E:\项目\电装项目\下位机\source\protocol.h`
- Modify: `E:\项目\电装项目\下位机\source\protocol.c`
- Modify: `E:\项目\电装项目\下位机\source\denso_cabin.c`
- Test: `src/agv_mcu_bridge/test/test_lower_denso_rpc_source.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_mcu_bridge/test/test_lower_denso_rpc_source.py`：

```python
from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_protocol_dispatches_new_denso_devices():
    text = read("source/protocol.c")
    for device in [
        'strcmp(cmd->device, "door")',
        'strcmp(cmd->device, "xyz")',
        'strcmp(cmd->device, "slot")',
        'strcmp(cmd->device, "sensor")',
        'strcmp(cmd->device, "sequence")',
    ]:
        assert device in text


def test_protocol_parses_denso_fields():
    text = read("source/protocol.c")
    for field in [
        '"slot"',
        '"direction"',
        '"speed_mv"',
        '"bldc_speed_mv"',
        '"tof_full_mm"',
        '"stable_samples"',
    ]:
        assert field in text


def test_denso_rpc_handlers_stop_all_on_fault_paths():
    text = read("source/protocol.c")
    assert "DensoCabin_StopAllRollers()" in text
    assert "Protocol_HandleSequenceRpc" in text
    assert "Protocol_HandleSlotRpc" in text
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_rpc_source.py -q
```

Expected: FAIL，因为 `protocol.c` 尚未注册新设备。

- [ ] **Step 3: 扩展命令结构**

在 `protocol.h` 的 `ProtocolCmd_t` 中加入：

```c
INT8U slot;
char direction[12];
INT16S speed_mv;
INT16S bldc_speed_mv;
INT16S tof_present_mm;
INT16S tof_full_mm;
INT16S tof_clear_mm;
INT8S stable_samples;
```

在 `Protocol_Parse` 中初始化并解析这些字段：

```c
cmd->slot = (INT8U)Json_GetIntDefault(json, "slot", 0);
Json_GetString(json, "direction", cmd->direction, sizeof(cmd->direction));
cmd->speed_mv = Json_GetIntDefault(json, "speed_mv", -1);
cmd->bldc_speed_mv = Json_GetIntDefault(json, "bldc_speed_mv", -1);
cmd->tof_present_mm = Json_GetIntDefault(json, "tof_present_mm", -1);
cmd->tof_full_mm = Json_GetIntDefault(json, "tof_full_mm", -1);
cmd->tof_clear_mm = Json_GetIntDefault(json, "tof_clear_mm", -1);
cmd->stable_samples = (INT8S)Json_GetIntDefault(json, "stable_samples", -1);
```

- [ ] **Step 4: 增加 RPC 处理函数**

在 `protocol.c` 增加：

```c
static void Protocol_HandleSlotRpc(const ProtocolCmd_t *cmd)
{
    INT8U inbound = (strcmp(cmd->direction, "out") == 0) ? 0 : 1;
    if (strcmp(cmd->op, "roll") == 0) {
        if (cmd->speed_mv >= 0) {
            DensoCabin_SetCommonSpeedMv((INT16U)cmd->speed_mv);
        }
        Protocol_SendAck(DensoCabin_RunRollers(cmd->id, inbound), "slot", cmd->op, "slot roller command");
    } else if (strcmp(cmd->op, "stop") == 0) {
        DensoCabin_StopRollers(cmd->id);
        Protocol_SendAck(1, "slot", cmd->op, "slot roller stopped");
    } else {
        Protocol_SendAck(0, "slot", cmd->op, "unknown op");
    }
}
```

同时增加 `Protocol_HandleDoorRpc`、`Protocol_HandleXyzRpc`、`Protocol_HandleSensorRpc`、`Protocol_HandleSequenceRpc`。第一版允许 `door/xyz` 只做 Modbus 命令封装和 ACK；`sequence` 必须在失败或停止路径调用 `DensoCabin_StopAllRollers()`。

- [ ] **Step 5: 接入总分发**

在 `Protocol_HandleRpc` 中按设备名分发：

```c
else if (strcmp(cmd->device, "door") == 0) {
    Protocol_HandleDoorRpc(cmd);
}
else if (strcmp(cmd->device, "xyz") == 0) {
    Protocol_HandleXyzRpc(cmd);
}
else if (strcmp(cmd->device, "slot") == 0) {
    Protocol_HandleSlotRpc(cmd);
}
else if (strcmp(cmd->device, "sensor") == 0) {
    Protocol_HandleSensorRpc(cmd);
}
else if (strcmp(cmd->device, "sequence") == 0) {
    Protocol_HandleSequenceRpc(cmd);
}
```

- [ ] **Step 6: 运行源码测试**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_rpc_source.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add src/agv_mcu_bridge/test/test_lower_denso_rpc_source.py
git commit -m "test: guard denso lower rpc handlers"
```

---

### Task 4: RS485 TOF 与步进驱动基础动作

**Files:**
- Modify: `E:\项目\电装项目\下位机\source\denso_cabin.h`
- Modify: `E:\项目\电装项目\下位机\source\denso_cabin.c`
- Modify: `E:\项目\电装项目\下位机\source\user_modbusapp.c`
- Test: `src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py`：

```python
from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_tof_reads_hl_las1_register_zero_on_uart5():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_ReadTofMm" in text
    assert "0x0000" in text
    assert "denso_cabin_cfg.rs485_tof_uart" in text
    assert "tof_cabin_end_addr" in text


def test_drive_bus_uses_rs485_drive_uart_and_addresses():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_DoorCommand" in text
    assert "DensoCabin_XyzMoveSlot" in text
    assert "denso_cabin_cfg.rs485_drive_uart" in text
    assert "door_upper_addr" in text
    assert "xyz_addr" in text


def test_tof_poll_has_stable_samples_and_timeout_fault():
    text = read("source/denso_cabin.c")
    assert "stable_samples" in text
    assert "tof_full_mm" in text
    assert "motion_timeout" in text or "motion_timeout_ms" in text
    assert "denso_cabin_state.fault" in text
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py -q
```

Expected: FAIL。

- [ ] **Step 3: 实现 TOF 读取函数**

在 `denso_cabin.c` 中实现 `DensoCabin_ReadTofMm`：

```c
INT8U DensoCabin_ReadTofMm(INT8U sensor_addr, INT16U *out_mm)
{
    INT16U value = 0;
    INT8U ok;
    ok = Modbus_ReadHoldingRegister(
        denso_cabin_cfg.rs485_tof_uart,
        sensor_addr,
        0x0000,
        &value
    );
    if (ok) {
        *out_mm = value;
        denso_cabin_state.tof_mm = value;
    }
    return ok;
}
```

在 `denso_cabin.c` 内新增静态包装函数 `DensoCabin_ModbusReadHoldingRegister(...)`。这个包装函数负责调用 `user_modbusapp.c` 中现有 Modbus 发送/接收能力；上层只能调用 `DensoCabin_ReadTofMm(...)`，不要在 RPC 或 sequence 流程里直接拼 Modbus 帧。

- [ ] **Step 4: 实现门和 XYZ 基础函数**

在 `denso_cabin.c` 中增加：

```c
INT8U DensoCabin_DoorCommand(INT8U upper, INT8U open)
{
    INT8U addr = upper ? denso_cabin_cfg.door_upper_addr : denso_cabin_cfg.door_lower_addr;
    return DensoCabin_ModbusDriveCommand(denso_cabin_cfg.rs485_drive_uart, addr, open ? DENSO_DRIVE_OPEN : DENSO_DRIVE_CLOSE);
}

INT8U DensoCabin_XyzMoveSlot(INT8U slot)
{
    if (slot < 1 || slot > DENSO_SLOT_COUNT) return 0;
    return DensoCabin_ModbusXyzTarget(denso_cabin_cfg.rs485_drive_uart, slot);
}
```

驱动器寄存器不得写成散落的魔法数字。执行本任务时先在 `denso_cabin.c` 顶部建立常量表，常量名必须包含来源设备和用途，例如 `MD2865_REG_TARGET_POS_LOW`、`MD2865_REG_START_MOVE`、`UML244R_REG_PA50_CTRL`、`UML244R_REG_PA51_POS_TURNS`、`UML244R_REG_PA52_POS_PULSES`。每个常量旁边用一行注释标注来自 `md_2865-485通讯手册` 或 `UML244R驱动器说明书V3.0版` 的参数名/寄存器名。

- [ ] **Step 5: 实现滚轮运动到位监控**

在 `DensoCabin_Poll10ms` 中：

- 只在 `denso_cabin_state.roller_running == 1` 时轮询 TOF。
- 每次读取 `tof_cabin_end_addr` 的 `0x0000` 距离。
- 连续 `stable_samples` 次满足 `tof_full_mm` 后调用 `DensoCabin_StopAllRollers()`。
- 超过 `motion_timeout_ms` 后置 `denso_cabin_state.fault = 1` 并停止全部滚轮。

- [ ] **Step 6: 运行源码测试**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add src/agv_mcu_bridge/test/test_lower_denso_modbus_source.py
git commit -m "test: guard denso modbus motion sources"
```

---

### Task 5: ROS mcu_bridge 事件状态接入

**Files:**
- Create: `src/agv_msgs/msg/DensoCabinState.msg`
- Modify: `src/agv_msgs/CMakeLists.txt`
- Modify: `src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py`
- Test: `src/agv_mcu_bridge/test/test_mcu_bridge_denso_event_source.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_mcu_bridge/test/test_mcu_bridge_denso_event_source.py`：

```python
from pathlib import Path


SOURCE = Path("src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py")


def test_mcu_bridge_imports_and_parses_denso_status_event():
    text = SOURCE.read_text(encoding="utf-8")
    assert "try_parse_denso_status_event" in text
    assert "_publish_denso_status_event" in text
    assert "DensoCabinState" in text
    assert "denso_cabin_state" in text
    assert "_denso_origin_switch_ok" in text
    assert "_denso_tof_mm" in text


def test_mcu_bridge_handles_denso_event_before_generic_rpc_response():
    text = SOURCE.read_text(encoding="utf-8")
    event_idx = text.index("try_parse_denso_status_event")
    rpc_idx = text.index("self._rpc_responses.append")
    assert event_idx < rpc_idx


def test_denso_cabin_state_message_is_declared():
    msg = Path("src/agv_msgs/msg/DensoCabinState.msg")
    cmake = Path("src/agv_msgs/CMakeLists.txt")
    text = msg.read_text(encoding="utf-8")
    assert "bool x_home" in text
    assert "uint16 tof_mm" in text
    assert "bool roller_running" in text
    assert "DensoCabinState.msg" in cmake.read_text(encoding="utf-8")
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_mcu_bridge_denso_event_source.py -q
```

Expected: FAIL。

- [ ] **Step 3: 新增 ROS 消息**

创建 `src/agv_msgs/msg/DensoCabinState.msg`：

```text
std_msgs/Header header
bool x_home
bool y_home
bool z1_home
bool z2_home
bool origin_switch_ok
uint16 tof_mm
uint8 active_slot
bool roller_running
bool fault
```

在 `src/agv_msgs/CMakeLists.txt` 的 `rosidl_generate_interfaces` 列表中加入：

```cmake
"msg/DensoCabinState.msg"
```

- [ ] **Step 4: 导入并解析 Denso 事件**

在 `mcu_bridge_node.py` 从 `denso_cabin_protocol` 导入：

```python
from .denso_cabin_protocol import try_parse_denso_status_event
```

从 `agv_msgs.msg` 导入：

```python
DensoCabinState,
```

在节点初始化中增加状态字段：

```python
self._denso_origin_switch_ok = False
self._denso_tof_mm = 0
self._denso_active_slot = 0
self._denso_roller_running = False
self._denso_fault = False
self._pub_denso = self.create_publisher(DensoCabinState, "denso_cabin_state", 10)
```

在 `_handle_serial_line` 中，在 generic RPC response 之前解析：

```python
denso_event = try_parse_denso_status_event(payload)
if denso_event is not None:
    self._publish_denso_status_event(denso_event)
    return
```

增加方法：

```python
def _publish_denso_status_event(self, event) -> None:
    self._denso_origin_switch_ok = bool(event.origin_switch_ok)
    self._denso_tof_mm = int(event.tof_mm)
    self._denso_active_slot = int(event.slot)
    self._denso_roller_running = bool(event.roller_running)
    msg = DensoCabinState()
    msg.header.stamp = self.get_clock().now().to_msg()
    msg.x_home = bool(event.x_home)
    msg.y_home = bool(event.y_home)
    msg.z1_home = bool(event.z1_home)
    msg.z2_home = bool(event.z2_home)
    msg.origin_switch_ok = bool(event.origin_switch_ok)
    msg.tof_mm = max(0, min(65535, int(event.tof_mm)))
    msg.active_slot = max(0, min(255, int(event.slot)))
    msg.roller_running = bool(event.roller_running)
    msg.fault = bool(getattr(event, "fault", False))
    self._pub_denso.publish(msg)
```

- [ ] **Step 5: 运行测试**

Run:

```powershell
$env:PYTHONPATH='src\agv_mcu_bridge;src\agv_msgs;'+$env:PYTHONPATH
python -m pytest src/agv_mcu_bridge/test/test_mcu_bridge_denso_event_source.py -q
```

Expected: PASS。

- [ ] **Step 6: 提交**

```powershell
git add src/agv_msgs/msg/DensoCabinState.msg src/agv_msgs/CMakeLists.txt src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py src/agv_mcu_bridge/test/test_mcu_bridge_denso_event_source.py
git commit -m "feat: track denso cabin status events"
```

---

### Task 6: 导航点动作接入

**Files:**
- Modify: `src/agv_task/src/action_dispatcher.cpp`
- Modify: `src/agv_task/config/tasks.yaml`
- Test: `src/agv_task/test/test_denso_cabin_actions_source.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_task/test/test_denso_cabin_actions_source.py`：

```python
from pathlib import Path


DISPATCHER = Path("src/agv_task/src/action_dispatcher.cpp")
TASKS = Path("src/agv_task/config/tasks.yaml")


def test_action_dispatcher_routes_denso_custom_actions_to_mcu_rpc():
    text = DISPATCHER.read_text(encoding="utf-8", errors="ignore")
    assert "denso.sequence.pickup" in text
    assert "denso.sequence.unload" in text
    assert "denso.slot.roll" in text
    assert "\"cmd\":\"rpc\"" in text
    assert "\"device\":\"sequence\"" in text


def test_tasks_yaml_contains_denso_navigation_point_actions():
    text = TASKS.read_text(encoding="utf-8", errors="ignore")
    assert "denso.sequence.pickup" in text
    assert "denso.sequence.unload" in text
    assert "targetCabin" in text or "sourceCabin" in text
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_task/test/test_denso_cabin_actions_source.py -q
```

Expected: FAIL。

- [ ] **Step 3: 在 ActionDispatcher 增加 Denso custom 动作**

在 `TYPE_CUSTOM` 分支中解析 `params_json` 的 `name` 或 `action` 字段，支持：

- `denso.sequence.pickup` -> `{"cmd":"rpc","device":"sequence","op":"pickup","slot":N}`
- `denso.sequence.unload` -> `{"cmd":"rpc","device":"sequence","op":"unload","slot":N}`
- `denso.slot.roll` -> `{"cmd":"rpc","device":"slot","op":"roll","id":N,"direction":"in|out"}`
- `denso.slot.stop` -> `{"cmd":"rpc","device":"slot","op":"stop","id":N}`
- `denso.xyz.home` -> `{"cmd":"rpc","device":"xyz","op":"home"}`
- `denso.xyz.move_slot` -> `{"cmd":"rpc","device":"xyz","op":"move_slot","slot":N}`

发送方式使用现有 `McuCommand::CMD_RAW`，将 JSON line 放入 `param_str`。

- [ ] **Step 4: 修改 tasks.yaml 示例**

在取样点动作中加入：

```yaml
- type: 99
  name: denso.sequence.pickup
  params_json: '{"action":"denso.sequence.pickup","slot":1}'
  timeout_ms: 120000
  critical: true
```

在放样点动作中加入：

```yaml
- type: 99
  name: denso.sequence.unload
  params_json: '{"action":"denso.sequence.unload","slot":1}'
  timeout_ms: 120000
  critical: true
```

- [ ] **Step 5: 运行测试**

Run:

```powershell
python -m pytest src/agv_task/test/test_denso_cabin_actions_source.py -q
```

Expected: PASS。

- [ ] **Step 6: 提交**

```powershell
git add src/agv_task/src/action_dispatcher.cpp src/agv_task/config/tasks.yaml src/agv_task/test/test_denso_cabin_actions_source.py
git commit -m "feat: route denso cabin actions from tasks"
```

---

### Task 7: 设置页改为电装箱体配置

**Files:**
- Modify: `src/agv_ui/include/agv_ui/pages/SettingsPage.h`
- Modify: `src/agv_ui/src/pages/SettingsPage.cpp`
- Modify: `src/agv_ui/include/agv_ui/RosBridge.h`
- Modify: `src/agv_ui/src/RosBridge.cpp`
- Test: `src/agv_ui/test/test_denso_cabin_ui_source.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_ui/test/test_denso_cabin_ui_source.py`：

```python
from pathlib import Path


SETTINGS = Path("src/agv_ui/src/pages/SettingsPage.cpp")
MANUAL = Path("src/agv_ui/src/pages/ManualPage.cpp")
BRIDGE = Path("src/agv_ui/src/RosBridge.cpp")


def test_settings_page_uses_denso_cabin_labels_and_rpc_fields():
    text = SETTINGS.read_text(encoding="utf-8", errors="ignore")
    for token in [
        "电装箱体配置",
        "RS485_1",
        "RS485_2",
        "上门地址",
        "下门地址",
        "公共无刷速度",
        "TOF完全到位",
        "X原点",
        "Z2原点",
        "bldc_speed_mv",
        "tof_full_mm",
    ]:
        assert token in text


def test_ros_bridge_has_denso_rpc_helpers():
    text = BRIDGE.read_text(encoding="utf-8", errors="ignore")
    assert "sendDensoRpc" in text
    assert "sequence" in text
    assert "slot" in text


def test_manual_page_has_denso_slot_and_xyz_controls():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    for token in ["1仓", "7仓", "XYZ", "回原点", "TOF距离", "入仓", "出仓"]:
        assert token in text
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: FAIL。

- [ ] **Step 3: RosBridge 增加 Denso RPC helper**

在 `RosBridge.h` 增加：

```cpp
Q_INVOKABLE void sendDensoRpc(const QString& device, const QString& op, int id = 0, const QJsonObject& params = {});
```

在 `RosBridge.cpp` 中组装 JSON：

```cpp
QJsonObject body;
body["cmd"] = "rpc";
body["device"] = device;
body["op"] = op;
if (id > 0) body["id"] = id;
for (auto it = params.begin(); it != params.end(); ++it) body[it.key()] = it.value();
requestMcuRpc(QString::fromUtf8(QJsonDocument(body).toJson(QJsonDocument::Compact)));
```

- [ ] **Step 4: 设置页替换箱体卡片**

把原“仓门/推杆硬件配置”卡片改为“电装箱体配置”，至少包含：

- RS485_1 波特率。
- RS485_2 波特率。
- 上门地址、下门地址。
- X/Y/Z1/Z2 地址。
- TOF 地址。
- 公共无刷速度 mV。
- `present_mm`、`full_mm`、`clear_mm`、`stable_samples`。
- 原点/方向极性配置。
- 保存按钮发送 `{"device":"config","op":"set",...}`。

- [ ] **Step 5: 运行源码测试**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: PASS。

- [ ] **Step 6: 提交**

```powershell
git add src/agv_ui/include/agv_ui/RosBridge.h src/agv_ui/src/RosBridge.cpp src/agv_ui/include/agv_ui/pages/SettingsPage.h src/agv_ui/src/pages/SettingsPage.cpp src/agv_ui/test/test_denso_cabin_ui_source.py
git commit -m "feat: add denso cabin settings controls"
```

---

### Task 8: 手动页增加 7 仓和 XYZ 测试

**Files:**
- Modify: `src/agv_ui/include/agv_ui/pages/ManualPage.h`
- Modify: `src/agv_ui/src/pages/ManualPage.cpp`
- Test: `src/agv_ui/test/test_denso_cabin_ui_source.py`

- [ ] **Step 1: 扩展测试**

在 `src/agv_ui/test/test_denso_cabin_ui_source.py` 增加：

```python
def test_manual_page_sends_specific_denso_rpc_ops():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    for token in [
        'sendDensoRpc("door", "open"',
        'sendDensoRpc("door", "close"',
        'sendDensoRpc("xyz", "home"',
        'sendDensoRpc("xyz", "move_slot"',
        'sendDensoRpc("slot", "roll"',
        'sendDensoRpc("slot", "stop"',
        'sendDensoRpc("sensor", "tof_read"',
    ]:
        assert token in text
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: FAIL。

- [ ] **Step 3: 增加手动控件**

在 `ManualPage.cpp` 的箱体手动控制区域加入：

- 上门打开/关闭。
- 下门打开/关闭。
- XYZ 回原点。
- XYZ 移动到 1-7 仓。
- 1-7 仓滚轮入仓/出仓/停止。
- XYZ 滚轮入仓/出仓/停止。
- TOF 读取。

每个动作通过 `bridge_->sendDensoRpc(...)` 发送，滚轮类按钮必须提供停止按钮和短超时保护。

- [ ] **Step 4: 运行测试**

Run:

```powershell
python -m pytest src/agv_ui/test/test_denso_cabin_ui_source.py -q
```

Expected: PASS。

- [ ] **Step 5: 提交**

```powershell
git add src/agv_ui/include/agv_ui/pages/ManualPage.h src/agv_ui/src/pages/ManualPage.cpp src/agv_ui/test/test_denso_cabin_ui_source.py
git commit -m "feat: add denso cabin manual controls"
```

---

### Task 9: API 状态与任务结果接入箱体状态

**Files:**
- Modify: `src/agv_api/agv_api/api_node.py`
- Modify: `src/agv_api/agv_api/http_server.py`
- Modify: `src/agv_api/agv_api/task_store.py`
- Test: `src/agv_api/test/test_denso_cabin_api_status.py`

- [ ] **Step 1: 写失败测试**

创建 `src/agv_api/test/test_denso_cabin_api_status.py`：

```python
from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, vehicle_status
from agv_api.task_store import TaskStore


def test_vehicle_status_reports_denso_pickup_readiness_details():
    cabins = CabinStateStore()
    ctx = ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore("AGV-01", cabins),
        xyz_homed=True,
        origin_switch_ok=True,
        laser_ready=True,
        door_open=True,
        tray_in_position=True,
    )
    status = vehicle_status(ctx)
    assert status["pickupReadiness"]["ready"] is True
    assert status["pickupReadiness"]["details"]["originSwitchOk"] is True


def test_cabin_store_can_update_full_sensor_from_tof_sequence():
    cabins = CabinStateStore()
    cabins.mark_picked(3, rfid="R1", code="C1")
    api = cabins.to_api_list()
    assert api[2]["loc"] == 3
    assert api[2]["status"] == "FULL"
    assert api[2]["fullSensor"] is True


def test_api_node_subscribes_to_denso_cabin_state_source():
    from pathlib import Path
    text = Path("src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert "DensoCabinState" in text
    assert "denso_cabin_state" in text
    assert "_on_denso_cabin_state" in text
```

- [ ] **Step 2: 运行测试**

Run:

```powershell
$env:PYTHONPATH='src\agv_api;'+$env:PYTHONPATH
python -m pytest src/agv_api/test/test_denso_cabin_api_status.py -q
```

Expected: FAIL，因为 `api_node.py` 尚未订阅 `denso_cabin_state`。

- [ ] **Step 3: API node 订阅箱体状态**

在 `api_node.py` 导入：

```python
from agv_msgs.msg import DensoCabinState
```

在 `AgvApiNode.__init__` 中创建订阅：

```python
self._denso_sub = self.create_subscription(
    DensoCabinState,
    "denso_cabin_state",
    self._on_denso_cabin_state,
    10,
)
```

增加回调：

```python
def _on_denso_cabin_state(self, msg: DensoCabinState) -> None:
    self._ctx.origin_switch_ok = bool(msg.origin_switch_ok)
    self._ctx.xyz_homed = bool(msg.origin_switch_ok)
    self._ctx.laser_ready = int(msg.tof_mm) > 0 and not bool(msg.fault)
    self._ctx.tray_in_position = int(msg.active_slot) > 0
    self._ctx.error_code = "DENSO_CABIN_FAULT" if bool(msg.fault) else ""
    self._ctx.error_msg = "Denso cabin fault" if bool(msg.fault) else ""
```

- [ ] **Step 4: 运行 API 测试全集**

Run:

```powershell
$env:PYTHONPATH='src\agv_api;src\agv_mcu_bridge;'+$env:PYTHONPATH
python -m pytest src/agv_api/test src/agv_mcu_bridge/test/test_denso_cabin_io_protocol.py -q
```

Expected: PASS。

- [ ] **Step 5: 提交**

```powershell
git add src/agv_api/agv_api/api_node.py src/agv_api/agv_api/http_server.py src/agv_api/agv_api/task_store.py src/agv_api/test/test_denso_cabin_api_status.py
git commit -m "feat: expose denso cabin readiness in api"
```

---

### Task 10: 最终验证和现场联调清单

**Files:**
- Modify: `README.md`
- Modify: `src/agv_mcu_bridge/README.md`
- Modify: `docs/superpowers/specs/2026-05-17-denso-io-allocation-design.md`

- [ ] **Step 1: 运行上位机测试**

Run:

```powershell
$env:PYTHONPATH='src\agv_api;src\agv_mcu_bridge;'+$env:PYTHONPATH
python -m pytest src/agv_api/test src/agv_mcu_bridge/test src/agv_task/test src/agv_ui/test -q
```

Expected: PASS。

- [ ] **Step 2: 编译 Python 模块**

Run:

```powershell
python -m compileall -q src/agv_api/agv_api src/agv_mcu_bridge/agv_mcu_bridge
```

Expected: exit code 0。

- [ ] **Step 3: 编译 ROS 工作区**

Run:

```powershell
colcon build --packages-select agv_msgs agv_mcu_bridge agv_api agv_task agv_ui
```

Expected: PASS。如果当前 Windows shell 没有 ROS/colcon，记录“未在本机 shell 验证 colcon”，并在目标 Ubuntu 工控机上执行。

- [ ] **Step 4: 下位机 Keil 编译**

在 Keil 打开：

```text
E:\项目\电装项目\下位机\AMKN8638.uvprojx
```

执行 Rebuild，要求：

- 无编译错误。
- 无新增与 UART2/UART5/DAC1/DIN/DO 冲突相关错误。
- 生成 hex/bin 后备份版本号。

- [ ] **Step 5: 空载台架测试**

按顺序验证：

1. 上电后 `DO1-DO8` 全部关闭，所有蓝线通断门断开。
2. `DAC1/AO1` 输出配置速度电压，未开蓝线时所有滚轮不转。
3. 单独打开 `DO1`，只有 1 仓滚轮转。
4. 单独打开 `DO8`，只有 XYZ 滚轮转。
5. 切换 `DO9-DO16`，对应滚轮方向变化。
6. `DIN1-DIN4` 原点开关状态能在事件中变化。
7. `RS485_2` 能读取 HL-LAS1-4M 距离。
8. TOF 达到 `full_mm` 后滚轮自动停止。

- [ ] **Step 6: 提交文档更新**

```powershell
git add README.md src/agv_mcu_bridge/README.md docs/superpowers/specs/2026-05-17-denso-io-allocation-design.md
git commit -m "docs: document denso cabin bringup checklist"
```

---

## 执行顺序

推荐按以下顺序执行：

1. Task 1：上位机 RPC 协议，先把命令格式稳定下来。
2. Task 2-4：下位机 IO、RPC、RS485/TOF，先能台架手动跑。
3. Task 5：mcu_bridge 状态接入，让上位机知道下位机状态。
4. Task 7-8：设置页和手动页，方便现场调试。
5. Task 6：导航点动作接入。
6. Task 9：外部 API 状态补齐。
7. Task 10：整体验证和现场联调。

## 风险和保护

- `DO1-DO8` 不能直接承载模拟速度线，必须驱动外部 PhotoMOS/模拟开关/继电器。
- 蓝线关闭时必须被拉到 `0V`，不能悬空。
- 滚轮启用前先设置方向，滚轮运行时禁止切方向。
- 任意故障路径必须调用 `DensoCabin_StopAllRollers()`。
- 硬件急停当前测试阶段默认关闭，但代码路径必须保留；后续打开 `HARD_ESTOP_EN=1` 时，滚轮/门/XYZ 动作必须被急停拦截。
