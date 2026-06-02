# MCU Hardware Configuration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an extensible upper/lower computer RPC channel and a settings-page hardware editor whose motor/servo configuration is saved in AMKN8638 Flash and takes effect after lower-computer restart.

**Architecture:** AMKN8638 owns hardware configuration and executes high-level bay commands from Flash-backed settings. `agv_mcu_bridge` exposes a generic `mcu_rpc` ROS service and sends high-level `rpc/device/op` JSON over UART. The Qt settings page edits one row per bay and saves through the service.

**Tech Stack:** AMKN8638 C firmware, W25QXX SPI Flash, UART JSON lines, ROS 2 Python `rclpy`, custom `agv_msgs/srv/McuRpc`, Qt6 Widgets/C++17, pytest source-contract tests.

---

## File Structure

- Modify `E:/项目/地产机器人/下位机(FreeRTOS)/AMKNxxxx_FreeRTOS_V1.31.01_20251119/AMKNxxxx_FreeRTOS_V1.31.01_20251119/source/protocol.h`: extend parsed command fields and buffer size.
- Modify `E:/项目/地产机器人/下位机(FreeRTOS)/AMKNxxxx_FreeRTOS_V1.31.01_20251119/AMKNxxxx_FreeRTOS_V1.31.01_20251119/source/protocol.c`: add Flash-backed bay config, RPC parser, JSON responses, and high-level bay execution.
- Create `src/agv_msgs/srv/McuRpc.srv`: generic JSON request/response service.
- Modify `src/agv_msgs/CMakeLists.txt`: register the service.
- Modify `src/agv_mcu_bridge/agv_mcu_bridge/stm32_protocol.py`: build high-level RPC JSON lines and bundled config commands.
- Modify `src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py`: add `mcu_rpc` service, line-response handling, and high-level bay command dispatch.
- Modify `src/agv_mcu_bridge/config/mcu_bridge.yaml`: remove motor/servo mapping arrays; keep serial settings.
- Modify `src/agv_ui/include/agv_ui/RosBridge.h` and `src/agv_ui/src/RosBridge.cpp`: add `requestMcuRpc` and response signal.
- Modify `src/agv_ui/include/agv_ui/pages/SettingsPage.h` and `src/agv_ui/src/pages/SettingsPage.cpp`: add hardware config form.
- Modify tests under `src/agv_mcu_bridge/test`, `src/agv_ui/test`, and `src/agv_task/test`.

---

### Task 1: Lower-Computer RPC and Flash Config

**Files:**
- Modify: lower `source/protocol.h`
- Modify: lower `source/protocol.c`

- [ ] **Step 1: Increase command capacity and parsed fields**

In `protocol.h`, set:

```c
#define PROTOCOL_BUF_SIZE 512
```

Extend `ProtocolCmd_t` with:

```c
char device[16];
char op[24];
INT32S value;
INT32S motor_id;
INT32S motor_dir;
INT32S motor_pulses;
INT32S motor_speed;
INT32S left_servo_id;
INT32S right_servo_id;
INT32S left_open_angle;
INT32S left_close_angle;
INT32S right_open_angle;
INT32S right_close_angle;
INT32S servo_speed;
INT32S door_delay_ms;
```

- [ ] **Step 2: Add Flash config types and defaults**

In `protocol.c`, add a static config block:

```c
#define AGV_HW_CFG_MAGIC 0x31475641UL
#define AGV_HW_CFG_VERSION 1
#define AGV_BAY_COUNT 4
#define AGV_CFG_FLASH_SECTOR W25QXX_ZDY_STARTSECTOR
#define AGV_CFG_FLASH_ADDR ((INT32U)AGV_CFG_FLASH_SECTOR * W25QXX_SECTOR_SIZE)
```

Add bay/config structs and default values:

```c
typedef struct {
    INT8U bay_id;
    INT8U motor_id;
    INT8U motor_dir;
    INT8U left_servo_id;
    INT8U right_servo_id;
    INT32U motor_pulses;
    INT16U motor_speed;
    INT16U left_open_angle;
    INT16U left_close_angle;
    INT16U right_open_angle;
    INT16U right_close_angle;
    INT16U servo_speed;
} AgvBayConfig_t;

typedef struct {
    INT32U magic;
    INT16U version;
    INT16U size;
    INT16U checksum;
    INT16U door_delay_ms;
    AgvBayConfig_t bays[AGV_BAY_COUNT];
} AgvHardwareConfig_t;
```

- [ ] **Step 3: Implement checksum/load/save/defaults**

Add functions in `protocol.c`:

```c
static INT16U AgvCfg_Checksum(const AgvHardwareConfig_t *cfg);
static void AgvCfg_LoadDefaults(void);
static INT8U AgvCfg_IsValid(const AgvHardwareConfig_t *cfg);
static INT8U AgvCfg_Load(void);
static INT8U AgvCfg_Save(void);
static AgvBayConfig_t *AgvCfg_FindBay(INT8U bay_id);
```

Use `W25QXX_Read`, `W25QXX_Ctrl(CMD_W25QXX_SECTOR_ERASE, AGV_CFG_FLASH_SECTOR)`, and `W25QXX_Write`.

- [ ] **Step 4: Extend parser helpers**

Add lightweight helpers:

```c
static void Json_GetString(const char *json, const char *key, char *out, INT8U out_len);
static INT32S Json_GetIntDefault(const char *json, const char *key, INT32S fallback);
```

Populate `device`, `op`, and all numeric config fields in `Protocol_Parse`.

- [ ] **Step 5: Add RPC execution**

Add:

```c
static void Protocol_HandleRpc(const ProtocolCmd_t *cmd);
static void Protocol_HandleConfigRpc(const ProtocolCmd_t *cmd);
static void Protocol_HandleBayRpc(const ProtocolCmd_t *cmd);
static void Protocol_HandleSystemRpc(const ProtocolCmd_t *cmd);
static void Protocol_SendConfigJson(void);
static void Protocol_SendAck(INT8U ok, const char *device, const char *op, const char *detail);
```

Map:

- `device=bay, op=open`: right servo open, delay, left servo open.
- `device=bay, op=close`: left servo close, delay, right servo close.
- `device=bay, op=push`: configured motor direction.
- `device=bay, op=retract`: opposite motor direction.
- `device=config, op=get`: send full config JSON.
- `device=config, op=set_bay`: update one bay in RAM.
- `device=config, op=save`: write Flash.
- `device=config, op=defaults`: load defaults in RAM.
- `device=system, op=reset`: call `SysLib_Ctrl(CMD_SYSLIB_RESET, 0)` after ACK.

- [ ] **Step 6: Load config at protocol init**

In `Protocol_Init()`, call `AgvCfg_Load()` after clearing buffers. If load fails, defaults are already active.

---

### Task 2: ROS Message and Bridge RPC Service

**Files:**
- Create: `src/agv_msgs/srv/McuRpc.srv`
- Modify: `src/agv_msgs/CMakeLists.txt`
- Modify: `src/agv_mcu_bridge/agv_mcu_bridge/stm32_protocol.py`
- Modify: `src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py`
- Modify: `src/agv_mcu_bridge/config/mcu_bridge.yaml`

- [ ] **Step 1: Add generic service**

Create `src/agv_msgs/srv/McuRpc.srv`:

```text
string request_json
---
bool success
string response_json
string detail
```

Add `srv/McuRpc.srv` to `srv_files` in `src/agv_msgs/CMakeLists.txt`.

- [ ] **Step 2: Add protocol helpers**

In `stm32_protocol.py`, add:

```python
def build_rpc_line(device: str, op: str, target_id: int = 0, **params) -> bytes:
    payload = {"cmd": "rpc", "device": device, "op": op}
    if target_id:
        payload["id"] = int(target_id)
    payload.update({k: v for k, v in params.items() if v is not None})
    return _json_line(payload)
```

Change `build_command_steps` so open/close/push/retract/reset emit `bay` or `system` RPC lines. Keep legacy low-level helpers for tests and diagnostics only.

- [ ] **Step 3: Add response queue in bridge node**

In `mcu_bridge_node.py`, add:

```python
self._line_buffer = bytearray()
self._rpc_condition = threading.Condition()
self._rpc_responses = []
```

In `_read_loop`, split text lines on `\n`. If a stripped line starts with `{`, decode JSON and append to `_rpc_responses`; otherwise keep existing status-frame parsing.

- [ ] **Step 4: Add `mcu_rpc` service**

Import `McuRpc` and create:

```python
self._srv_rpc = self.create_service(McuRpc, "mcu_rpc", self._on_mcu_rpc)
```

`_on_mcu_rpc` validates `request_json`, writes it as one or more lower-computer lines, waits up to 1 second for JSON response, and fills `success`, `response_json`, and `detail`.

- [ ] **Step 5: Support bundled UI save**

If the request JSON has `{"cmd":"ui_config","op":"save_hardware"}`, split it into:

1. `rpc/config/set_delay`
2. four `rpc/config/set_bay`
3. `rpc/config/save`

Fail fast if any step returns `ok=false`.

- [ ] **Step 6: Simplify YAML**

Remove `motor_*`, `servo_*`, and `bay_*` arrays from `src/agv_mcu_bridge/config/mcu_bridge.yaml`. Keep `port`, `fallback_ports`, `baudrate`, and `status_publish_rate_hz`.

---

### Task 3: Settings Page Hardware Editor

**Files:**
- Modify: `src/agv_ui/include/agv_ui/RosBridge.h`
- Modify: `src/agv_ui/src/RosBridge.cpp`
- Modify: `src/agv_ui/include/agv_ui/pages/SettingsPage.h`
- Modify: `src/agv_ui/src/pages/SettingsPage.cpp`

- [ ] **Step 1: Add RosBridge service client**

Include `agv_msgs/srv/mcu_rpc.hpp`.

Add slot and signal:

```cpp
void requestMcuRpc(const QString& request_json);
void mcuRpcResult(bool success, const QString& response_json, const QString& detail);
```

Create client:

```cpp
cli_mcu_rpc_ = node_->create_client<agv_msgs::srv::McuRpc>("mcu_rpc");
```

- [ ] **Step 2: Add settings form members**

In `SettingsPage.h`, add arrays for four bay rows:

```cpp
struct BayHardwareEditors {
    QSpinBox* motor_id;
    QComboBox* motor_dir;
    QSpinBox* motor_pulses;
    QSpinBox* motor_speed;
    QSpinBox* left_servo_id;
    QSpinBox* right_servo_id;
    QSpinBox* left_open_angle;
    QSpinBox* left_close_angle;
    QSpinBox* right_open_angle;
    QSpinBox* right_close_angle;
    QSpinBox* servo_speed;
};
QSpinBox* door_delay_ms_{nullptr};
std::array<BayHardwareEditors, 4> bay_editors_;
```

- [ ] **Step 3: Build hardware config card**

In `SettingsPage.cpp`, add a card titled `仓门/推杆硬件配置`. Use a compact grid with one row per bay and touch-sized read/save/default/reset buttons.

- [ ] **Step 4: Parse `cfg get` response**

On `mcuRpcResult`, if response contains `type=cfg`, parse `door_delay_ms` and `bays[]` with `QJsonDocument` and populate controls.

- [ ] **Step 5: Save bundle**

Build:

```json
{"cmd":"ui_config","op":"save_hardware","door_delay_ms":300,"bays":[...]}
```

Call `requestMcuRpc`. On success, show notification: `硬件配置已写入下位机 Flash，重启下位机后生效`.

---

### Task 4: Tests and Verification

**Files:**
- Modify/create tests in `src/agv_mcu_bridge/test`
- Modify `src/agv_ui/test/test_maps_workflow_source.py`
- Create lower source-contract test if practical under upper repo test folder

- [ ] **Step 1: Add protocol tests**

Extend `src/agv_mcu_bridge/test/test_amkn_json_protocol.py` to verify:

```python
assert build_rpc_line("bay", "open", 1) == b'{"cmd":"rpc","device":"bay","op":"open","id":1}\n'
```

Verify `build_command_steps(CMD_OPEN_DOOR, 1, config)` emits a `bay/open` RPC line.

- [ ] **Step 2: Add bridge source tests**

Extend `test_mcu_bridge_node_source.py` to assert:

- `create_service(McuRpc, "mcu_rpc"` exists.
- `_on_mcu_rpc` exists.
- normal commands use `build_command_steps`.
- there is no old upper-computer motor/servo YAML mapping dependency.

- [ ] **Step 3: Add UI source tests**

Extend `src/agv_ui/test/test_maps_workflow_source.py` or create `test_mcu_settings_source.py` to assert:

- `SettingsPage` includes `仓门/推杆硬件配置`.
- `requestMcuRpc` is used.
- JSON save bundle contains `save_hardware`.
- motor/servo angle/speed controls exist.

- [ ] **Step 4: Run available tests**

Run:

```powershell
$env:PYTHONPATH='E:\项目\地产机器人\上位机(第二版)\src\agv_mcu_bridge'; python -m pytest src/agv_mcu_bridge/test src/agv_ui/test src/agv_task/test -q
```

Expected: source and protocol tests pass.

If ROS 2 build tools are available, run:

```bash
colcon build --packages-select agv_msgs agv_mcu_bridge agv_ui
```

Expected: build succeeds.

---

## Self-Review Notes

- Flash ownership requirement is covered by Task 1.
- Extensible communication requirement is covered by the RPC envelope and `McuRpc` service.
- Settings-page motor/servo IDs, speed, and open/close angle fields are covered by Task 3.
- Restart-after-save behavior is covered by lower config loading at `Protocol_Init` and the UI success message.
- Future TOF/charging/light features can reuse `device` and `op` without adding new ROS services.
