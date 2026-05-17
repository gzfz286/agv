from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def function_body(text: str, name: str) -> str:
    start = text.index(f"static void {name}")
    next_func = text.find("\nstatic ", start + 1)
    if next_func == -1:
        next_func = text.find("\nvoid ", start + 1)
    if next_func == -1:
        next_func = len(text)
    return text[start:next_func]


def named_block(text: str, name: str) -> str:
    start = text.index(name)
    brace = text.index("{", start)
    next_func = text.find("\nstatic ", brace)
    if next_func == -1:
        next_func = text.find("\nvoid ", brace)
    if next_func == -1:
        next_func = text.find("\nINT8U ", brace)
    if next_func == -1:
        next_func = len(text)
    return text[start:next_func]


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


def test_denso_modbus_wrappers_map_config_uart_to_uart_ids():
    text = read("source/denso_cabin.c")
    assert "DensoCabin_ModbusReadHoldingRegister" in text
    assert "Modbus_ReadHoldReg" in text
    assert "DensoCabin_UartIdFromConfig" in text


def test_denso_modbus_wrappers_use_short_timeout_and_reject_bad_uart():
    text = read("source/denso_cabin.c")
    assert "DENSO_MODBUS_TIMEOUT_MS" in text
    assert "DENSO_INVALID_UART_ID" in text
    assert "cfg_uart > 5U" in text or "cfg_uart <= 5U" in text or "uart_cfg > 5U" in text
    assert "rs485_drive_uart > 5U" in text
    assert "rs485_tof_uart > 5U" in text

    read_wrapper = named_block(text, "DensoCabin_ModbusReadHoldingRegister")
    write_wrapper = named_block(text, "DensoCabin_ModbusWriteHoldingRegister")
    assert "DENSO_MODBUS_TIMEOUT_MS" in read_wrapper
    assert "DENSO_MODBUS_TIMEOUT_MS" in write_wrapper
    assert ", MODBUS_TIMEOUT)" not in read_wrapper
    assert ", MODBUS_TIMEOUT)" not in write_wrapper


def test_drive_register_constants_are_named():
    text = read("source/denso_cabin.c")
    for token in [
        "MD2865_REG_TARGET_POS_LOW",
        "MD2865_REG_START_MOVE",
        "UML244R_REG_PA50_CTRL",
        "UML244R_REG_PA51_POS_TURNS",
        "UML244R_REG_PA52_POS_PULSES",
    ]:
        assert token in text


def test_protocol_denso_rpc_uses_real_basic_functions():
    text = read("source/protocol.c")

    door = function_body(text, "Protocol_HandleDoorRpc")
    assert "DensoCabin_DoorCommand" in door
    assert '"not implemented"' not in door.split('strcmp(cmd->op, "stop") == 0', 1)[0]

    xyz = function_body(text, "Protocol_HandleXyzRpc")
    assert "DensoCabin_XyzMoveSlot" in xyz
    assert '"not implemented"' not in xyz.split('strcmp(cmd->op, "home") == 0', 1)[0]

    sensor = function_body(text, "Protocol_HandleSensorRpc")
    assert "DensoCabin_ReadTofMm" in sensor
    read_branch = sensor.split('else if (strcmp(cmd->op, "status") == 0)', 1)[0]
    assert '"not implemented"' not in read_branch


def test_protocol_door_rpc_reports_failed_detail_on_command_failure():
    door = function_body(read("source/protocol.c"), "Protocol_HandleDoorRpc")
    assert "INT8U ok" in door
    assert 'ok ? "queued" : "failed"' in door
    assert 'DensoCabin_DoorCommand(upper, 1U), "door", "open", "queued"' not in door
    assert 'DensoCabin_DoorCommand(upper, 0U), "door", "close", "queued"' not in door


def test_tof_poll_is_rate_limited_to_protect_10ms_loop():
    poll = named_block(read("source/denso_cabin.c"), "DensoCabin_Poll10ms")
    assert "DENSO_TOF_POLL_INTERVAL_TICKS" in poll
    assert "denso_tof_poll_ticks" in poll
    gate = poll.split("DensoCabin_ReadTofMm", 1)[0]
    assert "return;" in gate
    assert "denso_tof_poll_ticks" in gate


def test_xyz_and_sensor_rpc_report_failed_detail_on_command_failure():
    text = read("source/protocol.c")

    xyz = function_body(text, "Protocol_HandleXyzRpc")
    assert "INT8U ok" in xyz
    assert 'ok ? "queued" : "failed"' in xyz
    assert 'DensoCabin_XyzMoveSlot((INT8U)slot), "xyz", "move_slot", "queued"' not in xyz

    sensor = function_body(text, "Protocol_HandleSensorRpc")
    assert "INT8U ok" in sensor
    assert 'ok ? "tof read" : "failed"' in sensor
    assert 'DensoCabin_ReadTofMm(sensor, &mm), "sensor", cmd->op, "tof read"' not in sensor
