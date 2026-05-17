# Denso AGV IO Allocation Design

## Goal

Define the first Denso AGV cabin IO allocation for the AMKN8638 industrial control board, covering XYZ/door RS485 drives, laser TOF distance sensing, XYZ origin switches, eight brushless roller motors, and reserved diagnostics.

This document is the wiring and firmware reference before lower-computer driver work, upper-computer settings UI, and navigation-point cabin actions are implemented.

## Source Material

- `E:\项目\电装项目\资料\AMKN8638-工控板电路原理图\AMKN8638-工控板电路原理图\V1.10\AMKN8638 V1.10.PDF`
- `E:\项目\电装项目\资料\MD-2865-使用说明书(1)(用在xyz轴).pdf`
- `E:\项目\电装项目\资料\md_2865-485通讯手册(用在xyz轴).pdf`
- `E:\项目\电装项目\资料\UML244R驱动器说明书V3.1版(用在上下仓门)\UML244R驱动器说明书V3.1版\UML244R说明书\UML244R驱动器说明书V3.0版.pdf`
- `E:\项目\电装项目\资料\无刷电机接线(用在7个仓和xyz托盘滚轮).png`
- `E:\项目\电装项目\资料\串口输出Modbus协议HL-LAS1-4M激光避障传感器说明书.pdf`

## Board Resource Summary

The AMKN8638 V1.10 schematic exposes these resources relevant to the cabin:

| Resource | Board terminal/net | Use in this project |
| --- | --- | --- |
| RS485_1 | `JP16` pin 1 `A1+`, pin 2 `B1-`; MCU nets `TXD2/RXD2/RS485-DIR2` | Door and XYZ stepper Modbus bus |
| RS485_2 | `JP16` pin 3 `A2+`, pin 4 `B2-`; MCU nets `TXD5/RXD5/RS485-DIR5` | HL-LAS1-4M laser TOF Modbus bus |
| Isolated DI | `DIN1-DIN24` | Origin switches, limits, optional roller FG diagnostics |
| Isolated DO | `DO1-DO16` | Brushless roller speed-enable gates and direction selection |
| Pulse outputs | `PUL/DIR/ENA` x 3 | Reserved; not used for first RS485 drive plan |
| Analog/PWM | `DAC1/DAC2`, `PWM1-PWM3` | `DAC1/AO1` provides one shared brushless speed reference; `AI/ADC` is optional monitor only |

The board labels above define the project naming. If the cabinet terminal silkscreen names differ, wiring should follow the `JP16` pin/net mapping.

## RS485 Bus Allocation

### RS485_1: Door and XYZ Stepper Drives

Use `RS485_1` for all closed-loop stepper drives:

| Address | Device | Driver | Notes |
| --- | --- | --- | --- |
| `1` | `xyz.x` | MD-2865 | XYZ X axis |
| `2` | `xyz.y` | MD-2865 | XYZ Y axis |
| `3` | `xyz.z1` | MD-2865 | Z left/primary motor |
| `4` | `xyz.z2` | MD-2865 | Z right/secondary motor |
| `11` | `door.upper` | UML244R | Upper cabin door |
| `12` | `door.lower` | UML244R | Lower cabin door |

Design rules:

- All devices on this bus must use the same serial framing and baud rate.
- Start with `9600 8N1` for bench bring-up because both door and XYZ traffic is low volume and this is the safest cross-device baseline.
- If bench testing confirms both MD-2865 and UML244R are stable at a higher rate, the bus can be changed through the settings page and saved in flash.
- Movement commands are sent sequentially over the bus. For XYZ synchronized moves, the lower computer should preload target parameters per axis and then issue start commands with minimal spacing, or use drive-supported internal mode where possible.
- Door and XYZ should not be treated as hard real-time synchronized devices on this shared bus. Their normal task flow is sequential, so bus sharing is acceptable.

This allocation is better than putting TOF on the same bus because distance polling should continue during roller movement without blocking or being blocked by drive traffic.

### RS485_2: HL-LAS1-4M Laser TOF Sensors

Use `RS485_2` for laser TOF modules that determine roller transfer state and fully seated state.

The HL-LAS1-4M manual confirms:

- Output interface: RS485.
- Protocol: Modbus RTU.
- Default serial format: `9600 8N1`.
- Supported function codes: `03` read holding register, `06` write single register.
- Address range: `1-254`, default `1`.
- Distance read: function `03`, start register `0x0000`, quantity `1`; returned distance unit is millimeters.
- Address register: `0x0001`; new address takes effect after power cycle.
- Baud register: `0x0002`; values include `0x0001=2400`, `0x0002=4800`, `0x0003=9600`, `0x0004=19200`, `0x0005=38400`, `0x0006=57600`, `0x0007=115200`; new baud takes effect after power cycle.

Recommended address plan:

| Address | Device name | Purpose |
| --- | --- | --- |
| `21` | `tof.cabin_end` | Primary roller/full-seated distance sensor |
| `22` | `tof.xyz_tray` | Optional XYZ tray presence sensor |
| `23-28` | Reserved | Additional station or per-side TOF modules |

Firmware interpretation:

- Poll active TOF sensors while roller motion is enabled.
- Convert the distance register directly to millimeters.
- Use configurable thresholds saved in W25Q flash:
  - `present_mm`: workpiece has entered the detectable transfer area.
  - `full_mm`: workpiece has reached the final seated position.
  - `clear_mm`: workpiece has left the sensor area.
  - `stable_samples`: consecutive samples required before accepting a state.
  - `motion_timeout_ms`: maximum roller run time before fault.
- Treat communication loss, CRC error bursts, or out-of-range values during active transfer as a motion fault and stop roller speed-enable outputs.

## XYZ Origin and Limit Inputs

Use AMKN8638 isolated inputs for lower-computer-visible origin state:

| DI | Signal | Function |
| --- | --- | --- |
| `DIN1` | `X_HOME` | X axis origin switch |
| `DIN2` | `Y_HOME` | Y axis origin switch |
| `DIN3` | `Z1_HOME` | Z primary motor origin switch |
| `DIN4` | `Z2_HOME` | Z secondary motor origin switch |

Recommendations:

- Prefer normally-closed wiring for origin/limit safety if the selected sensor supports it.
- Record polarity per input in flash so the same firmware can support NPN/PNP or NO/NC field wiring.
- Debounce origin inputs in firmware before state publication.
- If MD-2865 homing mode requires the origin signal to enter the drive directly, use a sensor with dual outputs or an isolation splitter so the drive and AMKN8638 both receive the state. Do not hard-parallel incompatible drive and controller inputs.

Reserved limit inputs:

| DI | Signal | Function |
| --- | --- | --- |
| `DIN5` | `X_LIMIT_POS` | Optional X positive travel limit |
| `DIN6` | `Y_LIMIT_POS` | Optional Y positive travel limit |
| `DIN7` | `Z_LIMIT_TOP` | Optional Z top travel limit |
| `DIN8` | `Z_LIMIT_BOTTOM` | Optional Z bottom travel limit |

If mechanical design only installs origin switches in the first build, `DIN5-DIN8` remain reserved and disabled in configuration.

## Door and Workpiece Inputs

Use these inputs when physical sensors are installed:

| DI | Signal | Function |
| --- | --- | --- |
| `DIN9` | `UPPER_DOOR_OPEN` | Upper door open limit |
| `DIN10` | `UPPER_DOOR_CLOSED` | Upper door closed limit |
| `DIN11` | `LOWER_DOOR_OPEN` | Lower door open limit |
| `DIN12` | `LOWER_DOOR_CLOSED` | Lower door closed limit |
| `DIN13` | `SLOT1_PRESENT` | Optional local slot presence switch |
| `DIN14` | `SLOT2_PRESENT` | Optional local slot presence switch |
| `DIN15` | `SLOT3_PRESENT` | Optional local slot presence switch |
| `DIN16` | `SLOT4_PRESENT` | Optional local slot presence switch |

`DIN13-DIN16` are optional because the primary roller arrival/full-seated decision is now assigned to the RS485 TOF module. If more discrete slot switches are required, use `DIN17-DIN24` before adding an external IO module.

## Brushless Roller Motor Signals

There are eight brushless roller motors:

- `slot1.roller` through `slot7.roller`.
- `xyz.roller`.

The brushless wiring image defines:

| Motor wire | Meaning | Project handling |
| --- | --- | --- |
| Red | `VCC`, `+24V` power positive | Directly wired to fused 24V motor power |
| Black | `GND`, power negative | Directly wired to motor 0V |
| White | `F/R`; floating is CCW, connected to GND is CW | Per-motor direction DO |
| Yellow | `FG`; Hall pulse output, 6 pulses/rev | Optional diagnostic input |
| Blue | PWM analog speed input, `0-5V` | Shared controller speed reference, individually gated per motor |

Important control rule:

All motors share one speed value, but their blue speed wires must not be permanently tied directly to the common speed reference. If they are hard tied, every roller will run whenever the common speed is above zero. Because these motors do not expose a separate enable wire, the blue speed line is the run-enable point for each roller.

Use one controller-generated `BLDC_SPEED_REF` and eight independent speed-line gates:

- Common speed source: `DAC1/AO1` outputs the configured `0-5V` speed voltage. If the AMKN8638 analog output is not directly `0-5V`, add a simple scaling/buffer module between `DAC1/AO1` and the gate common input.
- ADC/AI note: `ADC/AI` can only read analog voltage. It can be wired back to monitor `BLDC_SPEED_REF`, but it cannot generate motor speed voltage.
- Per-motor run-enable: each motor blue wire is connected to `BLDC_SPEED_REF` only when its speed-line gate is active.
- Off state: each motor blue wire is pulled to `0V` so the motor cannot run on a floating input.
- Direction: each motor white wire is independently switched to motor `GND` or left floating.

DO allocation:

| DO | Signal | Function |
| --- | --- | --- |
| `DO1` | `SLOT1_BLUE_EN` | Gate slot 1 blue speed wire |
| `DO2` | `SLOT2_BLUE_EN` | Gate slot 2 blue speed wire |
| `DO3` | `SLOT3_BLUE_EN` | Gate slot 3 blue speed wire |
| `DO4` | `SLOT4_BLUE_EN` | Gate slot 4 blue speed wire |
| `DO5` | `SLOT5_BLUE_EN` | Gate slot 5 blue speed wire |
| `DO6` | `SLOT6_BLUE_EN` | Gate slot 6 blue speed wire |
| `DO7` | `SLOT7_BLUE_EN` | Gate slot 7 blue speed wire |
| `DO8` | `XYZ_ROLLER_BLUE_EN` | Gate XYZ roller blue speed wire |
| `DO9` | `SLOT1_DIR_CW` | Pull slot 1 white wire to GND for CW |
| `DO10` | `SLOT2_DIR_CW` | Pull slot 2 white wire to GND for CW |
| `DO11` | `SLOT3_DIR_CW` | Pull slot 3 white wire to GND for CW |
| `DO12` | `SLOT4_DIR_CW` | Pull slot 4 white wire to GND for CW |
| `DO13` | `SLOT5_DIR_CW` | Pull slot 5 white wire to GND for CW |
| `DO14` | `SLOT6_DIR_CW` | Pull slot 6 white wire to GND for CW |
| `DO15` | `SLOT7_DIR_CW` | Pull slot 7 white wire to GND for CW |
| `DO16` | `XYZ_ROLLER_DIR_CW` | Pull XYZ roller white wire to GND for CW |

The DO channels should drive interface circuitry suitable for the motor signal inputs. Do not assume an isolated DO can be wired directly to the blue analog speed wire. Use a small relay, PhotoMOS, analog switch, or verified MOS signal switch so the controller output only commands the gate and does not distort the `0-5V` speed reference.

FG handling:

- First build: route yellow `FG` wires to a terminal strip and leave firmware dependency disabled.
- Diagnostic build: connect selected FG lines to suitable high-speed or conditioned inputs and report pulse rate for maintenance.
- Do not use FG as the primary full-seated detection; RS485 TOF is the primary source for that state.

## Transfer State Logic

Pickup into cabin:

1. Open the required door.
2. Move XYZ to the selected slot.
3. Set the common `BLDC_SPEED_REF` through `DAC1/AO1`.
4. Set selected slot roller direction and XYZ roller direction for inbound transfer.
5. Enable only the selected slot roller and XYZ roller blue-line gates.
6. Poll `tof.cabin_end` on `RS485_2`.
7. When `full_mm` is reached for `stable_samples`, disable both roller blue-line gates.
8. Close the door after all moving parts are stopped.

Unload from cabin:

1. Open the required door.
2. Move XYZ to the selected slot.
3. Set the common `BLDC_SPEED_REF` through `DAC1/AO1`.
4. Set selected slot roller direction and XYZ roller direction for outbound transfer.
5. Enable only the selected slot roller and XYZ roller blue-line gates.
6. Use TOF distance and timeout to confirm the workpiece leaves the seated area and reaches the transfer state.
7. Disable roller blue-line gates before moving XYZ toward the conveyor.
8. Close the door after transfer is complete.

Fault behavior:

- Any active roller command must stop all roller blue-line gates on TOF communication loss, TOF invalid value, motion timeout, drive fault, estop, or safety stop.
- Direction outputs should be set before speed gates turn on and must not change while a roller is enabled.
- For the first implementation, set `BLDC_SPEED_REF` before enabling roller gates and hold it constant during the motion.

## Settings and Configuration

The settings UI and flash config should expose:

- `RS485_1` serial parameters and per-drive addresses for X, Y, Z1, Z2, upper door, lower door.
- `RS485_2` serial parameters and TOF addresses.
- Origin input polarity and debounce time.
- Door limit input polarity and debounce time.
- Brushless direction polarity per roller.
- Common brushless speed value output through `DAC1/AO1`.
- Optional ADC/AI monitor calibration for reading back `BLDC_SPEED_REF`.
- TOF thresholds: `present_mm`, `full_mm`, `clear_mm`, `stable_samples`, `motion_timeout_ms`.

The manual test UI should expose:

- Read all DI states.
- Read TOF distance from each configured sensor.
- Jog or command each RS485 stepper device.
- Set common brushless speed and optionally show ADC/AI readback if the monitor input is wired.
- Run selected slot roller and XYZ roller together in pickup/unload direction.
- Run each roller alone for maintenance, with a short default timeout.

## Open Verification Items

These items must be checked during cabinet wiring and bench bring-up:

1. Confirm the AMKN8638 terminal silkscreen for `RS485_1` and `RS485_2` matches `JP16` pin/net mapping.
2. Confirm `DAC1/AO1` output range and wiring: `0-5V`, common reference with motor signal ground, and stable at the configured speed.
3. Confirm the interface circuit for each motor blue-line gate pulls the motor input to `0V` when disabled.
4. Confirm the white `F/R` direction input accepts open/floating and GND switching through the selected DO interface.
5. Confirm all MD-2865 and UML244R drives can share the selected `RS485_1` serial framing.
6. Confirm HL-LAS1-4M address changes and baud changes require power cycling, then label each sensor with its final address.
