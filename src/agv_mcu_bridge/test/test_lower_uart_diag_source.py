from pathlib import Path


LOWER = Path(r"E:\项目\电装项目\下位机")


def read(path: str) -> str:
    return (LOWER / path).read_text(encoding="gb18030", errors="ignore")


def test_lower_protocol_exposes_uart_rs485_diagnostic_rpc():
    text = read("source/protocol.c")

    assert "Protocol_HandleDiagRpc" in text
    assert 'strcmp(cmd->device, "diag")' in text
    assert 'strcmp(cmd->op, "uart2_tx")' in text
    assert 'strcmp(cmd->op, "uart5_tx")' in text
    assert "Uart_Write(UART2_ID" in text
    assert "Uart_Write(UART5_ID" in text
    assert '"uart tx"' in text
    assert '"uart tx failed"' in text


def test_lower_diag_reports_denso_home_input_bits_for_field_debugging():
    text = read("source/protocol.c")

    for token in [
        '#include "io_app.h"',
        'strcmp(cmd->op, "home_inputs")',
        "DensoCabin_ReadHomeInputs();",
        "DI_Read(DI1_ID)",
        "DI_Read(DI2_ID)",
        "DI_Read(DI3_ID)",
        "DI_Read(DI4_ID)",
        '"di=%u%u%u%u home=%u%u%u%u m=%u f=%u hp=%lu ht=%02X hd=%02X hs=%02X hf=%02X"',
        "DensoCabin_HomePollCount()",
        "DensoCabin_HomeTargetMask()",
        "DensoCabin_HomeDoneMask()",
        "DensoCabin_HomeStopMask()",
        "DensoCabin_HomeStopFailMask()",
        'Protocol_SendAck(1, "diag", "home_inputs", detail);',
    ]:
        assert token in text


def test_lower_protocol_exposes_single_md2865_jog_diagnostic_rpc():
    text = read("source/protocol.c")

    assert 'strcmp(cmd->op, "md2865_forward")' in text
    assert 'strcmp(cmd->op, "md2865_reverse")' in text
    assert 'strcmp(cmd->op, "md2865_stop")' in text
    assert "PROTOCOL_MD2865_DEFAULT_SPEED_RAW" in text
    assert "PROTOCOL_MD2865_REG_TARGET_SPEED" in text
    assert "PROTOCOL_MD2865_REG_RUN_CMD" in text
    assert "PROTOCOL_MD2865_RUN_FORWARD" in text
    assert "PROTOCOL_MD2865_RUN_REVERSE" in text
    assert "Protocol_Md2865WriteSpeed(UART2_ID" in text
    assert "Modbus_WriteSingleHoldReg(UART2_ID" in text


def test_lower_protocol_accepts_bulk_denso_target_position_config():
    header = read("source/protocol.h")
    text = read("source/protocol.c")

    for token in [
        "upper_door_position",
        "upper_door_position_valid",
        "lower_door_position",
        "lower_door_position_valid",
        "slot_positions",
        "slot_position_valid",
        "y_mid_position",
        "y_plus_position",
        "y_minus_position",
        "Json_GetIntMatrixDefault",
        "DENSO_POS_UPPER_DOOR",
        "DENSO_POS_LOWER_DOOR",
        "DENSO_POS_SLOT1 + i",
    ]:
        assert token in header or token in text


def test_lower_protocol_exposes_configured_xyz_axis_jog_rpc():
    text = read("source/protocol.c")

    for token in [
        'strcmp(cmd->op, "jog_forward")',
        'strcmp(cmd->op, "jog_reverse")',
        'strcmp(cmd->op, "jog_stop")',
        'strcmp(cmd->op, "home_axis")',
        'strcmp(cmd->op, "set_zero")',
        "Protocol_DensoXyzJog",
        "Protocol_DensoSetMd2865Zero",
        "denso_cabin_cfg.xyz_addr[axis]",
        "PROTOCOL_MD2865_REG_TARGET_SPEED",
        "PROTOCOL_MD2865_REG_RUN_CMD",
        "PROTOCOL_MD2865_REG_SET_ABS_POS",
        "PROTOCOL_MD2865_RUN_FORWARD",
        "PROTOCOL_MD2865_RUN_REVERSE",
        "PROTOCOL_MD2865_RUN_STOP",
    ]:
        assert token in text


def test_lower_xyz_home_auto_enables_denso_runtime_hardware_gate():
    text = read("source/protocol.c")

    assert 'Protocol_SendAck(1, "xyz", "home", "hardware disabled");' not in text
    assert 'Protocol_SendAck(1, "xyz", "home_axis", "hardware disabled");' not in text
    assert "Protocol_EnableDensoHardwareRuntime" in text
    assert "protocol_denso_hardware_enabled = 1U" in text
    assert "DensoCabin_SetHardwareEnabled(1U)" in text
    home_body = text.split('if (strcmp(cmd->op, "home") == 0)', 1)[1].split(
        'else if (strcmp(cmd->op, "home_axis") == 0)', 1)[0]
    axis_body = text.split('else if (strcmp(cmd->op, "home_axis") == 0)', 1)[1].split(
        'else if (strcmp(cmd->op, "move_position") == 0)', 1)[0]
    assert "Protocol_EnableDensoHardwareRuntime();" in home_body
    assert "Protocol_EnableDensoHardwareRuntime();" in axis_body
    assert '"hardware disabled"' not in home_body
    assert '"hardware disabled"' not in axis_body


def test_lower_xyz_home_ack_reports_home_bits_mode_and_fault_for_field_debug():
    text = read("source/protocol.c")

    for token in [
        "Protocol_SendXyzHomeAck",
        '"%s h=%u%u%u%u m=%u f=%u"',
        "denso_cabin_state.home[DENSO_AXIS_X]",
        "denso_cabin_state.home[DENSO_AXIS_Y]",
        "denso_cabin_state.home[DENSO_AXIS_Z1]",
        "denso_cabin_state.home[DENSO_AXIS_Z2]",
        "denso_cabin_state.mode",
        "denso_cabin_state.fault_code",
        'Protocol_SendXyzHomeAck(ok, "home");',
        'Protocol_SendXyzHomeAck(ok, "home_axis");',
    ]:
        assert token in text

    assert 'Protocol_SendAck(ok, "xyz", "home", ok ? "queued" : "failed");' not in text
    assert 'Protocol_SendAck(ok, "xyz", "home_axis", ok ? "queued" : "failed");' not in text


def test_lower_protocol_treats_z1_z2_as_synchronized_zz_pair_for_manual_ops():
    protocol = read("source/protocol.c")
    denso_h = read("source/denso_cabin.h")
    denso_c = read("source/denso_cabin.c")

    for token in [
        "Protocol_DensoXyzJogZPair",
        "Protocol_DensoXyzSetZeroZPair",
        "DensoCabin_RequestHomeZPair",
        "DENSO_AXIS_Z1",
        "DENSO_AXIS_Z2",
        "axis == DENSO_AXIS_Z1",
        "axis == DENSO_AXIS_Z2",
    ]:
        assert token in protocol or token in denso_h or token in denso_c

    assert "DensoCabin_RequestHomeZPair()" in protocol
    assert "denso_home_target_mask = DENSO_Z_PAIR_MASK" in denso_c


def test_lower_denso_home_inputs_are_di1_to_di4_di_read_active_negative_homing_by_default():
    denso = read("source/denso_cabin.c")

    for token in [
        "DIN1 DI1_ID",
        "DIN2 DI2_ID",
        "DIN3 DI3_ID",
        "DIN4 DI4_ID",
        "DensoHomeDin[DENSO_XYZ_AXIS_COUNT]",
        "DI_Read() returns LibAppDI.Msg.nval",
        "denso_cabin_cfg.home_polarity_mask = 0U",
        "denso_cabin_cfg.home_dir_mask = 0U",
        "forward = ((denso_cabin_cfg.home_dir_mask & (1U << i)) != 0U) ? 1U : 0U",
        "DensoCabin_Md2865RunContinuous(i, forward)",
    ]:
        assert token in denso


def test_lower_denso_keeps_di_read_home_inputs_non_inverted_after_saved_config():
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "#define DENSO_HOME_POLARITY_MASK 0x00U",
        "DensoCabin_NormalizeRuntimeConfig",
        "denso_cabin_cfg.home_polarity_mask = DENSO_HOME_POLARITY_MASK",
        "denso_cabin_cfg.home_dir_mask = (INT8U)(denso_cabin_cfg.home_dir_mask & DENSO_ALL_AXIS_MASK)",
    ]:
        assert token in denso

    load_body = denso.split("void DensoCabin_LoadConfig", 1)[1].split(
        "void DensoCabin_SaveConfig", 1)[0]
    assert "DensoCabin_NormalizeRuntimeConfig();" in load_body

    config_set_body = protocol.split("static void Protocol_HandleConfigSet", 1)[1].split(
        "static void Protocol_HandleConfigRpc", 1)[0]
    assert "denso_cabin_cfg.home_polarity_mask = AgvCfg_ClampU8" in config_set_body
    assert "denso_cabin_cfg.home_polarity_mask = 0U;" in config_set_body


def test_lower_denso_homing_reports_axis_trigger_and_hard_stops_on_timeout():
    denso = read("source/denso_cabin.c")

    homing_body = denso.rsplit("static void DensoCabin_ProcessHoming", 1)[1].split(
        "void DensoCabin_StopAllRollers", 1)[0]
    assert "DensoCabin_Md2865Stop(i)" in homing_body
    z_pair_stop = "DensoCabin_StopHomeZPairIfTriggered(i, done_mask)"
    zero = "DensoCabin_Md2865SetCurrentPosition(i, 0L)"
    assert z_pair_stop in homing_body
    assert homing_body.index(z_pair_stop) < homing_body.index(zero)
    assert "denso_home_done_mask = (INT8U)(denso_home_done_mask | (1U << i));" in homing_body
    assert "DensoCabin_SendStatusEvent();" in homing_body

    timeout_body = denso.split("&& (denso_step_timeout_ticks == 0UL))", 1)[1].split(
        "if (denso_cabin_state.mode == DENSO_MODE_FAULT)", 1)[0]
    assert "DensoCabin_StopAllAxes();" in timeout_body
    assert "DensoCabin_StopAllDoors();" in timeout_body
    assert "DensoCabin_StopAllRollers();" in timeout_body


def test_lower_denso_homing_is_processed_before_async_status_reports():
    denso = read("source/denso_cabin.c")

    poll_body = denso.split("void DensoCabin_Poll10ms(void)", 1)[1].split(
        "void DensoCabin_StopAllRollers", 1)[0]
    assert "DensoCabin_ProcessHoming();" in poll_body
    assert "DensoCabin_MaybeSendStatusEvent();" in poll_body
    assert poll_body.index("DensoCabin_ProcessHoming();") < poll_body.index(
        "DensoCabin_MaybeSendStatusEvent();")


def test_lower_field_firmware_enables_denso_10ms_polling():
    config = read("source/user_config.h")
    user_app = read("source/user_app.c")

    assert "#define AGV_COMM_DEBUG_ONLY 0" in config
    guard_body = user_app.split("#if (AGV_COMM_DEBUG_ONLY == 0)", 1)[1].split("#endif", 1)[0]
    assert "DensoCabin_Poll10ms();" in guard_body


def test_lower_protocol_exposes_door_zero_rpc_for_md2865_doors():
    text = read("source/protocol.c")

    for token in [
        'strcmp(cmd->op, "set_zero")',
        "Protocol_DensoSetMd2865Zero",
        "denso_cabin_cfg.rs485_door_uart",
        "denso_cabin_cfg.door_addr[door]",
        "PROTOCOL_MD2865_REG_SET_ABS_POS",
    ]:
        assert token in text


def test_lower_protocol_calibrates_slot_from_current_xyzz_position():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "DENSO_CONFIG_VERSION 3U",
        "DensoCabin_CalibrateSlotPosition",
        "DensoCabin_Md2865ReadActual(DENSO_AXIS_X",
        "DensoCabin_Md2865ReadActual(DENSO_AXIS_Y",
        "DensoCabin_Md2865ReadActual(DENSO_AXIS_Z1",
        "DensoCabin_Md2865ReadActual(DENSO_AXIS_Z2",
        "DENSO_POS_SLOT1 + slot_index",
        'strcmp(cmd->op, "calibrate_slot")',
        "LibApp_ParaSave()",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_protocol_exposes_door_and_y_mid_calibration_rpcs():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "DensoCabin_CalibrateYMidPosition",
        "DensoCabin_CalibrateDoorPosition",
        'strcmp(cmd->op, "calibrate_y_mid")',
        'strcmp(cmd->op, "calibrate_door")',
        "Protocol_DensoDoorExplicit",
        "DENSO_POS_UPPER_DOOR",
        "DENSO_POS_LOWER_DOOR",
        "DensoCabin_Md2865ReadActual(DENSO_AXIS_Y",
        "denso_cabin_cfg.y_mid_position = actual",
        "LibApp_ParaSave()",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_sequence_uses_staged_xyz_moves_and_z_latch_lift_for_cabin_targets():
    denso = read("source/denso_cabin.c")

    for token in [
        "DENSO_CABIN_Z_LIFT_PULSES",
        "DensoCabin_TaskMovePositionStaged",
        "DENSO_STEP_MOVE_Y_MID",
        "DENSO_STEP_MOVE_XZ_LIFT",
        "DENSO_STEP_MOVE_Y_TARGET",
        "DENSO_STEP_MOVE_Z_DOWN",
        "DENSO_STEP_MOVE_Z_UP",
        "DensoCabin_TaskMoveCabinLatchDown",
        "DensoCabin_TaskMoveCabinLatchLift",
        "target.axis[DENSO_AXIS_Y] = denso_cabin_cfg.y_mid_position",
        "axis[DENSO_AXIS_Z1] + DENSO_CABIN_Z_LIFT_PULSES",
        "axis[DENSO_AXIS_Z2] + DENSO_CABIN_Z_LIFT_PULSES",
    ]:
        assert token in denso


def test_lower_sequence_exposes_debug_pickup_unload_delay_and_estop():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "DENSO_TASK_DEBUG_PICKUP",
        "DENSO_TASK_DEBUG_UNLOAD",
        "debug_delay_ticks",
        'strcmp(cmd->op, "debug_pickup")',
        'strcmp(cmd->op, "debug_unload")',
        "cmd->delay_ms",
        "DENSO_STEP_DEBUG_PICKUP_DOOR_ROLL",
        "DENSO_STEP_DEBUG_PICKUP_SLOT_ROLL",
        "DENSO_STEP_DEBUG_UNLOAD_SLOT_ROLL",
        "DENSO_STEP_DEBUG_UNLOAD_DOOR_ROLL",
        "DensoCabin_TaskRequestHome",
        "Protocol_EStopAll()",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_modbus_master_is_enabled_for_denso_rs485_ports():
    text = read("config/modbus_config.h")

    assert "#define MODBUS_EN           1" in text
    assert "#define MODBUS_CH1                      UART2_ID" in text
    assert "#define MODBUS_CH2                      UART5_ID" in text


def test_lower_uart2_baud_matches_md2865_factory_default():
    text = read("config/AMKN8638_Config.h")

    assert "#define UART2_BAUD        115200" in text
