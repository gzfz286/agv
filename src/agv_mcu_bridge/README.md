# agv_mcu_bridge

Real AMKN8638 lower-computer bridge.

The current AMKN8638 firmware receives newline-terminated JSON commands on
UART1 at 115200 baud. Normal operation uses an extensible RPC-style envelope:

```json
{"cmd":"rpc","device":"bay","id":1,"op":"open"}
{"cmd":"rpc","device":"config","op":"get"}
```

This node translates `agv_msgs/McuCommand` into the high-level bay protocol:

- `CMD_OPEN_DOOR`: `bay/open`
- `CMD_CLOSE_DOOR`: `bay/close`
- `CMD_PUSH`: `bay/push`
- `CMD_RETRACT`: `bay/retract`
- `CMD_RESET`: `bay/stop`

Hardware mapping and motion parameters live in AMKN8638 Flash. The Qt settings
page edits them through the `mcu_rpc` service and changes take effect after the
lower computer restarts. `config/mcu_bridge.yaml` only contains serial-port
settings.
Use `/dev/agv_mcu` via udev whenever possible; fallback ports deliberately avoid
known wheel, lidar, and IMU serial devices.

## TOFSense-M safety events

AMKN8638 CAN1 is used for four active-output TOFSense-M modules:

| ID | Mount |
|---|---|
| 1 | front-left |
| 2 | front-right |
| 3 | rear-left |
| 4 | rear-right |

The lower computer parses standard CAN frames `0x200 + id` at 1 Mbps and emits
asynchronous JSON events on UART1:

```json
{"type":"event","device":"tof","event":"safety","level":"stop","blocked":"front","front_min_mm":390,"rear_min_mm":870,"stale_mask":0}
```

`mcu_bridge_node` routes these events to `/tof_safety_state` and mirrors coarse
stop bits into `/safety_state` so the UI can show the existing "防撞触发" state.
RPC responses remain isolated from async events.
