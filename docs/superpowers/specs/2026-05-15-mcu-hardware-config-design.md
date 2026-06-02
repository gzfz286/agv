# MCU Hardware Configuration Design

Date: 2026-05-15

## Goal

Add a settings-page workflow for configuring bay pusher motors and door servos, with the authoritative configuration stored in the AMKN8638 lower-computer Flash. The upper computer provides the operator UI and transport bridge only. Changes are saved to the lower computer and take effect after the lower computer restarts.

The communication layer must stay easy to extend for later lower-computer features such as TOF anti-collision, charging relay control, and lighting control.

## Current Context

- The AMKN8638 lower computer receives newline-terminated JSON on UART1 at 115200.
- Existing low-level commands are `motor` and `servo`.
- Pusher motors are controlled through IRS42/RS485 on UART2.
- Door servos are controlled through STS-style serial packets on UART4.
- The upper computer currently publishes `agv_msgs/msg/McuCommand`, and `agv_mcu_bridge` writes serial commands.
- The new upper-computer settings page is Qt Widgets based.

## Protocol Shape

Keep legacy low-level JSON for bring-up and diagnostics:

```json
{"cmd":"motor","id":1,"action":"forward","value1":10000,"value2":1200}
{"cmd":"servo","id":2,"action":"forward","value1":300,"value2":800}
```

Add an extensible RPC-style JSON envelope for normal upper/lower communication:

```json
{"cmd":"rpc","device":"bay","id":1,"op":"open"}
{"cmd":"rpc","device":"bay","id":1,"op":"close"}
{"cmd":"rpc","device":"bay","id":1,"op":"push"}
{"cmd":"rpc","device":"bay","id":1,"op":"retract"}
{"cmd":"rpc","device":"config","op":"get"}
{"cmd":"rpc","device":"config","op":"set_bay","id":1,...}
{"cmd":"rpc","device":"config","op":"save"}
{"cmd":"rpc","device":"config","op":"defaults"}
{"cmd":"rpc","device":"system","op":"reset"}
```

Future features use the same envelope:

```json
{"cmd":"rpc","device":"tof","id":1,"op":"status"}
{"cmd":"rpc","device":"charge","id":1,"op":"relay","value":1}
{"cmd":"rpc","device":"light","id":1,"op":"set","mode":2,"brightness":80}
```

Lower-computer responses are also JSON lines. `mcu_bridge` ignores debug text and only treats JSON lines as RPC responses.

## Lower-Computer Flash Configuration

Use the existing W25QXX SPI Flash custom parameter area. Store one compact binary config block with:

- magic
- version
- struct size
- checksum
- door sequence delay
- four bay records

Each bay record contains:

- bay id
- pusher motor address/id
- push direction
- motor travel pulses
- motor speed
- left servo id
- right servo id
- left open angle
- left close angle
- right open angle
- right close angle
- servo speed

At boot:

1. `Protocol_Init()` loads the config block.
2. If magic/version/size/checksum fails, defaults are loaded.
3. Runtime bay commands use the loaded config.

When the settings page saves:

1. The upper computer sends `set_bay` RPC commands.
2. The upper computer sends `save`.
3. AMKN8638 writes the block to Flash.
4. The operator is told the new config takes effect after lower-computer restart.

## Upper-Computer Bridge

Add `agv_msgs/srv/McuRpc.srv`:

```text
string request_json
---
bool success
string response_json
string detail
```

`agv_mcu_bridge` exposes `mcu_rpc`:

- For normal pass-through RPC requests, write the JSON line to UART and wait briefly for a JSON response.
- For settings-page bundled saves, split the UI bundle into safe single-line lower-computer `set_bay` commands followed by `save`.
- Existing `McuCommand` open/close/push/retract commands become high-level bay RPC commands instead of upper-computer-expanded motor/servo commands.
- YAML keeps serial-port settings only. Motor/servo mapping no longer lives in upper-computer YAML.

## Settings Page

Add a hardware configuration card to `SettingsPage`:

- Read lower-computer config
- Save to lower-computer Flash
- Restore defaults
- Restart lower computer

Use one row per bay:

- bay number
- motor ID/address
- motor push direction
- motor speed
- motor travel pulses
- left servo ID
- right servo ID
- left open/close angle
- right open/close angle
- servo speed

The page validates ranges before save:

- motor address: 1..247
- pulses: 1..1000000
- motor speed: 1..60000
- servo id: 1..253
- servo angle: 0..360
- servo speed: 1..32767
- delay: 0..5000 ms

## Error Handling

- If lower computer is offline, the settings page shows a warning and keeps the form editable.
- If `cfg get` fails, defaults remain visible.
- If any `set_bay` command fails, the save stops and reports which bay failed.
- If Flash save fails, the operator sees `save failed`.
- A successful save reports that restart is required.

## Testing

Upper computer:

- Python protocol tests for high-level bay RPC command generation.
- Source-contract tests for `mcu_bridge` exposing `mcu_rpc` and not expanding bay actions into upper-computer motor/servo config.
- Source-contract tests for `SettingsPage` exposing motor/servo configuration controls and using `requestMcuRpc`.

Lower computer:

- Source-contract tests verifying Flash config load/save functions exist.
- Source-contract tests verifying RPC parser supports `device`, `op`, `set_bay`, `save`, `defaults`, and high-level bay commands.

Manual verification:

- Save config from settings page.
- Restart lower computer.
- Open/close door and push/retract bay 1 using configured IDs and speeds.
- Restore defaults and verify commands still execute.
