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


def test_lower_xyz_absolute_moves_use_configured_manual_jog_speed():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "void DensoCabin_SetXyzMoveSpeeds(const INT32U speeds[DENSO_XYZ_AXIS_COUNT]);",
        "static INT32U denso_xyz_move_speed[DENSO_XYZ_AXIS_COUNT]",
        "DensoCabin_XyzMoveSpeed(axis)",
        "#define DENSO_XYZ_MOVE_SPEED_DEFAULT 240000UL",
        "#define DENSO_XYZ_MOVE_SPEED_MAX 240000UL",
        "#define PROTOCOL_MD2865_MAX_SPEED_RAW 240000UL",
        "MD2865_REG_TARGET_SPEED",
        "DensoCabin_SetXyzMoveSpeeds(agv_hw_cfg.xyz_jog_speed);",
    ]:
        assert token in header or token in denso or token in protocol

    run_abs = denso.split("static INT8U DensoCabin_Md2865RunAbsNow", 1)[1].split(
        "static INT8U DensoCabin_Md2865SetCurrentPosition", 1)[0]
    assert "MD2865_REG_TARGET_SPEED" in run_abs
    assert "MD2865_REG_RUN_ABS_POS_NOW" in run_abs
    assert run_abs.index("MD2865_REG_TARGET_SPEED") < run_abs.index("MD2865_REG_RUN_ABS_POS_NOW")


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


def test_lower_denso_roller_outputs_fit_amkn8638_do1_to_do16():
    denso = read("source/denso_cabin.c")

    start_do = denso.split("static const INT8U DensoRollerStartDo", 1)[1].split("};", 1)[0]
    dir_do = denso.split("static const INT8U DensoRollerDirDo", 1)[1].split("};", 1)[0]

    assert "DO1_ID, DO2_ID, DO3_ID, DO4_ID, DO5_ID, DO6_ID, DO7_ID" in start_do
    assert "DO17_ID" not in start_do
    assert "DO18_ID" not in start_do
    assert "DO19_ID" not in start_do
    assert "DO20_ID" not in start_do
    assert "DO21_ID" not in start_do
    assert "DO22_ID" not in start_do
    assert "DO23_ID" not in start_do
    assert "DO9_ID, DO10_ID, DO11_ID, DO12_ID, DO13_ID, DO14_ID, DO15_ID" in dir_do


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
        "#define DENSO_HOME_DIR_MASK ((INT8U)(DENSO_Y_AXIS_MASK | DENSO_Z_PAIR_MASK))",
        "denso_cabin_cfg.home_dir_mask = DENSO_HOME_DIR_MASK",
        "forward = ((denso_cabin_cfg.home_dir_mask & (1U << i)) != 0U) ? 1U : 0U",
        "DensoCabin_Md2865RunContinuous(i, forward)",
    ]:
        assert token in denso


def test_lower_denso_z_home_switches_are_crossed_to_match_motor_axis_order():
    denso = read("source/denso_cabin.c")
    home_din = denso.split("static const INT8U DensoHomeDin", 1)[1].split("};", 1)[0]

    assert "DIN1, DIN2, DIN4, DIN3" in home_din


def test_lower_denso_keeps_di_read_home_inputs_non_inverted_after_saved_config():
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "#define DENSO_HOME_POLARITY_MASK 0x00U",
        "#define DENSO_HOME_DIR_MASK ((INT8U)(DENSO_Y_AXIS_MASK | DENSO_Z_PAIR_MASK))",
        "DensoCabin_NormalizeRuntimeConfig",
        "denso_cabin_cfg.home_polarity_mask = DENSO_HOME_POLARITY_MASK",
        "denso_cabin_cfg.home_dir_mask = (INT8U)(denso_cabin_cfg.home_dir_mask & DENSO_ALL_AXIS_MASK)",
        "denso_cabin_cfg.home_dir_mask = (INT8U)(denso_cabin_cfg.home_dir_mask | DENSO_HOME_DIR_MASK)",
    ]:
        assert token in denso

    load_body = denso.split("void DensoCabin_LoadConfig", 1)[1].split(
        "void DensoCabin_SaveConfig", 1)[0]
    assert "DensoCabin_NormalizeRuntimeConfig();" in load_body

    config_set_body = protocol.split("static void Protocol_HandleConfigSet", 1)[1].split(
        "static void Protocol_HandleConfigRpc", 1)[0]
    assert "#define DENSO_HOME_DIR_MASK ((INT8U)((1U << DENSO_AXIS_Y) | (1U << DENSO_AXIS_Z1) | (1U << DENSO_AXIS_Z2)))" in protocol
    assert "denso_cabin_cfg.home_polarity_mask = AgvCfg_ClampU8" in config_set_body
    assert "denso_cabin_cfg.home_polarity_mask = 0U;" in config_set_body
    assert "denso_cabin_cfg.home_dir_mask = (INT8U)(denso_cabin_cfg.home_dir_mask | DENSO_HOME_DIR_MASK);" in config_set_body


def test_lower_denso_homing_reports_axis_trigger_and_hard_stops_on_timeout():
    denso = read("source/denso_cabin.c")

    homing_body = denso.rsplit("static void DensoCabin_ProcessHoming", 1)[1].split(
        "void DensoCabin_StopAllRollers", 1)[0]
    assert "DensoCabin_Md2865Stop(i)" in homing_body
    stop = "DensoCabin_Md2865Stop(i)"
    zero = "DensoCabin_Md2865SetCurrentPosition(i, 0L)"
    assert homing_body.index(stop) < homing_body.index(zero)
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


def test_lower_denso_full_home_runs_zz_then_x_then_y():
    denso = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_HOME_STAGE_ZZ_MASK DENSO_Z_PAIR_MASK",
        "#define DENSO_HOME_STAGE_X_MASK ((INT8U)(1U << DENSO_AXIS_X))",
        "#define DENSO_HOME_STAGE_Y_MASK DENSO_Y_AXIS_MASK",
        "static INT8U DensoCabin_StartHomeAxes(INT8U axis_mask)",
        "static INT8U DensoCabin_StartNextHomeStage(void)",
    ]:
        assert token in denso

    request_body = denso.split("INT8U DensoCabin_RequestHome(void)", 1)[1].split(
        "INT8U DensoCabin_RequestHomeAxis", 1)[0]
    assert "denso_home_target_mask = DENSO_ALL_AXIS_MASK;" in request_body
    assert "DensoCabin_StartHomeAxes(DENSO_HOME_STAGE_ZZ_MASK)" in request_body
    assert "DensoCabin_Md2865RunContinuous(i, forward)" not in request_body

    task_request_body = denso.rsplit("static INT8U DensoCabin_TaskRequestHome(void)", 1)[1].split(
        "static void DensoCabin_ProcessTaskMode", 1)[0]
    assert "denso_home_target_mask = DENSO_ALL_AXIS_MASK;" in task_request_body
    assert "DensoCabin_StartHomeAxes(DENSO_HOME_STAGE_ZZ_MASK)" in task_request_body
    assert "DensoCabin_Md2865RunContinuous(i, forward)" not in task_request_body

    next_stage_body = denso.split("static INT8U DensoCabin_StartNextHomeStage(void)", 1)[1].split(
        "INT8U DensoCabin_RequestHome(void)", 1)[0]
    assert "DensoCabin_StartHomeAxes(DENSO_HOME_STAGE_X_MASK)" in next_stage_body
    assert "DensoCabin_StartHomeAxes(DENSO_HOME_STAGE_Y_MASK)" in next_stage_body

    homing_body = denso.rsplit("static void DensoCabin_ProcessHoming", 1)[1].split(
        "void DensoCabin_StopAllRollers", 1)[0]
    assert "current_mask = (denso_motion_axis_mask == 0U) ? done_mask : denso_motion_axis_mask" in homing_body
    assert "DensoCabin_StartNextHomeStage() != 0U" in homing_body
    assert "denso_cabin_state.homed = (done_mask == all_mask) ? 1U : 0U;" in homing_body


def test_lower_denso_z_pair_homing_keeps_untriggered_z_axis_running_until_both_home():
    denso = read("source/denso_cabin.c")

    homing_body = denso.rsplit("static void DensoCabin_ProcessHoming", 1)[1].split(
        "void DensoCabin_StopAllRollers", 1)[0]
    task_home_body = denso.rsplit("static INT8U DensoCabin_TaskHomeDone(void)", 1)[1].split(
        "static void DensoCabin_StartTask", 1)[0]

    assert "DensoCabin_StopHomeZPairIfTriggered" not in homing_body
    assert "DensoCabin_StopHomeZPairIfTriggered" not in task_home_body
    assert "DensoCabin_Md2865Stop(i)" in homing_body
    assert "DensoCabin_Md2865Stop(i)" in task_home_body
    assert "if ((denso_home_done_mask & current_mask) == current_mask)" in homing_body
    assert "if ((denso_home_done_mask & current_mask) == current_mask)" in task_home_body


def test_lower_field_firmware_enables_denso_10ms_polling():
    config = read("source/user_config.h")
    user_app = read("source/user_app.c")

    assert "#define AGV_COMM_DEBUG_ONLY 0" in config
    guard_body = user_app.split("#if (AGV_COMM_DEBUG_ONLY == 0)", 1)[1].split("#endif", 1)[0]
    assert "DensoCabin_Poll10ms();" in guard_body


def test_lower_denso_clear_fault_does_not_depend_on_door_bus():
    denso = read("source/denso_cabin.c")

    clear_body = denso.split("INT8U DensoCabin_ClearFault(void)", 1)[1].split(
        "static INT8U DensoCabin_ManualAllowed", 1)[0]
    assert "DensoCabin_StopAllRollers();" in clear_body
    assert "DensoCabin_StopAllAxes();" in clear_body
    assert "DensoCabin_StopAllDoors();" not in clear_body
    assert "doors_ok" not in clear_body
    assert "DENSO_FAULT_DOOR_COMM" not in clear_body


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
        "DENSO_CONFIG_VERSION 4U",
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


def test_lower_door_calibration_maps_upper_lower_to_independent_positions():
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    explicit_body = protocol.split("static INT8U Protocol_DensoDoorExplicit", 1)[1].split(
        "static INT8U Protocol_DensoTaskType", 1)[0]
    assert 'strcmp(cmd->door, "lower")' in explicit_body
    assert "*door = DENSO_DOOR_LOWER;" in explicit_body
    assert 'strcmp(cmd->door, "upper")' in explicit_body
    assert "*door = DENSO_DOOR_UPPER;" in explicit_body

    calibrate_body = denso.split("INT8U DensoCabin_CalibrateDoorPosition", 1)[1].split(
        "void DensoCabin_StopSequence", 1)[0]
    assert "position_id = (door == DENSO_DOOR_LOWER) ? DENSO_POS_LOWER_DOOR : DENSO_POS_UPPER_DOOR;" in calibrate_body
    assert "denso_cabin_cfg.xyz_position[position_id].axis[axis] = actual;" in calibrate_body


def test_lower_denso_calibration_persists_internal_flash_for_power_cycle():
    protocol = read("source/protocol.c")

    assert "static INT8U Protocol_SaveDensoRuntimeConfig(void)" in protocol
    save_body = protocol.split("static INT8U Protocol_SaveDensoRuntimeConfig(void)", 1)[1].split(
        "static AgvBayConfig_t *AgvCfg_FindBay", 1)[0]
    assert "AgvCfg_Save();" in save_body
    assert "LibApp_ParaSave();" in save_body

    slot_body = protocol.split('strcmp(cmd->op, "calibrate_slot")', 1)[1].split(
        'else if (strcmp(cmd->op, "calibrate_y_mid")', 1)[0]
    y_mid_body = protocol.split('strcmp(cmd->op, "calibrate_y_mid")', 1)[1].split(
        'else if (strcmp(cmd->op, "calibrate_door")', 1)[0]
    door_body = protocol.split('strcmp(cmd->op, "calibrate_door")', 1)[1].split(
        'else if (strcmp(cmd->op, "set_delay")', 1)[0]

    for body in [slot_body, y_mid_body, door_body]:
        assert "Protocol_SaveDensoRuntimeConfig()" in body


def test_lower_sequence_uses_staged_xyz_moves_and_z_latch_lift_for_cabin_targets():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "DENSO_CABIN_DEFAULT_Z_LIFT_PULSES 180000L",
        "INT32S z_lift_pulses;",
        "denso_cabin_cfg.z_lift_pulses",
        '\\"z_lift_pulses\\":%ld',
        'Json_GetIntDefault(json, "z_lift_pulses", -1)',
        "denso_staged_latch_down",
        "DensoCabin_TaskMovePositionStaged",
        "DENSO_STEP_MOVE_Y_MID",
        "DENSO_STEP_MOVE_Z_LIFT",
        "DENSO_STEP_MOVE_X_TARGET",
        "DENSO_STEP_MOVE_Y_TARGET",
        "DENSO_STEP_MOVE_Z_DOWN",
        "DENSO_STEP_MOVE_Z_UP",
        "DensoCabin_TaskMoveZLift",
        "DensoCabin_TaskMoveXTarget",
        "DensoCabin_TaskMoveCabinLatchDown",
        "DensoCabin_TaskMoveCabinLatchLift",
        "target.axis[DENSO_AXIS_Y] = denso_cabin_cfg.y_mid_position",
        "axis[DENSO_AXIS_Z1] - denso_cabin_cfg.z_lift_pulses",
        "axis[DENSO_AXIS_Z2] - denso_cabin_cfg.z_lift_pulses",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_denso_z_lift_config_migrates_v5_without_losing_calibration():
    protocol = read("source/protocol.c")

    for token in [
        "#define AGV_HW_CFG_VERSION 6",
        "DensoCabinConfigV3_t",
        "AgvHardwareConfigV5_t",
        "AgvCfg_IsValidV5",
        "AgvCfg_MigrateDensoV3",
        "AgvCfg_MigrateV5",
        "agv_hw_cfg.denso_cabin.z_lift_pulses = DENSO_CABIN_DEFAULT_Z_LIFT_PULSES;",
        "AgvCfg_MigrateV5((const AgvHardwareConfigV5_t *)cfg)",
    ]:
        assert token in protocol


def test_lower_staged_cabin_move_orders_y_mid_z_lift_x_y_then_latch_down():
    denso = read("source/denso_cabin.c")
    process = denso.rsplit("static INT8U DensoCabin_ProcessStagedMove(void)", 1)[1].split(
        "static INT8U DensoCabin_TaskRunPlatformRoller", 1)[0]

    for token in [
        "case DENSO_STEP_MOVE_Y_MID:",
        "case DENSO_STEP_MOVE_Z_LIFT:",
        "case DENSO_STEP_MOVE_X_TARGET:",
        "case DENSO_STEP_MOVE_Y_TARGET:",
        "case DENSO_STEP_MOVE_Z_DOWN:",
    ]:
        assert token in process

    assert process.index("case DENSO_STEP_MOVE_Y_MID:") < process.index("case DENSO_STEP_MOVE_Z_LIFT:")
    assert process.index("case DENSO_STEP_MOVE_Z_LIFT:") < process.index("case DENSO_STEP_MOVE_X_TARGET:")
    assert process.index("case DENSO_STEP_MOVE_X_TARGET:") < process.index("case DENSO_STEP_MOVE_Y_TARGET:")
    assert process.index("case DENSO_STEP_MOVE_Y_TARGET:") < process.index("case DENSO_STEP_MOVE_Z_DOWN:")

    wait_y_mid = process.split("case DENSO_STEP_WAIT_Y_MID:", 1)[1].split(
        "case DENSO_STEP_MOVE_Z_LIFT:", 1)[0]
    assert "DensoCabin_SetTaskStep(DENSO_STEP_MOVE_Z_LIFT);" in wait_y_mid

    move_z_lift = process.split("case DENSO_STEP_MOVE_Z_LIFT:", 1)[1].split(
        "case DENSO_STEP_WAIT_Z_LIFT:", 1)[0]
    assert "DensoCabin_TaskMoveZLift()" in move_z_lift
    assert "DensoCabin_SetTaskStep(DENSO_STEP_WAIT_Z_LIFT);" in move_z_lift

    wait_z_lift = process.split("case DENSO_STEP_WAIT_Z_LIFT:", 1)[1].split(
        "case DENSO_STEP_MOVE_X_TARGET:", 1)[0]
    assert "DensoCabin_SetTaskStep(DENSO_STEP_MOVE_X_TARGET);" in wait_z_lift

    move_x = process.split("case DENSO_STEP_MOVE_X_TARGET:", 1)[1].split(
        "case DENSO_STEP_WAIT_X_TARGET:", 1)[0]
    assert "DensoCabin_TaskMoveXTarget()" in move_x
    assert "DENSO_X_AXIS_MASK" in denso

    wait_x = process.split("case DENSO_STEP_WAIT_X_TARGET:", 1)[1].split(
        "case DENSO_STEP_MOVE_Y_TARGET:", 1)[0]
    assert "DensoCabin_SetTaskStep(DENSO_STEP_MOVE_Y_TARGET);" in wait_x


def test_lower_debug_pickup_unload_return_y_mid_before_final_home():
    denso = read("source/denso_cabin.c")

    for token in [
        "DENSO_STEP_DEBUG_PICKUP_MOVE_Y_MID",
        "DENSO_STEP_DEBUG_PICKUP_WAIT_Y_MID",
        "DENSO_STEP_DEBUG_UNLOAD_MOVE_Y_MID",
        "DENSO_STEP_DEBUG_UNLOAD_WAIT_Y_MID",
    ]:
        assert token in denso

    pickup_roll_body = denso.split("case DENSO_STEP_DEBUG_PICKUP_WAIT_SLOT_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_SLOT_LATCH_UP:", 1)[0]
    assert "denso_staged_done_step = DENSO_STEP_DEBUG_PICKUP_MOVE_Y_MID;" in pickup_roll_body
    assert "DENSO_STEP_DEBUG_PICKUP_HOME" not in pickup_roll_body

    pickup_mid_body = denso.split("case DENSO_STEP_DEBUG_PICKUP_MOVE_Y_MID:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_HOME:", 1)[0]
    assert "DensoCabin_TaskMoveYMid()" in pickup_mid_body
    assert "DENSO_STEP_DEBUG_PICKUP_WAIT_Y_MID" in pickup_mid_body
    assert "DensoCabin_SetTaskStep(DENSO_STEP_DEBUG_PICKUP_HOME)" in pickup_mid_body

    unload_roll_body = denso.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_HOME:", 1)[0]
    assert "denso_staged_done_step = DENSO_STEP_DEBUG_UNLOAD_MOVE_Y_MID;" in unload_roll_body
    assert "DensoCabin_SetTaskStep(DENSO_STEP_MOVE_Z_UP);" in unload_roll_body

    unload_mid_body = denso.split("case DENSO_STEP_DEBUG_UNLOAD_MOVE_Y_MID:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_HOME:", 1)[0]
    assert "DensoCabin_TaskMoveYMid()" in unload_mid_body
    assert "DENSO_STEP_DEBUG_UNLOAD_WAIT_Y_MID" in unload_mid_body
    assert "DensoCabin_SetTaskStep(DENSO_STEP_DEBUG_UNLOAD_HOME)" in unload_mid_body


def test_lower_debug_pickup_unload_roller_directions_are_reversed_for_field_wiring():
    denso = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_PLATFORM_RECEIVE_FORWARD 0U",
        "#define DENSO_PLATFORM_SEND_OUT_FORWARD 0U",
        "#define DENSO_TRANSFER_PLATFORM_TO_SLOT_FORWARD 0U",
        "#define DENSO_TRANSFER_SLOT_TO_PLATFORM_FORWARD 1U",
        "#define DENSO_PLATFORM_DEBUG_TO_DOOR_FORWARD 1U",
    ]:
        assert token in denso


def test_lower_manual_move_slot_uses_y_mid_lift_without_latch_down():
    header = read("source/denso_cabin.h")
    protocol = read("source/protocol.c")

    assert "DensoCabin_XyzMovePositionStaged(INT8U position_id, INT8U cabin_target, INT8U latch_down)" in header

    move_slot_body = protocol.split('strcmp(cmd->op, "move_slot")', 1)[1].split(
        'else if (strcmp(cmd->op, "move_door")', 1)[0]
    assert "DensoCabin_XyzMovePositionStaged((INT8U)(DENSO_POS_SLOT1 + slot - 1), 1U, 0U)" in move_slot_body
    assert "DensoCabin_XyzMovePosition((INT8U)(DENSO_POS_SLOT1 + slot - 1))" not in move_slot_body

    move_door_body = protocol.split('strcmp(cmd->op, "move_door")', 1)[1].split(
        'else if ((strcmp(cmd->op, "jog_forward")', 1)[0]
    assert "DensoCabin_XyzMovePositionStaged((door == DENSO_DOOR_LOWER) ? DENSO_POS_LOWER_DOOR : DENSO_POS_UPPER_DOOR, 0U, 0U)" in move_door_body


def test_lower_task_pickup_unload_slot_moves_keep_latch_down_enabled():
    denso = read("source/denso_cabin.c")

    for step_name in [
        "DENSO_STEP_STORE_MOVE_SLOT",
        "DENSO_STEP_RETRIEVE_MOVE_SLOT",
        "DENSO_STEP_DEBUG_PICKUP_MOVE_SLOT",
        "DENSO_STEP_DEBUG_UNLOAD_MOVE_SLOT",
    ]:
        step_body = denso.split(f"case {step_name}:", 1)[1].split("break;", 1)[0]
        assert "DENSO_SLOT_TO_POSITION(denso_active_task.slot)" in step_body
        assert "1U,\n                1U," in step_body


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
