from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "src/agv_ui/src/pages/SettingsPage.cpp"
MANUAL = ROOT / "src/agv_ui/src/pages/ManualPage.cpp"
HARDWARE = ROOT / "src/agv_ui/src/pages/HardwareConfigPage.cpp"
HARDWARE_H = ROOT / "src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h"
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
        "laser_clear_mm",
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
        'sendDensoDoorJog(motor_id, op)',
        'sendDensoDoorJog(motor_id, "jog_stop")',
        'sendDensoRpcAfterHardwareEnabled("xyz", "home"',
        'sendDensoRpcAfterHardwareEnabled("xyz", "move_slot"',
        'sendDensoRpc("slot", "roll"',
        'sendDensoRpc("slot", "stop"',
        'sendDensoRpc("sensor", "tof_read"',
    ]:
        assert token in text
    assert 'sendDensoRpc("door", op, motor_id)' in text
    assert 'sendDensoRpc("diag", op' not in text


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


def test_manual_door_buttons_use_single_md2865_jog_for_bench_debug():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        'addTopHoldButton(0, 0',
        'addTopHoldButton(0, 1',
        'addTopHoldButton(0, 2',
        'addTopHoldButton(0, 3',
        'addDoorHold(0, 0',
        'addDoorHold(0, 1',
        'addDoorHold(0, 2',
        'addDoorHold(0, 3',
        '"jog_forward"',
        '"jog_reverse"',
        '"jog_stop"',
        "QPushButton::pressed",
        "QPushButton::released",
    ]:
        assert token in text
    assert 'QJsonObject{{"speed", 30000}}' not in text


def test_denso_manual_door_jog_uses_configured_door_rpc_not_diag_id():
    text = MANUAL.read_text(encoding="utf-8", errors="ignore")

    for token in [
        'sendDensoDoorJog(1, "jog_forward")',
        'sendDensoDoorJog(1, "jog_reverse")',
        'sendDensoDoorJog(1, "jog_stop")',
        'sendDensoDoorJog(2, "jog_forward")',
        'sendDensoDoorJog(2, "jog_reverse")',
        'sendDensoDoorJog(2, "jog_stop")',
        'bridge_->sendDensoRpc("door", op, motor_id)',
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
        'chunk["rs485_laser_uart"]',
        'chunk["laser_addr"]',
        'chunk["laser_present_mm"]',
        'chunk["laser_clear_mm"]',
        'chunk["z_lift_pulses"]',
        'chunk["y_mid_position"]',
        'chunk["y_plus_position"]',
        'chunk["y_minus_position"]',
        'chunk["xyz_jog_speed"]',
        'cfg.value("rs485_laser_uart")',
        'cfg.value("laser_addr")',
        'cfg.value("xyz_jog_speed")',
        'cfg.value("z_lift_pulses")',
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
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")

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
        "laser_addr_cache_ = {{1, 2, 3, 4, 5, 6, 7}}",
        "denso_.laser_addr[i]->setValue(laser_addr_cache_[i])",
        "denso_.bldc_speed_mv->setValue(2500)",
        "denso_.laser_present_mm[i]->setValue(350)",
        "denso_.laser_clear_mm[i]->setValue(600)",
        "denso_.z_lift_pulses->setValue(180000)",
        "setChecksFromMask(denso_.home_polarity, 0x0F)",
        'cfg.value("home_polarity_mask").toInt(0x0F)',
    ]:
        assert token in source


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
    assert 'sendDensoRpc("config", "calibrate_slot"' in (MANUAL.read_text(encoding="utf-8", errors="ignore"))


def test_hardware_config_save_uses_scalar_door_motion_fields():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        'chunk["door_upper_open_turns"]',
        'chunk["door_upper_close_turns"]',
        'chunk["door_lower_open_turns"]',
        'chunk["door_lower_close_turns"]',
        'chunk["door_upper_speed"]',
        'chunk["door_upper_decel"]',
        'chunk["door_lower_speed"]',
        'chunk["door_lower_timeout_ticks"]',
    ]:
        assert token in save_body
    assert save_body.index('chunk["door_upper_open_pulses"]') < save_body.index('pending_save_chunks_.append(chunk);', save_body.index('chunk["door_upper_open_pulses"]'))
    assert save_body.index('chunk["door_upper_close_turns"]') > save_body.index('pending_save_chunks_.append(chunk);', save_body.index('chunk["door_upper_open_pulses"]'))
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


def test_hardware_config_save_uses_full_seven_laser_arrays():
    source = HARDWARE.read_text(encoding="utf-8", errors="ignore")
    save_body = source.split("void HardwareConfigPage::saveHardwareConfig()", 1)[1].split(
        "void HardwareConfigPage::restoreHardwareDefaults()", 1
    )[0]

    for token in [
        "QJsonArray laserAddr",
        "QJsonArray laserPresent",
        "QJsonArray laserClear",
        "for (int i = 0; i < static_cast<int>(laser_addr_cache_.size()); ++i)",
        "laserAddr.append",
        "laserPresent.append",
        "laserClear.append",
        'chunk["laser_addr"] = laserAddr;',
        'chunk["laser_present_mm"] = laserPresent;',
        'chunk["laser_clear_mm"] = laserClear;',
    ]:
        assert token in save_body
    assert 'chunk["tof_cabin_end_addr"] = denso_.tof_cabin_end_addr->value();' not in save_body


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
