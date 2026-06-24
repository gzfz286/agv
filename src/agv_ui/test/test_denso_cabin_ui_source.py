from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "src/agv_ui/src/pages/SettingsPage.cpp"
MANUAL = ROOT / "src/agv_ui/src/pages/ManualPage.cpp"
HARDWARE = ROOT / "src/agv_ui/src/pages/HardwareConfigPage.cpp"
HARDWARE_H = ROOT / "src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h"
ESTOP_BAR = ROOT / "src/agv_ui/src/widgets/EStopBar.cpp"
BRIDGE_H = ROOT / "src/agv_ui/include/agv_ui/RosBridge.h"
BRIDGE_CPP = ROOT / "src/agv_ui/src/RosBridge.cpp"


def test_settings_page_uses_denso_cabin_labels_and_rpc_fields():
    text = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    for token in [
        "电装箱体配置",
        "A1/B1 运动轴485",
        "A2/B2 TOF/激光485",
        "A1/B1 仓门485",
        "上门地址",
        "下门地址",
        "公共无刷速度",
        "TOF完全到位",
        "X原点",
        "Z2原点",
        "bldc_speed_mv",
        "tof_full_mm",
        "laser_addr",
        "laser_present_mm",
        "laser_present_left_tol_mm",
        "laser_present_right_tol_mm",
        "laser_clear_mm",
        "slot_to_platform_present_mm",
        "slot_to_platform_present_left_tol_mm",
        "slot_to_platform_present_right_tol_mm",
    ]:
        assert token in text


def test_manual_page_has_denso_slot_and_xyz_controls():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    for token in ["1仓", "6仓", "XYZ", "回原点", "TOF距离", "入仓", "出仓"]:
        assert token in text
    assert "7仓" not in text


def test_manual_page_sends_specific_denso_rpc_ops():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    for token in [
        'sendDensoRpcAfterHardwareEnabled("door", op, motor_id)',
        'sendDensoRpcAfterHardwareEnabled("xyz", "home"',
        'sendDensoRpcAfterHardwareEnabled("xyz", "move_slot"',
        'sendDensoRpc("slot", "roll"',
        'sendDensoRpc("slot", "stop"',
        'sendDensoRpc("sensor", "tof_read"',
    ]:
        assert token in text
    assert 'sendDensoRpc("door", op, motor_id)' not in text
    assert 'sendDensoRpc("diag", op' not in text


def test_manual_xyz_home_requires_confirmation_dialog():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "#include <QMessageBox>",
        "bool confirmDensoXyzHome(const QString& target);",
        "void sendDensoXyzHome();",
        "bool ManualPage::confirmDensoXyzHome",
        "QMessageBox::warning",
        "QMessageBox::Yes | QMessageBox::No",
        "QMessageBox::Yes",
        "if (!confirmDensoXyzHome(",
        "sendDensoXyzHome();",
    ]:
        assert token in header or token in source

    full_home = source.split("void ManualPage::sendDensoXyzHome()", 1)[1].split(
        "void ManualPage::sendDensoAxisHome", 1
    )[0]
    assert "if (!confirmDensoXyzHome(" in full_home
    assert 'sendDensoRpcAfterHardwareEnabled("xyz", "home")' in full_home
    assert full_home.index("confirmDensoXyzHome") < full_home.index('sendDensoRpcAfterHardwareEnabled("xyz", "home")')

    axis_home = source.split("void ManualPage::sendDensoAxisHome", 1)[1].split(
        "void ManualPage::sendDensoAxisZero", 1
    )[0]
    assert "if (!confirmDensoXyzHome(" in axis_home
    assert 'sendDensoRpcAfterHardwareEnabled("xyz", "home_axis", axis)' in axis_home
    assert axis_home.index("confirmDensoXyzHome") < axis_home.index('sendDensoRpcAfterHardwareEnabled("xyz", "home_axis", axis)')


def test_manual_page_adds_six_slot_debug_sequence_controls_and_calibration():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "QComboBox",
        "QSpinBox",
        "denso_door_select_",
        "denso_slot_select_",
        "denso_status_label_",
        "setRange(1, 6)",
        "for (int slot = 1; slot <= 6; ++slot)",
        'sendDensoDebugSequence("debug_pickup")',
        'sendDensoDebugSequence("debug_unload")',
        "sendDensoEmergencyStop()",
        "sendDensoCalibrateYMid()",
        'sendDensoCalibrateDoor("upper")',
        'sendDensoCalibrateDoor("lower")',
        'params["slot"] = selectedDensoSlot()',
        'params["door"] = selectedDensoDoor()',
        'params["delay_ms"] = 10000',
        'sendDensoRpc("sequence", op, 0, params)',
        'sendDensoRpc("estop", "stop")',
        'sendDensoRpc("config", "calibrate_y_mid")',
        'QJsonObject{{"door", door}}',
        'sendDensoRpc("config", "calibrate_door", 0, QJsonObject{{"door", door}})',
    ]:
        assert token in header or token in source
    assert "slot <= 7" not in source


def test_manual_page_uses_global_bottom_clear_estop_button():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")
    estop_bar = ESTOP_BAR.read_text(encoding="utf-8", errors="ignore")

    assert "btnClear" in estop_bar
    assert "requestClearEStop" in estop_bar
    assert "manualClearEStopButton" not in source
    assert "clearManualEmergencyStop" not in header
    assert "clearManualEmergencyStop" not in source
    assert "requestClearEStop" not in source


def test_manual_door_calibration_has_independent_upper_lower_buttons():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        'sendDensoCalibrateDoor(const QString& door)',
        'sendDensoCalibrateDoor("upper")',
        'sendDensoCalibrateDoor("lower")',
        'QJsonObject{{"door", door}}',
    ]:
        assert token in header or token in source

    calibrate_body = source.split("void ManualPage::sendDensoCalibrateDoor", 1)[1].split(
        "void ManualPage::updateDensoCabinState", 1)[0]
    assert "selectedDensoDoor()" not in calibrate_body


def test_manual_page_has_electric_latch_manual_controls():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "sendDensoElectricLatchJog",
        "sendDensoElectricLatchStop",
        "卡扣上升",
        "卡扣缩回",
        "卡扣停止",
        'sendDensoElectricLatchJog("up")',
        'sendDensoElectricLatchJog("retract")',
        'sendDensoRpcAfterHardwareEnabled("electric_latch", op, 0,',
        'QJsonObject{{"speed", 500}, {"duration_ms", 2000}}',
        'sendDensoRpc("electric_latch", "stop")',
    ]:
        assert token in header or token in source


def test_manual_door_buttons_use_target_open_close_actions_not_hold_jog():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "sendDensoDoorCommand",
        'addDoorAction(0, 0, "上门开", 1, "open")',
        'addDoorAction(0, 1, "上门关", 1, "close")',
        'addDoorAction(0, 2, "下门开", 2, "open")',
        'addDoorAction(0, 3, "下门关", 2, "close")',
        ]:
        assert token in header or token in source

    door_body = source.split("auto* doorJogBox = new QFrame", 1)[1].split(
        "lay->addWidget(doorJogBox);", 1
    )[0]
    assert '"jog_forward"' not in door_body
    assert '"jog_reverse"' not in door_body
    assert '"jog_stop"' not in door_body
    assert "&QPushButton::released" not in door_body


def test_manual_page_receives_denso_status_progress_from_ros_bridge():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    bridge_h = BRIDGE_H.read_text(encoding="utf-8", errors="ignore")
    bridge_cpp = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        '#include "agv_msgs/msg/denso_cabin_state.hpp"',
        "sub_denso_cabin_state_",
        "densoCabinStateChanged",
        '"denso_cabin_state"',
        "msg->mode",
        "msg->step",
        "msg->active_slot",
        "msg->active_door",
        "msg->roller_mask",
        "msg->roller_dir_mask",
        "msg->platform_dir",
        "pdir=%10",
        "msg->fault_code",
        "updateDensoCabinState",
        "denso_status_label_->setText",
    ]:
        assert token in header or token in bridge_h or token in bridge_cpp or token in source


def test_manual_denso_actions_wait_for_enable_ack_before_sending_motion_rpc():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "sendDensoRpcAfterHardwareEnabled",
        "handleDensoEnableResult",
        "pending_denso_enable_request_json_",
        "pending_denso_action_request_json_",
        "mcuRpcResultForRequest",
        "request_json != pending_denso_enable_request_json_",
        "bridge_->notification(",
        "电装动作请求已发起",
        "bridge_->requestMcuRpc(action_json)",
        'sendDensoRpcAfterHardwareEnabled("xyz", "home"',
        'sendDensoRpcAfterHardwareEnabled("xyz", "home_axis", axis)',
        'sendDensoRpcAfterHardwareEnabled("xyz", "move_slot", 0, QJsonObject{{"slot", slot}})',
    ]:
        assert token in header or token in source


def test_manual_door_buttons_use_target_actions_for_limit_based_motion():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        'sendDensoDoorCommand(1, "open")',
        'sendDensoDoorCommand(1, "close")',
        'sendDensoDoorCommand(2, "open")',
        'sendDensoDoorCommand(2, "close")',
        'sendDensoDoorCommand(1, "stop")',
        'sendDensoDoorCommand(2, "stop")',
        'addDoorAction(0, 0, "上门开", 1, "open")',
        'addDoorAction(0, 1, "上门关", 1, "close")',
        'addDoorAction(0, 2, "下门开", 2, "open")',
        'addDoorAction(0, 3, "下门关", 2, "close")',
        'sendDensoDoorCommand',
        'sendDensoRpcAfterHardwareEnabled("door", op, motor_id)',
    ]:
        assert token in text
    door_body = text.split("auto* doorJogBox = new QFrame", 1)[1].split(
        "lay->addWidget(doorJogBox);", 1
    )[0]
    top_body = text.split("auto* top = new QFrame", 1)[1].split(
        "auto* debugBox = new QFrame", 1
    )[0]
    for token in [
        "addTopHoldButton",
        '"jog_forward"',
        '"jog_reverse"',
        '"jog_stop"',
        "QPushButton::pressed",
        "QPushButton::released",
    ]:
        assert token not in door_body
        assert token not in top_body
    assert 'QJsonObject{{"speed", 30000}}' not in text


def test_denso_manual_door_commands_use_configured_door_rpc_not_diag_id():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        'addDoorAction(0, 0, "上门开", 1, "open")',
        'addDoorAction(0, 1, "上门关", 1, "close")',
        'addDoorAction(0, 2, "下门开", 2, "open")',
        'addDoorAction(0, 3, "下门关", 2, "close")',
        'sendDensoRpcAfterHardwareEnabled("door", op, motor_id)',
    ]:
        assert token in text
    assert 'bridge_->sendDensoRpc("diag", op, motor_id' not in text


def test_denso_stepper_speed_ui_limit_is_240000():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    assert "constexpr int kMd2865SpeedMax = 240000;" in source
    assert 'makeSpin(1, kMd2865SpeedMax, kMd2865SpeedMax)' in source
    assert 'denso_.xyz_home_speed, 1, kMd2865SpeedMax, 6000' in source
    for token in [
        '{"速度", &editors.speed, 0, kMd2865SpeedMax, 300}',
        '{"加速", &editors.accel, 0, kMd2865SpeedMax, 100}',
        '{"减速", &editors.decel, 0, kMd2865SpeedMax, 100}',
    ]:
        assert token in source


def test_hardware_config_page_edits_denso_positions_and_motion_params():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h").read_text(
        encoding="utf-8", errors="ignore")
    source = (ROOT / "src/agv_ui/src/pages/HardwareConfigPage.cpp").read_text(
        encoding="utf-8", errors="ignore")

    for token in [
        "door_positions",
        "slot_positions",
        "door_motion",
        "xyz_home_speed",
        "xyz_jog_speed",
        "xyz_home_timeout_ticks",
        "xyz_move_timeout_ticks",
        "xyz_position_tolerance",
        "xyz_speed_zero_threshold",
        "z_lift_pulses",
        "y_mid_position",
        "y_plus_position",
        "y_minus_position",
        "electric_latch_action_ticks",
        'chunk["rs485_laser_uart"]',
        'chunk["laser_addr"]',
        'chunk["laser_present_mm"]',
        'chunk["laser_present_left_tol_mm"]',
        'chunk["laser_present_right_tol_mm"]',
        'chunk["laser_clear_mm"]',
        'chunk["slot_to_platform_present_mm"]',
        'chunk["slot_to_platform_present_left_tol_mm"]',
        'chunk["slot_to_platform_present_right_tol_mm"]',
        'chunk["z_lift_pulses"]',
        'chunk["y_mid_position"]',
        'chunk["electric_latch_action_ticks"]',
        'chunk["xyz_jog_speed"]',
        'cfg.value("rs485_laser_uart")',
        'cfg.value("laser_addr")',
        'cfg.value("xyz_jog_speed")',
        'cfg.value("z_lift_pulses")',
        'cfg.value("electric_latch_action_ticks")',
        '"door_open_turns"',
        '"door_open_pulses"',
        '"door_close_turns"',
        '"door_close_pulses"',
        '"door_speed"',
        '"door_accel"',
        '"door_decel"',
        '"door_timeout_ticks"',
    ]:
        assert token in header or token in source


def test_hardware_config_defaults_match_lower_denso_defaults():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "std::array<QSpinBox*, 7> laser_present_left_tol_mm{}",
        "std::array<QSpinBox*, 7> laser_present_right_tol_mm{}",
        "std::array<QSpinBox*, 6> slot_to_platform_present_mm{}",
        "std::array<QSpinBox*, 6> slot_to_platform_present_left_tol_mm{}",
        "std::array<QSpinBox*, 6> slot_to_platform_present_right_tol_mm{}",
        "QSpinBox* electric_latch_action_ticks{nullptr};",
    ]:
        assert token in header

    for token in [
        "denso_.rs485_drive_uart->setValue(2)",
        "denso_.rs485_tof_uart->setValue(5)",
        "denso_.rs485_door_uart->setValue(2)",
        "denso_.door_upper_addr->setValue(11)",
        "denso_.door_lower_addr->setValue(12)",
        "denso_.xyz_x_addr->setValue(1)",
        "denso_.xyz_y_addr->setValue(2)",
        "denso_.xyz_z1_addr->setValue(3)",
        "denso_.xyz_z2_addr->setValue(4)",
        "laser_addr_cache_ = {{7, 1, 2, 3, 4, 5, 6}}",
        "denso_.laser_addr[i]->setValue(laser_addr_cache_[i])",
        "denso_.bldc_speed_mv->setValue(2500)",
        "denso_.laser_present_mm[i]->setValue(350)",
        "denso_.laser_present_left_tol_mm[i]->setValue(5)",
        "denso_.laser_present_right_tol_mm[i]->setValue(5)",
        "denso_.laser_clear_mm[i]->setValue(600)",
        "denso_.slot_to_platform_present_mm[i]->setValue(350)",
        "denso_.slot_to_platform_present_left_tol_mm[i]->setValue(5)",
        "denso_.slot_to_platform_present_right_tol_mm[i]->setValue(5)",
        "denso_.electric_latch_action_ticks->setValue(10000)",
        "denso_.z_lift_pulses->setValue(180000)",
        "setChecksFromMask(denso_.home_polarity, 0x0F)",
        'cfg.value("home_polarity_mask").toInt(0x0F)',
        'cfg.value("laser_present_left_tol_mm").toArray()',
        'cfg.value("laser_present_right_tol_mm").toArray()',
        'cfg.value("slot_to_platform_present_mm").toArray()',
        'cfg.value("slot_to_platform_present_left_tol_mm").toArray()',
        'cfg.value("slot_to_platform_present_right_tol_mm").toArray()',
        'cfg.value("electric_latch_action_ticks").toInt(1000)',
    ]:
        assert token in source


def test_hardware_config_page_exposes_roller_and_electric_latch_action_times():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    assert "QSpinBox* electric_latch_action_ticks{nullptr};" in header
    assert "取放样动作时间" in source
    assert "addActionTimeSpinRow" in source
    assert "denso_.electric_latch_action_ticks, 1, 60000, 1000" in source
    assert 'chunk["electric_latch_action_ticks"] = ticksFromMs(denso_.electric_latch_action_ticks->value());' in save_body
    roller_chunk = next(
        chunk for chunk in save_body.split("pending_save_chunks_.append(chunk);")
        if 'chunk["slot_to_platform_timeout_ticks"]' in chunk
    )
    assert 'chunk["platform_to_conveyor_timeout_ticks"]' in roller_chunk
    assert 'chunk["electric_latch_action_ticks"]' in roller_chunk


def test_hardware_config_save_notifies_and_refreshes_config_after_success():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    assert "notifyHardwareConfigSaving" in source
    assert 'beginMcuRpcAction("save_denso_config")' in source
    save_result = source.split('if (action == "save_denso_config")', 1)[1].split(
        'if (action == "tof_snapshot")', 1
    )[0]
    assert "requestHardwareConfig();" in save_result


def test_hardware_config_save_is_chunked_below_lower_uart_rx_buffer():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "pending_save_chunks_",
        "pending_save_chunk_total_",
        "sendNextHardwareSaveChunk",
    ]:
        assert token in header
        assert token in source
    assert "pending_save_chunks_.append" in source
    assert 'chunk["op"] = "save";' in source
    assert 'chunk["xyz_jog_speed"]' in source
    assert 'root["slot_positions"] = slot_positions;' not in source


def test_hardware_config_save_does_not_bulk_write_calibrated_positions():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    assert 'chunk["upper_door_position"]' not in save_body
    assert 'chunk["lower_door_position"]' not in save_body
    assert 'chunk["position_id"]' not in save_body
    assert 'chunk["xyz_position"]' not in save_body
    assert 'chunk["y_plus_position"]' not in save_body
    assert 'chunk["y_minus_position"]' not in save_body
    assert 'sendDensoRpc("config", "calibrate_slot"' in (MANUAL.read_text(encoding="utf-8", errors="ignore"))


def test_hardware_config_backfills_bulk_y_fields_from_calibrated_positions_without_saving_them():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        "int firstNonZeroAxisValue",
        "const int axis_index",
        "arr[row].toArray()",
        "values[axis_index].toInt(0)",
        "int y_plus_position = cfg.value(\"y_plus_position\").toInt(0);",
        "if (y_plus_position == 0) y_plus_position = firstNonZeroAxisValue(slotArray, 1);",
        "int y_minus_position = cfg.value(\"y_minus_position\").toInt(0);",
        "if (y_minus_position == 0) y_minus_position = firstNonZeroAxisValue(cfg.value(\"lower_door_position\").toArray(), 1);",
        "denso_.y_plus_position->setValue(y_plus_position)",
        "denso_.y_minus_position->setValue(y_minus_position)",
    ]:
        assert token in source

    assert 'chunk["y_mid_position"]' in save_body
    assert 'chunk["y_plus_position"]' not in save_body
    assert 'chunk["y_minus_position"]' not in save_body


def test_hardware_config_save_uses_scalar_door_motion_fields():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        'chunk["door_upper_close_turns"]',
        'chunk["door_lower_close_turns"]',
        'chunk["door_upper_open_position"]',
        'chunk["door_lower_open_position"]',
        'chunk["door_upper_speed"]',
        'chunk["door_upper_decel"]',
        'chunk["door_lower_speed"]',
        'chunk["door_lower_timeout_ticks"]',
    ]:
        assert token in save_body
    assert save_body.index('chunk["door_lower_open_position"]') < save_body.index('pending_save_chunks_.append(chunk);', save_body.index('chunk["door_lower_open_position"]'))
    assert save_body.index('chunk["door_upper_close_turns"]') > save_body.index('pending_save_chunks_.append(chunk);', save_body.index('chunk["door_lower_open_position"]'))
    for token in [
        'chunk["door_open_turns"]',
        'chunk["door_open_pulses"]',
        'chunk["door_close_turns"]',
        'chunk["door_close_pulses"]',
        'chunk["door_speed"]',
        'chunk["door_accel"]',
        'chunk["door_decel"]',
        'chunk["door_timeout_ticks"]',
    ]:
        assert token not in save_body


def test_hardware_config_exposes_scalar_door_open_width_positions():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        "std::array<QSpinBox*, 2> door_open_positions{}",
        "doorOpenPositionFromEditors",
        "setDoorOpenPositionEditors",
        'cfg.value("door_upper_open_position")',
        'cfg.value("door_lower_open_position")',
        'chunk["door_upper_open_position"] = doorOpenPositionFromEditors(denso_.door_motion[0]);',
        'chunk["door_lower_open_position"] = doorOpenPositionFromEditors(denso_.door_motion[1]);',
    ]:
        assert token in header or token in source

    open_position_chunk = next(
        chunk for chunk in save_body.split("pending_save_chunks_.append(chunk);")
        if 'chunk["door_upper_open_position"]' in chunk
    )
    assert 'chunk["door_lower_open_position"]' in open_position_chunk
    assert 'chunk["door_upper_open_turns"]' not in save_body
    assert 'chunk["door_upper_open_pulses"]' not in save_body
    assert 'chunk["door_lower_open_turns"]' not in save_body
    assert 'chunk["door_lower_open_pulses"]' not in save_body


def test_hardware_config_save_uses_full_seven_laser_arrays():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        "QJsonArray laserAddr",
        "QJsonArray laserPresent",
        "QJsonArray laserPresentLeftTol",
        "QJsonArray laserPresentRightTol",
        "QJsonArray laserClear",
        "QJsonArray slotToPlatformPresent",
        "QJsonArray slotToPlatformPresentLeftTol",
        "QJsonArray slotToPlatformPresentRightTol",
        "for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i)",
        "laserAddr.append",
        "laserPresent.append",
        "laserPresentLeftTol.append",
        "laserPresentRightTol.append",
        "laserClear.append",
        "slotToPlatformPresent.append",
        "slotToPlatformPresentLeftTol.append",
        "slotToPlatformPresentRightTol.append",
        'chunk["laser_addr"] = laserAddr;',
        'chunk["laser_present_mm"] = laserPresent;',
        'chunk["laser_present_left_tol_mm"] = laserPresentLeftTol;',
        'chunk["laser_present_right_tol_mm"] = laserPresentRightTol;',
        'chunk["laser_clear_mm"] = laserClear;',
        'chunk["slot_to_platform_present_mm"] = slotToPlatformPresent;',
        'chunk["slot_to_platform_present_left_tol_mm"] = slotToPlatformPresentLeftTol;',
        'chunk["slot_to_platform_present_right_tol_mm"] = slotToPlatformPresentRightTol;',
    ]:
        assert token in save_body
    assert 'chunk["tof_cabin_end_addr"] = denso_.tof_cabin_end_addr->value();' not in save_body


def test_hardware_config_names_slot_to_platform_threshold_as_workpiece_platform_position():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    assert "仓内激光传感器" in source
    assert "工件到位平台位置" in source
    assert "出仓到平台 mm" not in source
    assert "slot_to_platform_present_mm" in source


def test_hardware_config_save_keeps_laser_and_slot_arrays_in_short_rpc_chunks():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]
    chunks = save_body.split("pending_save_chunks_.append(chunk);")

    long_frame_fields = [
        'chunk["laser_present_mm"]',
        'chunk["laser_present_left_tol_mm"]',
        'chunk["laser_present_right_tol_mm"]',
        'chunk["laser_clear_mm"]',
        'chunk["slot_to_platform_present_mm"]',
        'chunk["slot_to_platform_present_left_tol_mm"]',
        'chunk["slot_to_platform_present_right_tol_mm"]',
    ]
    for field in long_frame_fields:
        assert field in save_body

    for chunk_body in chunks:
        present = [field for field in long_frame_fields if field in chunk_body]
        assert len(present) <= 1, present

    bldc_chunk = next(chunk for chunk in chunks if 'chunk["bldc_speed_mv"]' in chunk)
    assert 'chunk["stable_samples"]' in bldc_chunk
    for field in long_frame_fields:
        assert field not in bldc_chunk


def test_hardware_config_snapshot_reads_all_seven_lasers():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "std::array<QLabel*, 7> tof_distance_labels_{}",
        'root["op"] = "laser_read_all";',
        'const auto laser_mm = obj.value("laser_mm").toArray();',
        "for (int i = 0; i < static_cast<int>(tof_distance_labels_.size())",
        "setTofDistanceLabel(i, laser_mm[i].toInt(0)",
        "tof_distance_labels_[i] = new QLabel",
    ]:
        assert token in header or token in source


def test_manual_xyz_jog_uses_saved_mcu_speed_instead_of_hardcoded_ui_speed():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    body = text.split("void ManualPage::sendDensoAxisJog", 1)[1].split("\n}", 1)[0]

    assert 'sendDensoRpc("xyz", "jog_forward", axis)' in body
    assert 'sendDensoRpc("xyz", "jog_reverse", axis)' in body
    assert 'QJsonObject{{"speed", 30000}}' not in body


def test_hardware_config_page_has_visible_mcu_rpc_status_label():
    header = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "mcu_rpc_status_label_",
        "setHardwareConfigStatus",
    ]:
        assert token in header
        assert token in source
    for token in [
        "下位机配置状态",
        "正在读取下位机配置",
        "正在保存硬件配置到下位机 Flash",
        "正在发送重启下位机命令",
        "cardRoot->addWidget(mcu_rpc_status_label_",
    ]:
        assert token in source


def test_manual_page_uses_hold_to_run_for_denso_axes_and_rollers():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        "sendDensoAxisJog",
        "sendDensoSlotStop",
        "sendDensoPlatformRoll",
        "sendDensoPlatformStop",
        "sendDensoAxisHome",
        "sendDensoAxisZero",
        "sendDensoDoorZero",
        "sendDensoCalibrateSlot",
        'sendDensoRpc("xyz", "jog_forward"',
        'sendDensoRpc("xyz", "jog_reverse"',
        'sendDensoRpc("xyz", "jog_stop"',
        'sendDensoRpcAfterHardwareEnabled("xyz", "home_axis"',
        'sendDensoRpc("xyz", "set_zero"',
        'sendDensoRpc("door", "set_zero"',
        'sendDensoRpc("config", "calibrate_slot"',
        'sendDensoRpc("slot", "platform_roll"',
        'sendDensoRpc("slot", "stop", 0)',
        "QPushButton::pressed",
        "QPushButton::released",
    ]:
        assert token in text


def test_manual_page_keeps_denso_background_disabled_for_bench_jogs():
    header = (ROOT / "src/agv_ui/include/agv_ui/pages/ManualPage.h").read_text(
        encoding="utf-8", errors="ignore")
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    assert "ensureDensoHardwareEnabled" in header
    assert "void ManualPage::ensureDensoHardwareEnabled()" in text
    assert 'densoRpcRequestJson(' in text
    assert '"config", "set_denso_hw", 0, QJsonObject{{"enabled", 1}}' in text

    show_event = text.split("void ManualPage::showEvent", 1)[1].split(
        "void ManualPage::hideEvent", 1
    )[0]
    assert "ensureDensoHardwareEnabled();" not in show_event
    for function_name in [
        "sendDensoAxisJog",
        "sendDensoAxisZero",
        "sendDensoDoorZero",
    ]:
        body = text.split(f"void ManualPage::{function_name}", 1)[1].split("\n}", 1)[0]
        assert "ensureDensoHardwareEnabled();" not in body
    for function_name in [
        "sendDensoSlotRoll",
        "sendDensoPlatformRoll",
        "sendDensoCalibrateSlot",
    ]:
        body = text.split(f"void ManualPage::{function_name}", 1)[1].split("\n}", 1)[0]
        assert "ensureDensoHardwareEnabled();" in body
    body = text.split("void ManualPage::sendDensoAxisHome", 1)[1].split("\n}", 1)[0]
    assert "sendDensoRpcAfterHardwareEnabled" in body


def test_manual_page_presents_z_as_synchronized_zz_axis_only():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    assert 'const QStringList axisNames = {"X", "Y", "ZZ"};' in text
    assert "axis <= 3" in text
    assert '"Z1", "Z2"' not in text


def test_manual_page_wraps_denso_controls_in_scroll_area():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")
    assert "QScrollArea" in text
    assert "setWidgetResizable(true)" in text


def test_ros_bridge_has_denso_rpc_helpers():
    header = BRIDGE_H.read_text(encoding="utf-8", errors="ignore")
    source = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")
    assert "sendDensoRpc" in header
    assert "sendDensoRpc" in source
    assert "requestMcuRpc" in source
    assert "sequence" in source
    assert "slot" in source


def test_ros_bridge_emits_request_scoped_mcu_rpc_result():
    header = BRIDGE_H.read_text(encoding="utf-8", errors="ignore")
    source = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")

    assert "void mcuRpcResultForRequest(const QString& request_json" in header
    assert "emit mcuRpcResultForRequest(request_json" in source
    assert "[this, request_json]" in source


def test_denso_rpc_helper_preserves_reserved_fields_after_params_merge():
    source = BRIDGE_CPP.read_text(encoding="utf-8", errors="ignore")
    helper = source[source.index("void RosBridge::sendDensoRpc"):]
    assert "reserved" in helper
    for key in ['"cmd"', '"device"', '"op"', '"id"']:
        assert key in helper
    assert "reserved.contains(it.key())" in helper
    assert "continue;" in helper
    assert 'body["id"] = id;' in helper


def test_settings_page_guards_pending_mcu_rpc_action_and_clears_on_response():
    header_text = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    assert "bool beginMcuRpcAction(const QString& action);" in header_text
    assert "bool HardwareConfigPage::beginMcuRpcAction" in source
    assert "pending_rpc_action_.isEmpty()" in source
    assert "pending_rpc_action_.clear();" in source
    assert "const QString action = pending_rpc_action_;" in source
    for action in [
        'beginMcuRpcAction("get")',
        'beginMcuRpcAction("save_denso_config")',
        'beginMcuRpcAction("defaults")',
        'beginMcuRpcAction("reset")',
        'beginMcuRpcAction("tof_snapshot")',
    ]:
        assert action in source


def test_hardware_config_page_ignores_mcu_rpc_results_for_other_requests():
    header_text = HARDWARE_H.read_text(encoding="utf-8", errors="ignore")
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

    assert "pending_rpc_request_json_" in header_text
    assert "sendHardwareMcuRpc" in header_text
    assert "mcuRpcResultForRequest" in source
    assert "request_json != pending_rpc_request_json_" in source
    assert "bridge_->requestMcuRpc(pending_rpc_request_json_)" in source
