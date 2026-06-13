from pathlib import Path
import re


LOWER = Path(__file__).resolve().parents[4] / "下位机"


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def named_block(text: str, name: str) -> str:
    name_pos = text.index(name)
    start = text.rfind("\n", 0, name_pos) + 1
    brace = text.index("{", name_pos)
    depth = 0
    for pos in range(brace, len(text)):
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
            if depth == 0:
                return text[start:pos + 1]
    return text[start:]


def test_laser_reads_hl_las1_register_zero_on_uart5():
    text = read("source/denso_cabin.c")
    read_laser = named_block(text, "DensoCabin_ReadLaserMm")

    assert "#define DENSO_LASER_DISTANCE_REG 0x0000U" in text
    assert "denso_cabin_cfg.rs485_laser_uart" in read_laser
    assert "denso_cabin_cfg.laser_addr[laser_index]" in read_laser
    assert "DENSO_LASER_DISTANCE_REG" in read_laser
    assert "denso_cabin_cfg.laser_present_mm[laser_index]" in read_laser
    assert "denso_cabin_cfg.laser_clear_mm[laser_index]" in read_laser


def test_amkn8638_uart5_is_9600_8n1_for_hl_las1_bus():
    text = read("targets/AMKN8638/config/AMKN8638_Config.h")

    assert re.search(r"#define\s+UART5_BAUD\s+9600\b", text)
    assert re.search(r"#define\s+UART5_WORD_LENGTH\s+0\b", text)
    assert re.search(r"#define\s+UART5_STOP_BITS\s+0\b", text)
    assert re.search(r"#define\s+UART5_PARITY\s+0\b", text)


def test_denso_defaults_define_platform_and_six_slot_laser_addresses():
    header = read("source/denso_cabin.h")
    source = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_LASER_COUNT 7",
        "DENSO_LASER_PLATFORM = 0",
        "DENSO_LASER_SLOT6 = 6",
        "INT8U laser_addr[DENSO_LASER_COUNT]",
        "INT16U laser_present_mm[DENSO_LASER_COUNT]",
        "INT16U laser_clear_mm[DENSO_LASER_COUNT]",
    ]:
        assert token in header
    for token in [
        "denso_cabin_cfg.rs485_laser_uart = 5U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_PLATFORM] = 1U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 0U] = 2U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 1U] = 3U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 2U] = 4U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 3U] = 5U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 4U] = 6U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 5U] = 7U",
        "laser < DENSO_LASER_COUNT",
        "denso_cabin_cfg.laser_present_mm[laser] = 350U",
        "denso_cabin_cfg.laser_clear_mm[laser] = 600U",
    ]:
        assert token in source


def test_drive_bus_uses_configured_uart_and_addresses():
    text = read("source/denso_cabin.c")

    for token in [
        "DensoCabin_DoorCommand",
        "DensoCabin_XyzMovePosition",
        "denso_cabin_cfg.rs485_drive_uart",
        "denso_cabin_cfg.rs485_door_uart",
        "denso_cabin_cfg.door_addr[door]",
        "denso_cabin_cfg.xyz_addr[axis]",
    ]:
        assert token in text


def test_denso_modbus_wrappers_use_short_timeout_and_reject_bad_uart():
    text = read("source/denso_cabin.c")
    read_wrapper = named_block(text, "DensoCabin_ModbusReadHoldingRegister")
    write_wrapper = named_block(text, "DensoCabin_ModbusWriteHoldingRegister")

    assert "DENSO_MODBUS_TIMEOUT_MS" in text
    assert "DENSO_INVALID_UART_ID" in text
    assert "cfg_uart > 5U" in text or "cfg_uart <= 5U" in text or "uart_cfg > 5U" in text
    assert "rs485_drive_uart > 5U" in text
    assert "rs485_laser_uart > 5U" in text
    assert "DENSO_MODBUS_TIMEOUT_MS" in read_wrapper
    assert "DENSO_MODBUS_TIMEOUT_MS" in write_wrapper
    assert ", MODBUS_TIMEOUT)" not in read_wrapper
    assert ", MODBUS_TIMEOUT)" not in write_wrapper


def test_drive_register_constants_are_named_for_md2865():
    text = read("source/denso_cabin.c")

    for token in [
        "MD2865_REG_ACTUAL_POS",
        "MD2865_REG_ACTUAL_SPEED",
        "MD2865_REG_TARGET_SPEED",
        "MD2865_REG_SET_ABS_POS",
        "MD2865_REG_RUN_ABS_POS_NOW",
        "MD2865_REG_RUN_CMD",
    ]:
        assert token in text


def test_production_transfer_steps_stop_on_platform_and_slot_lasers():
    text = read("source/denso_cabin.c")

    for token in [
        "DENSO_STEP_STORE_WAIT_PLATFORM_PRESENT",
        "DensoCabin_LaserStablePresent(DENSO_LASER_PLATFORM)",
        "DENSO_STEP_STORE_WAIT_SLOT_PRESENT",
        "DensoCabin_LaserStablePresent(DENSO_SLOT_TO_LASER(denso_active_task.slot))",
        "DensoCabin_LaserStableEmpty(DENSO_LASER_PLATFORM)",
        "DENSO_STEP_RETRIEVE_WAIT_PLATFORM_PRESENT",
        "DensoCabin_LaserStableEmpty(DENSO_SLOT_TO_LASER(denso_active_task.slot))",
        "DENSO_STEP_RETRIEVE_WAIT_PLATFORM_EMPTY",
        "DensoCabin_StopAllRollers()",
    ]:
        assert token in text


def test_protocol_denso_rpc_uses_real_basic_functions():
    text = read("source/protocol.c")

    door = named_block(text, "Protocol_HandleDoorRpc")
    assert "DensoCabin_DoorCommand" in door
    assert '"not implemented"' not in door

    xyz = named_block(text, "Protocol_HandleXyzRpc")
    assert "DensoCabin_XyzMovePosition" in xyz
    assert '"not implemented"' not in xyz

    sensor = named_block(text, "Protocol_HandleSensorRpc")
    assert "DensoCabin_ReadLaserMm" in sensor
    assert '"not implemented"' not in sensor


def test_sensor_rpc_reads_all_seven_lasers_and_reports_failures():
    sensor = named_block(read("source/protocol.c"), "Protocol_HandleSensorRpc")

    for token in [
        'strcmp(cmd->op, "read_all")',
        'strcmp(cmd->op, "laser_read_all")',
        "DENSO_LASER_COUNT",
        "DensoCabin_ReadLaserMm(i, &mm)",
        'event\\":\\"laser_all',
        'ok ? "laser read all" : "failed"',
        'ok ? "laser read" : "failed"',
    ]:
        assert token in sensor


def test_denso_rpc_reports_failed_detail_on_command_failure():
    text = read("source/protocol.c")

    door = named_block(text, "Protocol_HandleDoorRpc")
    assert "INT8U ok" in door
    assert 'ok ? "queued" : "failed"' in door

    xyz = named_block(text, "Protocol_HandleXyzRpc")
    assert "INT8U ok" in xyz
    assert 'ok ? "queued" : "failed"' in xyz

    sensor = named_block(text, "Protocol_HandleSensorRpc")
    assert "INT8U ok" in sensor
    assert 'ok ? "laser read" : "failed"' in sensor
