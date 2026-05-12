# agv_mcu_bridge (P3 placeholder)

Will replace `stub_drivers/stub_mcu`. Tasks for P3:
- Open `/dev/ttyUSB2` at the right baudrate
- Implement the AMKN8638 frame protocol (header / payload / CRC)
- Subscribe `/mcu_command`, publish `/mcu_response`, `/battery_state`, `/safety_state`
- Periodically poll battery if not pushed by MCU

Required (BLOCKING):
- Old project's serial protocol source (Protocol.cpp/.h or the firmware spec)
- Frame format, baudrate, CRC algo, command codes
