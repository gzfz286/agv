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


def test_lower_cabin_latch_down_uses_30_percent_xyz_speed():
    denso = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_LATCH_DOWN_SPEED_PERCENT 30U",
        "DensoCabin_XyzMoveSpeedPercent(axis, speed_percent)",
        "DensoCabin_TaskMoveAxesWithSpeedPercent",
    ]:
        assert token in denso

    latch_down = denso.rsplit("static INT8U DensoCabin_TaskMoveCabinLatchDown", 1)[1].split(
        "static INT8U DensoCabin_TaskMoveCabinLatchLift", 1)[0]
    assert "DensoCabin_TaskMoveAxesWithSpeedPercent(&target, DENSO_Z_PAIR_MASK, DENSO_LATCH_DOWN_SPEED_PERCENT)" in latch_down

    latch_lift = denso.rsplit("static INT8U DensoCabin_TaskMoveCabinLatchLift", 1)[1].split(
        "static INT8U DensoCabin_TaskMovePositionStaged", 1)[0]
    assert "DENSO_LATCH_DOWN_SPEED_PERCENT" not in latch_lift


def test_lower_cabin_latch_down_uses_calibrated_z_height_and_half_lift_only_when_raising():
    denso = read("source/denso_cabin.c")

    latch_down = denso.rsplit("static INT8U DensoCabin_TaskMoveCabinLatchDown", 1)[1].split(
        "static INT8U DensoCabin_TaskMoveCabinLatchLift", 1)[0]
    assert "DensoCabin_HalfZLiftPulses" not in latch_down
    assert "z_lift_pulses" not in latch_down
    assert "DensoCabin_TaskMoveAxesWithSpeedPercent(&target, DENSO_Z_PAIR_MASK, DENSO_LATCH_DOWN_SPEED_PERCENT)" in latch_down

    lift_body = denso.rsplit("static INT8U DensoCabin_TaskMoveZLift", 1)[1].split(
        "static INT8U DensoCabin_TaskMoveXTarget", 1)[0]
    latch_lift = denso.rsplit("static INT8U DensoCabin_TaskMoveCabinLatchLift", 1)[1].split(
        "static INT8U DensoCabin_TaskMovePositionStaged", 1)[0]
    for body in [lift_body, latch_lift]:
        assert "DensoCabin_HalfZLiftPulses()" in body
        assert "axis[DENSO_AXIS_Z1] - DensoCabin_HalfZLiftPulses()" in body
        assert "axis[DENSO_AXIS_Z2] - DensoCabin_HalfZLiftPulses()" in body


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


def test_lower_xyz_home_can_retry_after_previous_home_timeout_fault():
    denso = read("source/denso_cabin.c")

    helper = denso.split("static void DensoCabin_ClearHomeTimeoutForRetry(void)", 1)[1].split(
        "INT8U DensoCabin_RequestHome(void)", 1)[0]
    for token in [
        "denso_cabin_state.mode == DENSO_MODE_FAULT",
        "denso_cabin_state.fault_code == DENSO_FAULT_HOME_TIMEOUT",
        "DensoCabin_ClearSequenceRuntime(1U);",
        "denso_cabin_state.mode = DENSO_MODE_IDLE;",
        "denso_cabin_state.fault_code = DENSO_FAULT_NONE;",
    ]:
        assert token in helper

    full_home = denso.split("INT8U DensoCabin_RequestHome(void)", 1)[1].split(
        "INT8U DensoCabin_RequestHomeAxis", 1)[0]
    axis_home = denso.split("INT8U DensoCabin_RequestHomeAxis", 1)[1].split(
        "INT8U DensoCabin_RequestHomeZPair", 1)[0]
    z_pair_home = denso.split("INT8U DensoCabin_RequestHomeZPair", 1)[1].split(
        "static void DensoCabin_ProcessHoming", 1)[0]
    for body in [full_home, axis_home, z_pair_home]:
        retry_index = body.index("DensoCabin_ClearHomeTimeoutForRetry();")
        allowed_index = body.index("DensoCabin_ManualMotionAllowed()")
        assert retry_index < allowed_index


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

    assert "DO1_ID, DO2_ID, DO7_ID, DO4_ID, DO5_ID, DO6_ID, DO3_ID" in start_do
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
        "DENSO_CONFIG_VERSION 5U",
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


def test_lower_denso_laser_tolerance_migrates_v4_without_losing_calibration():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "DensoCabinConfigV4_t",
        "DensoCabin_MigrateConfigV4",
        "old_cfg->laser_present_mm",
        "old_cfg->laser_clear_mm",
        "denso_cabin_cfg.laser_present_left_tol_mm[i] = 5U",
        "denso_cabin_cfg.laser_present_right_tol_mm[i] = 5U",
        "denso_cabin_cfg.slot_to_platform_present_mm[i] = 350U",
        "denso_cabin_cfg.slot_to_platform_present_left_tol_mm[i] = 5U",
        "denso_cabin_cfg.slot_to_platform_present_right_tol_mm[i] = 5U",
        "DensoCabin_MigrateConfigV4((const DensoCabinConfigV4_t *)cfg)",
        "laser_present_left_tol_mm",
        "laser_present_right_tol_mm",
        "slot_to_platform_present_mm",
        "slot_to_platform_present_left_tol_mm",
        "slot_to_platform_present_right_tol_mm",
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
        "axis[DENSO_AXIS_Z1] - DensoCabin_HalfZLiftPulses()",
        "axis[DENSO_AXIS_Z2] - DensoCabin_HalfZLiftPulses()",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_denso_z_lift_config_migrates_v5_without_losing_calibration():
    protocol = read("source/protocol.c")

    for token in [
        "#define AGV_HW_CFG_VERSION 7",
        "DensoCabinConfigV3_t",
        "AgvHardwareConfigV5_t",
        "AgvCfg_IsValidV5",
        "AgvCfg_MigrateDensoV3",
        "AgvCfg_MigrateV5",
        "agv_hw_cfg.denso_cabin.z_lift_pulses = DENSO_CABIN_DEFAULT_Z_LIFT_PULSES;",
        "AgvCfg_MigrateV5((const AgvHardwareConfigV5_t *)cfg)",
        "DensoCabinConfigV4_t",
        "AgvHardwareConfigV6_t",
        "AgvCfg_IsValidV6",
        "AgvCfg_MigrateV6",
        "AgvCfg_MigrateV6((const AgvHardwareConfigV6_t *)cfg)",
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


def test_lower_door_release_platform_roller_matches_slot_to_platform_direction():
    denso = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_PLATFORM_RECEIVE_FORWARD 0U",
        "#define DENSO_TRANSFER_PLATFORM_TO_SLOT_FORWARD 0U",
        "#define DENSO_TRANSFER_SLOT_TO_PLATFORM_FORWARD 1U",
        "#define DENSO_PLATFORM_LATCH_BACKOFF_FORWARD DENSO_TRANSFER_PLATFORM_TO_SLOT_FORWARD",
        "#define DENSO_PLATFORM_DOOR_RELEASE_FORWARD DENSO_TRANSFER_SLOT_TO_PLATFORM_FORWARD",
    ]:
        assert token in denso
    assert "#define DENSO_PLATFORM_DOOR_RELEASE_FORWARD 0U" not in denso

    retrieve_send_out = denso.split("case DENSO_STEP_RETRIEVE_SEND_OUT_START:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_WAIT_PLATFORM_EMPTY:", 1
    )[0]
    assert "DensoCabin_TaskRunPlatformRoller(DENSO_PLATFORM_DOOR_RELEASE_FORWARD)" in retrieve_send_out

    debug_unload_door_roll = denso.split("case DENSO_STEP_DEBUG_UNLOAD_DOOR_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_ROLL:", 1
    )[0]
    assert "DensoCabin_TaskRunPlatformRoller(DENSO_PLATFORM_DOOR_RELEASE_FORWARD)" in debug_unload_door_roll


def test_lower_denso_status_reports_roller_direction_mask_for_field_debugging():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")

    for token in [
        "INT8U roller_dir_mask;",
        "denso_cabin_state.roller_dir_mask",
        "denso_cabin_state.roller_dir_mask |= (INT8U)(1U << roller);",
        "denso_cabin_state.roller_dir_mask &= (INT8U)(~(1U << roller));",
        "\\\"roller_dir_mask\\\":%u,\\\"platform_dir\\\":%u",
        "((denso_cabin_state.roller_dir_mask & (1U << DENSO_PLATFORM_ROLLER_INDEX)) != 0U) ? 1U : 0U",
    ]:
        assert token in header or token in denso


def test_lower_denso_default_action_times_are_ten_seconds_in_10ms_ticks():
    denso = read("source/denso_cabin.c")

    defaults_body = denso.split("void DensoCabin_SetDefaults(void)", 1)[1].split(
        "static void DensoCabin_MigrateConfigV1", 1)[0]
    for token in [
        "denso_cabin_cfg.conveyor_to_platform_timeout_ticks = 1000U;",
        "denso_cabin_cfg.platform_to_slot_timeout_ticks = 1000U;",
        "denso_cabin_cfg.slot_to_platform_timeout_ticks = 1000U;",
        "denso_cabin_cfg.platform_to_conveyor_timeout_ticks = 1000U;",
        "denso_cabin_cfg.electric_latch_action_ticks = DENSO_ELECTRIC_LATCH_AUTO_TICKS;",
    ]:
        assert token in defaults_body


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


def test_lower_electric_latch_uses_pwm1_servo_pulse_contract():
    header = read("source/denso_cabin.h")
    denso = read("source/denso_cabin.c")
    protocol = read("source/protocol.c")

    for token in [
        "#define DENSO_ELECTRIC_LATCH_PWM_FREQ_HZ 50U",
        "#define DENSO_ELECTRIC_LATCH_STOP_PULSE_US 1500U",
        "#define DENSO_ELECTRIC_LATCH_MIN_PULSE_US 500U",
        "#define DENSO_ELECTRIC_LATCH_MAX_PULSE_US 2500U",
        "#define DENSO_ELECTRIC_LATCH_DEFAULT_SPEED 500U",
        "#define DENSO_ELECTRIC_LATCH_MANUAL_TICKS 200U",
        "#define DENSO_ELECTRIC_LATCH_AUTO_TICKS 1000U",
        "PWM_Start(PWM1_ID, PWM_CH1FLAG, DENSO_ELECTRIC_LATCH_PWM_FREQ_HZ, DENSO_ELECTRIC_LATCH_STOP_RATE, 0)",
        "rate = (INT16U)(pulse_us / 20U);",
        "PWM_ModifyRate(PWM1_ID, PWM_CH1FLAG, rate);",
        "pulse_us = DENSO_ELECTRIC_LATCH_STOP_PULSE_US - speed",
        "pulse_us = DENSO_ELECTRIC_LATCH_STOP_PULSE_US + speed",
        "DensoCabin_ElectricLatchStop(void)",
        "DensoCabin_ElectricLatchJog(INT8U direction, INT16U speed, INT16U duration_ticks)",
    ]:
        assert token in header or token in denso or token in protocol


def test_lower_electric_latch_pwm1_uses_rate_mode_for_pulse_width_control():
    for path in [
        r"targets/AMKN8638/config/AMKN8638_Config.h",
        r"Config/AMKN8638_Config.h",
    ]:
        config = read(path)
        assert "#define PWM1_MODE           PWM_RATE" in config


def test_lower_electric_latch_disables_generic_pwm_test_owner():
    config = read("Config/test_config.h")
    user_app = read("source/user_app.c")

    assert "#define APP_PWM_TEST_EN      0" in config
    assert "PWM_AppTest();" in user_app


def test_lower_protocol_exposes_manual_electric_latch_rpc():
    header = read("source/protocol.h")
    protocol = read("source/protocol.c")

    for token in [
        "INT32S duration_ms;",
        'cmd->duration_ms = Json_GetIntDefault(json, "duration_ms", -1);',
        "Protocol_DensoDurationTicks",
        'strcmp(cmd->device, "electric_latch")',
        "Protocol_HandleElectricLatchRpc",
        'strcmp(cmd->op, "forward")',
        'strcmp(cmd->op, "reverse")',
        'strcmp(cmd->op, "stop")',
        "DENSO_ELECTRIC_LATCH_MANUAL_TICKS",
        'Protocol_SendAck(ok, "electric_latch", cmd->op, ok ? "queued" : "failed");',
    ]:
        assert token in header or token in protocol


def test_lower_sequences_insert_electric_latch_without_changing_z_latch_down():
    denso = read("source/denso_cabin.c")

    for token in [
        "DENSO_STEP_STORE_ELECTRIC_LATCH_UP",
        "DENSO_STEP_STORE_WAIT_ELECTRIC_LATCH_UP",
        "DENSO_STEP_STORE_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_STORE_WAIT_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_RETRIEVE_WAIT_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP",
        "DENSO_STEP_RETRIEVE_WAIT_ELECTRIC_LATCH_UP",
        "DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_UP",
        "DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_DEBUG_UNLOAD_ELECTRIC_LATCH_RETRACT",
        "DENSO_STEP_DEBUG_UNLOAD_ELECTRIC_LATCH_UP",
    ]:
        assert token in denso

    store_process = denso.rsplit("static void DensoCabin_ProcessStoreTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessRetrieveTask(void)", 1)[0]
    store_baffle = store_process.split("case DENSO_STEP_STORE_WAIT_BAFFLE_RAISE:", 1)[1].split(
        "case DENSO_STEP_STORE_ELECTRIC_LATCH_UP:", 1)[0]
    assert "DensoCabin_TaskWaitBaffle(DENSO_STEP_STORE_ELECTRIC_LATCH_UP)" in store_baffle
    store_latch_up = store_process.split("case DENSO_STEP_STORE_ELECTRIC_LATCH_UP:", 1)[1].split(
        "case DENSO_STEP_STORE_RECEIVE_START:", 1)[0]
    assert "DensoCabin_TaskElectricLatchUp(DENSO_STEP_STORE_WAIT_ELECTRIC_LATCH_UP)" in store_latch_up
    assert "DENSO_STEP_STORE_RECEIVE_START" in store_latch_up

    store_slot_move = store_process.split("case DENSO_STEP_STORE_MOVE_SLOT:", 1)[1].split(
        "case DENSO_STEP_STORE_WAIT_SLOT_MOVE:", 1)[0]
    assert "1U,\n                1U," in store_slot_move
    assert "DENSO_STEP_STORE_ELECTRIC_LATCH_RETRACT" in store_slot_move
    store_wait_slot_move = store_process.split("case DENSO_STEP_STORE_WAIT_SLOT_MOVE:", 1)[1].split(
        "case DENSO_STEP_STORE_ELECTRIC_LATCH_RETRACT:", 1)[0]
    assert "DensoCabin_SetTaskStep(DENSO_STEP_STORE_ELECTRIC_LATCH_RETRACT);" in store_wait_slot_move
    store_retract = store_process.split("case DENSO_STEP_STORE_ELECTRIC_LATCH_RETRACT:", 1)[1].split(
        "case DENSO_STEP_STORE_RETRACT_BAFFLE:", 1)[0]
    assert "DensoCabin_TaskElectricLatchRetract(DENSO_STEP_STORE_WAIT_ELECTRIC_LATCH_RETRACT)" in store_retract
    assert "DENSO_STEP_STORE_RETRACT_BAFFLE" in store_retract

    retrieve_start = denso.split("case DENSO_STEP_RETRIEVE_MOVE_SLOT:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_WAIT_SLOT_MOVE:", 1)[0]
    assert "DensoCabin_TaskMovePositionStaged" in retrieve_start
    retrieve_retract = denso.split("case DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_RETRACT:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_MOVE_SLOT:", 1)[0]
    assert "DensoCabin_TaskElectricLatchRetract(DENSO_STEP_RETRIEVE_WAIT_ELECTRIC_LATCH_RETRACT)" in retrieve_retract
    assert "DENSO_STEP_RETRIEVE_MOVE_SLOT" in retrieve_retract

    retrieve_platform = denso.split("case DENSO_STEP_RETRIEVE_WAIT_PLATFORM_PRESENT:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP:", 1)[0]
    assert "DensoCabin_SetTaskStep(DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP);" in retrieve_platform
    retrieve_latch_up = denso.split("case DENSO_STEP_RETRIEVE_ELECTRIC_LATCH_UP:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_RAISE_BAFFLE:", 1)[0]
    assert "DensoCabin_TaskElectricLatchUp(DENSO_STEP_RETRIEVE_WAIT_ELECTRIC_LATCH_UP)" in retrieve_latch_up
    assert "DENSO_STEP_RETRIEVE_RAISE_BAFFLE" in retrieve_latch_up

    debug_pickup_process = denso.rsplit("static void DensoCabin_ProcessDebugPickupTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessDebugUnloadTask(void)", 1)[0]
    debug_pickup_wait_door = debug_pickup_process.split("case DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR:", 1)[0]
    assert "DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR" in debug_pickup_wait_door
    debug_pickup_close = debug_pickup_process.split("case DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_MOVE_SLOT:", 1)[0]
    assert "DensoCabin_TaskDoorCommand(denso_active_task.door, 0U)" in debug_pickup_close
    assert "DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_CLOSE" in debug_pickup_close
    debug_pickup_retract = debug_pickup_process.split("case DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_RETRACT:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_SLOT_ROLL:", 1)[0]
    assert "DensoCabin_TaskElectricLatchRetract(DENSO_STEP_DEBUG_PICKUP_WAIT_ELECTRIC_LATCH_RETRACT)" in debug_pickup_retract
    assert "DENSO_STEP_DEBUG_PICKUP_SLOT_ROLL" in debug_pickup_retract
    debug_pickup_slot_move = debug_pickup_process.split("case DENSO_STEP_DEBUG_PICKUP_MOVE_SLOT:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_RETRACT:", 1)[0]
    assert "1U,\n                1U," in debug_pickup_slot_move
    assert "DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_RETRACT" in debug_pickup_slot_move


def test_lower_retrieve_rolls_platform_back_against_electric_latch_after_latch_up():
    denso = read("source/denso_cabin.c")

    for token in [
        "DENSO_PLATFORM_LATCH_BACKOFF_FORWARD",
        "DENSO_PLATFORM_LATCH_BACKOFF_TICKS",
        "DENSO_STEP_RETRIEVE_LATCH_BACKOFF_START",
        "DENSO_STEP_RETRIEVE_WAIT_LATCH_BACKOFF",
        "DENSO_STEP_DEBUG_UNLOAD_LATCH_BACKOFF_START",
        "DENSO_STEP_DEBUG_UNLOAD_WAIT_LATCH_BACKOFF",
    ]:
        assert token in denso

    assert "#define DENSO_PLATFORM_LATCH_BACKOFF_FORWARD DENSO_TRANSFER_PLATFORM_TO_SLOT_FORWARD" in denso
    assert "#define DENSO_PLATFORM_LATCH_BACKOFF_TICKS 300U" in denso

    retrieve = denso.rsplit("static void DensoCabin_ProcessRetrieveTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessDebugPickupTask(void)", 1
    )[0]
    retrieve_latch_up_wait = retrieve.split("case DENSO_STEP_RETRIEVE_WAIT_ELECTRIC_LATCH_UP:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_LATCH_BACKOFF_START:", 1
    )[0]
    assert "DensoCabin_TaskWaitElectricLatch(DENSO_STEP_RETRIEVE_LATCH_BACKOFF_START)" in retrieve_latch_up_wait

    retrieve_backoff_start = retrieve.split("case DENSO_STEP_RETRIEVE_LATCH_BACKOFF_START:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_WAIT_LATCH_BACKOFF:", 1
    )[0]
    assert "DensoCabin_TaskRunTransferRollers(denso_active_task.slot, DENSO_PLATFORM_LATCH_BACKOFF_FORWARD)" in retrieve_backoff_start
    assert "DensoCabin_TaskRunPlatformRoller(DENSO_PLATFORM_LATCH_BACKOFF_FORWARD)" not in retrieve_backoff_start
    assert "denso_step_timeout_ticks = DENSO_PLATFORM_LATCH_BACKOFF_TICKS;" in retrieve_backoff_start
    assert "denso_cabin_cfg.slot_to_platform_timeout_ticks" not in retrieve_backoff_start
    assert "DENSO_STEP_RETRIEVE_WAIT_LATCH_BACKOFF" in retrieve_backoff_start

    retrieve_backoff_wait = retrieve.split("case DENSO_STEP_RETRIEVE_WAIT_LATCH_BACKOFF:", 1)[1].split(
        "case DENSO_STEP_RETRIEVE_RAISE_BAFFLE:", 1
    )[0]
    assert "DensoCabin_TaskRollerActionElapsed()" in retrieve_backoff_wait
    assert "DensoCabin_StopAllRollers();" in retrieve_backoff_wait
    assert "DensoCabin_PreparePlatformSendOutDirection();" in retrieve_backoff_wait
    assert "DENSO_STEP_RETRIEVE_RAISE_BAFFLE" in retrieve_backoff_wait

    debug_unload = denso.rsplit("static void DensoCabin_ProcessDebugUnloadTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessTaskMode", 1
    )[0]
    debug_latch_up_wait = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_ELECTRIC_LATCH_UP:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_LATCH_BACKOFF_START:", 1
    )[0]
    assert "DensoCabin_TaskWaitElectricLatch(DENSO_STEP_DEBUG_UNLOAD_LATCH_BACKOFF_START)" in debug_latch_up_wait

    debug_backoff_start = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_LATCH_BACKOFF_START:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_WAIT_LATCH_BACKOFF:", 1
    )[0]
    assert "DensoCabin_TaskRunTransferRollers(denso_active_task.slot, DENSO_PLATFORM_LATCH_BACKOFF_FORWARD)" in debug_backoff_start
    assert "DensoCabin_TaskRunPlatformRoller(DENSO_PLATFORM_LATCH_BACKOFF_FORWARD)" not in debug_backoff_start
    assert "denso_step_timeout_ticks = DENSO_PLATFORM_LATCH_BACKOFF_TICKS;" in debug_backoff_start
    assert "denso_active_task.debug_delay_ticks" not in debug_backoff_start
    assert "DENSO_STEP_DEBUG_UNLOAD_WAIT_LATCH_BACKOFF" in debug_backoff_start

    debug_backoff_wait = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_LATCH_BACKOFF:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_SLOT_LATCH_UP:", 1
    )[0]
    assert "DensoCabin_TaskRollerActionElapsed()" in debug_backoff_wait
    assert "DensoCabin_StopAllRollers();" in debug_backoff_wait
    assert "DensoCabin_PreparePlatformSendOutDirection();" in debug_backoff_wait
    assert "DENSO_STEP_DEBUG_UNLOAD_SLOT_LATCH_UP" in debug_backoff_wait

    debug_slot_latch_up = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_SLOT_LATCH_UP:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_MOVE_DOOR:", 1
    )[0]
    assert "denso_staged_done_step = DENSO_STEP_DEBUG_UNLOAD_MOVE_DOOR;" in debug_slot_latch_up
    assert "DensoCabin_SetTaskStep(DENSO_STEP_MOVE_Z_UP);" in debug_slot_latch_up


def test_lower_denso_door_open_width_is_scalar_config_not_xyz_position():
    header = read("source/protocol.h")
    protocol = read("source/protocol.c")

    for token in [
        "INT32S door_open_position[DENSO_DOOR_COUNT]",
        "cmd->door_open_position[i] = -1",
        'Json_GetIntArrayDefault(json, "door_open_position"',
        'Json_GetIntDefault(json, "door_upper_open_position"',
        'Json_GetIntDefault(json, "door_lower_open_position"',
        "Protocol_DensoSetDoorOpenPosition",
        'Protocol_SendDoorOpenPosition(",\\"door_open_position\\":["',
        '"door_upper_open_position":%ld',
        '"door_lower_open_position":%ld',
    ]:
        assert token in header or token in protocol

    set_body = protocol.split("static void Protocol_HandleConfigSet", 1)[1].split(
        "static void Protocol_HandleConfigRpc", 1)[0]
    assert "Protocol_DensoSetDoorOpenPosition(i, cmd->door_open_position[i]);" in set_body
    assert "denso_cabin_cfg.xyz_position[DENSO_POS_UPPER_DOOR]" in set_body
    assert "door_upper_open_position" not in set_body.split("if (cmd->upper_door_position_valid", 1)[1].split(
        "for (slot_index", 1)[0]


def test_lower_manual_door_open_uses_configured_travel_and_close_runs_to_di5_limit():
    denso = read("source/denso_cabin.c")

    for token in [
        "#define DENSO_DOOR_CLOSE_FORWARD 1U",
        "DensoCabin_PrepareDoorOpen",
        "DensoCabin_DoorOpenTargetToMd2865Position",
        "return -DensoCabin_DoorPointToMd2865Position(point);",
        "DensoCabin_Md2865DoorRunOpenAbsNow",
        "DensoCabin_Md2865DoorRunContinuous",
        "DensoCabin_Md2865DoorRunContinuous(door, DENSO_DOOR_CLOSE_FORWARD)",
        "DensoCabin_Md2865DoorRunOpenAbsNow(door, &denso_cabin_cfg.door[door].open)",
        "DensoCabin_DoorCloseLimitActive()",
        "DensoCabin_Md2865SetDoorCurrentPosition(door, 0L)",
    ]:
        assert token in denso

    task_body = denso.rsplit("static INT8U DensoCabin_TaskDoorCommand", 1)[1].split(
        "static INT8U DensoCabin_TaskRunPlatformRoller", 1
    )[0]
    public_body = denso.rsplit("INT8U DensoCabin_DoorCommand", 1)[1].split(
        "static INT8U DensoCabin_DoorDone", 1
    )[0]
    for body in [task_body, public_body]:
        assert "DensoCabin_PrepareDoorOpen(door)" in body
        assert "DensoCabin_Md2865DoorRunOpenAbsNow(door, &denso_cabin_cfg.door[door].open)" in body
        assert "DensoCabin_Md2865DoorRunAbsNow(door, &denso_cabin_cfg.door[door].open)" not in body
        assert "DensoCabin_Md2865DoorRunContinuous(door, DENSO_DOOR_CLOSE_FORWARD)" in body
        assert "&denso_cabin_cfg.door[door].close" not in body

    prepare_body = denso.split("static INT8U DensoCabin_PrepareDoorOpen", 1)[1].split(
        "static INT8U DensoCabin_Md2865DoorRunOpenAbsNow", 1
    )[0]
    assert "DensoCabin_DoorCloseLimitActive() != 0U" in prepare_body
    assert "DensoCabin_Md2865SetDoorCurrentPosition(door, 0L)" in prepare_body

    open_run_body = denso.split("static INT8U DensoCabin_Md2865DoorRunOpenAbsNow", 1)[1].split(
        "static INT8U DensoCabin_Md2865DoorRunContinuous", 1
    )[0]
    assert "target = DensoCabin_DoorOpenTargetToMd2865Position(point);" in open_run_body

    done_body = denso.split("static INT8U DensoCabin_DoorDone", 1)[1].split(
        "static INT8U DensoCabin_XyzAtTarget", 1
    )[0]
    close_branch = done_body.split("if (denso_active_open_request == 0U)", 1)[1].split(
        "if (DensoCabin_Md2865DoorReadActual", 1
    )[0]
    assert "DensoCabin_DoorCloseLimitActive()" in close_branch
    assert "DensoCabin_Md2865DoorStop(door)" in close_branch
    assert "DensoCabin_Md2865SetDoorCurrentPosition(door, 0L)" in close_branch
    assert "return 0U;" in close_branch
    assert "target = DensoCabin_DoorOpenTargetToMd2865Position(point);" in done_body


def test_lower_auto_and_debug_door_roll_steps_open_before_roll_and_close_after_roll():
    denso = read("source/denso_cabin.c")

    for token in [
        "DENSO_STEP_DEBUG_PICKUP_OPEN_DOOR",
        "DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_OPEN",
        "DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR",
        "DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_CLOSE",
        "DENSO_STEP_DEBUG_UNLOAD_OPEN_DOOR",
        "DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_OPEN",
        "DENSO_STEP_DEBUG_UNLOAD_CLOSE_DOOR",
        "DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_CLOSE",
    ]:
        assert token in denso

    debug_pickup = denso.rsplit("static void DensoCabin_ProcessDebugPickupTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessDebugUnloadTask(void)", 1)[0]
    pickup_move = debug_pickup.split("case DENSO_STEP_DEBUG_PICKUP_MOVE_DOOR:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_OPEN_DOOR:", 1)[0]
    assert "DENSO_STEP_DEBUG_PICKUP_OPEN_DOOR" in pickup_move
    pickup_wait_open = debug_pickup.split("case DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_OPEN:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_UP:", 1)[0]
    assert "DENSO_STEP_DEBUG_PICKUP_ELECTRIC_LATCH_UP" in pickup_wait_open
    pickup_wait_roll = debug_pickup.split("case DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR:", 1)[0]
    assert "DENSO_STEP_DEBUG_PICKUP_CLOSE_DOOR" in pickup_wait_roll
    pickup_wait_close = debug_pickup.split("case DENSO_STEP_DEBUG_PICKUP_WAIT_DOOR_CLOSE:", 1)[1].split(
        "case DENSO_STEP_DEBUG_PICKUP_MOVE_SLOT:", 1)[0]
    assert "DENSO_STEP_DEBUG_PICKUP_MOVE_SLOT" in pickup_wait_close

    debug_unload = denso.rsplit("static void DensoCabin_ProcessDebugUnloadTask(void)", 1)[1].split(
        "static void DensoCabin_ProcessTaskMode", 1)[0]
    unload_move = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_MOVE_DOOR:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_OPEN_DOOR:", 1)[0]
    assert "DENSO_STEP_DEBUG_UNLOAD_OPEN_DOOR" in unload_move
    unload_wait_open = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_OPEN:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_DOOR_ROLL:", 1)[0]
    assert "DENSO_STEP_DEBUG_UNLOAD_DOOR_ROLL" in unload_wait_open
    unload_wait_roll = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_ROLL:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_CLOSE_DOOR:", 1)[0]
    assert "DENSO_STEP_DEBUG_UNLOAD_CLOSE_DOOR" in unload_wait_roll
    unload_wait_close = debug_unload.split("case DENSO_STEP_DEBUG_UNLOAD_WAIT_DOOR_CLOSE:", 1)[1].split(
        "case DENSO_STEP_DEBUG_UNLOAD_MOVE_Y_MID:", 1)[0]
    assert "DENSO_STEP_DEBUG_UNLOAD_MOVE_Y_MID" in unload_wait_close


def test_lower_door_close_done_uses_di5_limit_and_zeroes_door_axis():
    denso = read("source/denso_cabin.c")
    door_done = denso.split("static INT8U DensoCabin_DoorDone", 1)[1].split(
        "static INT8U DensoCabin_XyzAtTarget", 1)[0]

    for token in [
        "DENSO_DOOR_CLOSE_LIMIT_DIN DI5_ID",
        "DensoCabin_Md2865SetDoorCurrentPosition",
        "DensoCabin_DoorCloseLimitActive",
        "DI_Read(DENSO_DOOR_CLOSE_LIMIT_DIN)",
        "DensoCabin_Md2865DoorStop(door)",
        "DensoCabin_Md2865SetDoorCurrentPosition(door, 0L)",
    ]:
        assert token in denso
    assert "denso_active_open_request == 0U" in door_done
    assert "DensoCabin_DoorCloseLimitActive()" in door_done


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
