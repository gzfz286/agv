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
    assert "DensoCabin_LaserPresentMinMm(laser_index)" in read_laser
    assert "DensoCabin_LaserPresentMaxMm(laser_index)" in read_laser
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
        "INT16U laser_present_left_tol_mm[DENSO_LASER_COUNT]",
        "INT16U laser_present_right_tol_mm[DENSO_LASER_COUNT]",
        "INT16U laser_clear_mm[DENSO_LASER_COUNT]",
        "INT16U slot_to_platform_present_mm[DENSO_SLOT_COUNT]",
        "INT16U slot_to_platform_present_left_tol_mm[DENSO_SLOT_COUNT]",
        "INT16U slot_to_platform_present_right_tol_mm[DENSO_SLOT_COUNT]",
    ]:
        assert token in header
    for token in [
        "denso_cabin_cfg.rs485_laser_uart = 5U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_PLATFORM] = 7U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 0U] = 1U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 1U] = 2U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 2U] = 3U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 3U] = 4U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 4U] = 5U",
        "denso_cabin_cfg.laser_addr[DENSO_LASER_SLOT1 + 5U] = 6U",
        "laser < DENSO_LASER_COUNT",
        "denso_cabin_cfg.laser_present_mm[laser] = 350U",
        "denso_cabin_cfg.laser_present_left_tol_mm[laser] = 5U",
        "denso_cabin_cfg.laser_present_right_tol_mm[laser] = 5U",
        "denso_cabin_cfg.laser_clear_mm[laser] = 600U",
        "slot < DENSO_SLOT_COUNT",
        "denso_cabin_cfg.slot_to_platform_present_mm[slot] = 350U",
        "denso_cabin_cfg.slot_to_platform_present_left_tol_mm[slot] = 5U",
        "denso_cabin_cfg.slot_to_platform_present_right_tol_mm[slot] = 5U",
    ]:
        assert token in source


def test_laser_present_uses_target_window_with_left_and_right_tolerance():
    text = read("source/denso_cabin.c")
    read_laser = named_block(text, "DensoCabin_ReadLaserMm")

    for token in [
        "DensoCabin_LaserPresentMinMm(laser_index)",
        "DensoCabin_LaserPresentMaxMm(laser_index)",
        "mm >= present_min",
        "mm <= present_max",
        "denso_cabin_cfg.laser_present_left_tol_mm[laser_index]",
        "denso_cabin_cfg.laser_present_right_tol_mm[laser_index]",
    ]:
        assert token in read_laser or token in text


def test_laser_tolerance_config_is_parsed_reported_and_saved():
    header = read("source/protocol.h")
    protocol = read("source/protocol.c")

    for token in [
        "INT32S laser_present_left_tol_mm[DENSO_LASER_COUNT]",
        "INT32S laser_present_right_tol_mm[DENSO_LASER_COUNT]",
        "INT32S slot_to_platform_present_mm[DENSO_SLOT_COUNT]",
        "INT32S slot_to_platform_present_left_tol_mm[DENSO_SLOT_COUNT]",
        "INT32S slot_to_platform_present_right_tol_mm[DENSO_SLOT_COUNT]",
    ]:
        assert token in header
    for token in [
        "cmd->laser_present_left_tol_mm[i] = -1",
        "cmd->laser_present_right_tol_mm[i] = -1",
        "cmd->slot_to_platform_present_mm[i] = -1",
        "cmd->slot_to_platform_present_left_tol_mm[i] = -1",
        "cmd->slot_to_platform_present_right_tol_mm[i] = -1",
        'Json_GetIntArrayDefault(json, "laser_present_left_tol_mm"',
        'Json_GetIntArrayDefault(json, "laser_present_right_tol_mm"',
        'Json_GetIntArrayDefault(json, "slot_to_platform_present_mm"',
        'Json_GetIntArrayDefault(json, "slot_to_platform_present_left_tol_mm"',
        'Json_GetIntArrayDefault(json, "slot_to_platform_present_right_tol_mm"',
        'Protocol_SendU16Array(",\\"laser_present_left_tol_mm\\":["',
        'Protocol_SendU16Array(",\\"laser_present_right_tol_mm\\":["',
        'Protocol_SendU16Array(",\\"slot_to_platform_present_mm\\":["',
        'Protocol_SendU16Array(",\\"slot_to_platform_present_left_tol_mm\\":["',
        'Protocol_SendU16Array(",\\"slot_to_platform_present_right_tol_mm\\":["',
        "denso_cabin_cfg.laser_present_left_tol_mm[i]",
        "denso_cabin_cfg.laser_present_right_tol_mm[i]",
        "denso_cabin_cfg.slot_to_platform_present_mm[i]",
        "denso_cabin_cfg.slot_to_platform_present_left_tol_mm[i]",
        "denso_cabin_cfg.slot_to_platform_present_right_tol_mm[i]",
    ]:
        assert token in protocol


def test_retrieve_transfer_stops_immediately_on_slot_laser_platform_arrival():
    text = read("source/denso_cabin.c")
    header = read("source/denso_cabin.h")
    retrieve = text.rsplit("static void DensoCabin_ProcessRetrieveTask", 1)[1].split(
        "static void DensoCabin_ProcessDebugPickupTask", 1)[0]

    for token in [
        "DensoCabin_SlotToPlatformPresentNow",
        "DensoCabin_SlotToPlatformPresentMinMm",
        "DensoCabin_SlotToPlatformPresentMaxMm",
        "denso_cabin_cfg.slot_to_platform_present_mm[slot_index]",
        "denso_cabin_cfg.slot_to_platform_present_left_tol_mm[slot_index]",
        "denso_cabin_cfg.slot_to_platform_present_right_tol_mm[slot_index]",
    ]:
        assert token in text or token in header
    wait_body = retrieve.split("case DENSO_STEP_RETRIEVE_WAIT_PLATFORM_PRESENT:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP:", 1)[0]
    sensor_check = wait_body.index("DensoCabin_SlotToPlatformPresentNow(denso_active_task.slot)")
    stop_index = wait_body.index("DensoCabin_StopAllRollers();")
    next_index = wait_body.index("DensoCabin_SetTaskStep(DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP);")
    timeout_index = wait_body.index("DensoCabin_TaskRollerActionElapsed()")
    assert sensor_check < stop_index < next_index < timeout_index
    assert "DensoCabin_FailLaserNotArrived();" in wait_body
    assert "DensoCabin_LaserPresentNow(DENSO_LASER_PLATFORM)" not in wait_body


def test_debug_unload_transfer_stops_immediately_on_slot_laser_platform_arrival():
    text = read("source/denso_cabin.c")
    debug_unload = text.rsplit("static void DensoCabin_ProcessDebugUnloadTask", 1)[1].split(
        "static void DensoCabin_ProcessTaskMode", 1)[0]

    wait_body = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_SLOT_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_ELECTRIC_LATCH_UP:", 1)[0]
    sensor_check = wait_body.index("DensoCabin_SlotToPlatformPresentNow(denso_active_task.slot)")
    stop_index = wait_body.index("DensoCabin_StopAllRollers();")
    next_index = wait_body.index("DensoCabin_SetTaskStep(DENSO_STEP_DEBUG_UNLOAD_ELECTRIC_LATCH_UP);")
    timeout_index = wait_body.index("denso_step_timeout_ticks == 0UL")
    assert sensor_check < stop_index < next_index < timeout_index
    assert "DensoCabin_StopAllRollers();" in wait_body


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
    text = read("source/protocol.c")
    sensor = named_block(text, "Protocol_HandleSensorRpc")

    for token in [
        'strcmp(cmd->op, "read_all")',
        'strcmp(cmd->op, "laser_read_all")',
        "DENSO_LASER_COUNT",
        "DensoCabin_ReadLaserMm(i, &mm)",
        "Protocol_SendSensorLaserAllAck",
        "Protocol_EnableDensoHardwareRuntime();",
        'event\\":\\"laser_all',
        'ok ? "laser read" : "failed"',
    ]:
        assert token in sensor
    for token in [
        "static void Protocol_SendSensorLaserAllAck",
        '\\"laser_mm\\":[',
        'ok ? "laser read all" : "failed"',
    ]:
        assert token in text

    read_all_body = sensor.split('strcmp(cmd->op, "read_all")', 1)[1].split(
        'else if (strcmp(cmd->op, "tof_read")', 1)[0]
    assert '"hardware disabled"' not in read_all_body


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
