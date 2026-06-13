# Denso Seven Laser And RFID Design

**Goal:** Replace roller timer-based arrival detection with seven RS485 HL-LAS1 laser sensors: one platform sensor plus one sensor in each of the six cabins. Keep RFID work separate and route it through an upper-computer USB-RS485 adapter in a later phase.

**Scope:** Phase 1 implements the seven laser sensors and roller stop behavior. Phase 2 adds the RFID reader on the upper computer, not on the lower-computer RS485 buses.

## Existing Context

- AMKN8638 exposes two isolated RS485 ports on JP16.
- UART2/A1-B1 is currently used for XYZ and door driver Modbus traffic.
- UART5/A2-B2 is currently assigned to `rs485_laser_uart`.
- `DENSO_LASER_COUNT` is already `7`, with `DENSO_LASER_PLATFORM = 0` and `DENSO_LASER_SLOT1..6 = 1..6`.
- The lower-computer protocol already supports `laser_addr`, `laser_present_mm`, `laser_clear_mm`, and `stable_samples`.
- The upper-computer ROS message already has `laser_mm[7]` and `laser_present[7]`.

## Hardware Assignment

| Device | Bus | Config Field | Serial Settings | Default Addressing |
| --- | --- | --- | --- | --- |
| Platform HL-LAS1 laser | UART5 / JP16 A2-B2 | `rs485_laser_uart = 5` | `9600, 8N1` | `laser_addr[0] = 1` |
| Cabin 1-6 HL-LAS1 lasers | UART5 / JP16 A2-B2 | `rs485_laser_uart = 5` | `9600, 8N1` | `laser_addr[1..6] = 2..7` |
| XYZ drivers | UART2 / JP16 A1-B1 | `rs485_drive_uart = 2` | existing driver settings | existing `xyz_addr[0..3]` |
| Door drivers | UART2 / JP16 A1-B1 | `rs485_door_uart = 2` | existing driver settings | existing `door_addr[0..1]` |
| RFID reader | Upper-computer USB-RS485 | Phase 2 upper-computer config | reader default is `19200, 8E1` | assigned during Phase 2 hardware setup |

UART5 must be changed from `115200` to `9600` for the HL-LAS1 bus. The HL-LAS1 manual says the default format is 8 data bits, 1 stop bit, no parity, default 9600 baud. The existing laser read register `0x0000` matches the manual's Modbus RTU distance read example.

## Phase 1 Behavior

The production store/retrieve sequence should use the seven laser sensors as the stop condition for roller transfer steps:

- Conveyor to platform: start the platform roller, wait until the platform laser is stably present, stop the roller, then continue.
- Platform to slot: start the platform and target slot rollers, wait until the target slot laser is stably present. If source-empty checking is enabled, also wait until the platform laser is stably empty. Stop all rollers immediately after the condition is met.
- Slot to platform: start the platform and source slot rollers, wait until the platform laser is stably present. If source-empty checking is enabled, also wait until the source slot laser is stably empty. Stop all rollers immediately after the condition is met.
- Platform to conveyor: start the platform roller, wait until the platform laser is stably empty, stop the roller, then continue.

Timeouts remain as protection. If a laser does not reach the required stable state before the existing transfer timeout expires, the sequence enters `DENSO_FAULT_ROLLER_TIMEOUT`.

Manual/debug roller commands should remain manually controlled. Debug pickup/unload sequences may continue to use their explicit debug delay so the operator keeps a simple timing-based test path during commissioning.

## Configuration Model

Keep the existing config surface and avoid adding a new TOF-specific structure:

- `rs485_laser_uart`: remains the laser bus selector, default `5`.
- `laser_addr[7]`: platform plus six cabin sensor slave addresses, default `[1,2,3,4,5,6,7]`.
- `laser_present_mm[7]`: per-sensor "workpiece present" threshold.
- `laser_clear_mm[7]`: per-sensor "workpiece clear" threshold.
- `stable_samples`: consecutive successful samples required before treating a sensor as stable.

The upper-computer hardware configuration page should expose all seven addresses and thresholds. It may keep legacy `tof_*` fields for backward compatibility, but new saves should send the full `laser_addr`, `laser_present_mm`, and `laser_clear_mm` arrays.

## RFID Phase 2 Direction

RFID is not part of Phase 1 lower-computer firmware. The high-frequency industrial reader manual uses Modbus RTU with default `19200, 8E1` and UID reads from register `0x2000`. Because that differs from both the HL-LAS1 laser bus and the driver bus, the RFID reader should be connected through an upper-computer USB-RS485 adapter.

Phase 2 should add an upper-computer RFID service that:

- Opens a configured USB serial port.
- Uses the reader's Modbus RTU settings, initially `19200, 8E1`.
- Reads UID from register `0x2000`.
- Publishes or stores the scanned workpiece identity after the XYZ platform is stopped and rollers are stopped.
- Binds the scanned UID or decoded workpiece name to the cabin/task state.

## Implementation Touch Points

Lower computer:

- `E:\项目\电装项目\下位机\targets\AMKN8638\config\AMKN8638_Config.h`: change `UART5_BAUD` to `9600`.
- `E:\项目\电装项目\下位机\source\denso_cabin.c`: verify each production transfer wait step uses the proper platform/slot laser stable-present or stable-empty condition before stopping rollers.
- `E:\项目\电装项目\下位机\source\denso_cabin.h`: keep `DENSO_LASER_COUNT = 7`.
- `E:\项目\电装项目\下位机\source\protocol.c`: continue accepting legacy `tof_*` fields, but prefer full laser arrays for new configuration.

Upper computer:

- `E:\项目\电装项目\上位机(第二版)\src\agv_ui\src\pages\HardwareConfigPage.cpp`: add seven-sensor address/threshold controls and read-all display.
- `E:\项目\电装项目\上位机(第二版)\src\agv_mcu_bridge\agv_mcu_bridge\denso_cabin_protocol.py`: keep parsing `laser_mm[7]` and `laser_present[7]`; add helpers only if the UI or tests need cleaner seven-sensor RPC builders.
- `E:\项目\电装项目\上位机(第二版)\src\agv_msgs\msg\DensoCabinState.msg`: no Phase 1 change expected because seven-sensor arrays already exist.

## Verification

- Static source tests should assert UART5 is configured to `9600`.
- Lower-computer source tests should assert `DENSO_LASER_COUNT` remains `7`, laser addresses default to `1..7`, and production transfer wait steps use platform/slot laser conditions instead of pure delay completion.
- Protocol tests should verify full `laser_addr`, `laser_present_mm`, and `laser_clear_mm` arrays round trip through config set/status.
- UI source tests should verify seven sensor controls are present and save full arrays.
- Bench test with actual hardware should read all seven lasers, then trigger each sensor and verify `laser_present[index]` changes and the relevant roller sequence stops before timeout.

## Open Checks Before Phase 1 Coding

- Confirm every HL-LAS1 sensor has been set or left at address `1..7` with no duplicates.
- Confirm all HL-LAS1 sensors are at `9600, 8N1` before flashing lower-computer firmware with UART5 changed to 9600.
- Confirm whether `require_source_empty` should be enabled during normal production once the platform and slot sensors are installed.
