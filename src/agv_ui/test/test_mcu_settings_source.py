from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_ros_bridge_exposes_generic_mcu_rpc_client():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    assert "agv_msgs/srv/mcu_rpc.hpp" in header
    assert "void requestMcuRpc(const QString& request_json);" in header
    assert "void mcuRpcResult(bool success" in header
    assert 'create_client<agv_msgs::srv::McuRpc>("mcu_rpc")' in source
    assert "void RosBridge::requestMcuRpc" in source


def test_settings_page_has_hardware_config_tab_for_lower_computer():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")
    cmake = read("src/agv_ui/CMakeLists.txt")

    assert "HardwareConfigPage" in header
    assert "hardware_page_" in header
    assert "new HardwareConfigPage(bridge_)" in source
    assert "HardwareConfigPage.cpp" in cmake
    assert "HardwareConfigPage.h" in cmake

    assert "BayHardwareEditors" in hardware_header
    assert "door_delay_ms_" in hardware_header
    assert "requestMcuRpc" in hardware_source
    assert "save_hardware" in hardware_source
    assert "left_open_angle" in hardware_source
    assert "right_close_angle" in hardware_source
    assert "motor_speed" in hardware_source
    assert "servo_speed" in hardware_source


def test_hardware_config_page_has_tof_brake_and_manual_snapshot_controls():
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")
    bridge_source = read("src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py")

    assert "tof_stop_mm_" in hardware_header
    assert "tof_distance_labels_" in hardware_header
    assert "requestTofSnapshot" in hardware_header
    assert "updateTofDistanceLabels" in hardware_header
    assert "TOF brake distance mm" in hardware_source
    assert "Read TOF distance" in hardware_source
    assert '"tof_stop_mm"' in hardware_source
    assert '"device":"tof","op":"snapshot"' in hardware_source
    assert 'pending_rpc_action_ = "tof_snapshot"' in hardware_source
    assert '"tof_snapshot"' in hardware_source
    assert '"fl"' in hardware_source
    assert '"fr"' in hardware_source
    assert '"rl"' in hardware_source
    assert '"rr"' in hardware_source
    assert '"set_tof"' in bridge_source
    assert '"tof_stop_mm"' in bridge_source


def test_hardware_config_page_shows_servo_current_angle_source():
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "left_servo_angle" in hardware_header
    assert "right_servo_angle" in hardware_header
    assert "requestServoAngle" in hardware_header
    assert "setServoAngleLabel" in hardware_header
    assert '"device":"servo","op":"diag"' in hardware_source
    assert 'pending_rpc_action_ = QString("servo_diag:%1:%2")' in hardware_source
    assert 'pending_rpc_action_.startsWith("servo_diag:")' in hardware_source
    assert 'obj.value("source").toString("cache")' in hardware_source
    assert "pos * 360.0 / 4095.0" in hardware_source
    assert "REAL" in hardware_source
    assert "CACHE" in hardware_source


def test_hardware_config_page_can_calibrate_servo_close_midpoint():
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "requestServoCalibrateMid" in hardware_header
    assert "Cal L" in hardware_source
    assert "Cal R" in hardware_source
    assert "ConfirmDialog::ask" in hardware_source
    assert '"device":"servo","op":"calibrate_mid"' in hardware_source
    assert 'pending_rpc_action_ = QString("servo_calib:%1:%2")' in hardware_source
    assert 'pending_rpc_action_.startsWith("servo_calib:")' in hardware_source
    assert "setServoAngleLabel(bay_index, left, 2048, QString::fromUtf8(\"cache\"))" in hardware_source


def test_hardware_config_page_can_one_click_calibrate_all_servo_close_midpoints():
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "requestServoCalibrateAllMid" in hardware_header
    assert "一键标定180" in hardware_source
    assert "请先手动关好所有仓门" in hardware_source
    assert '"device":"servo","op":"calibrate_all_mid"' in hardware_source
    assert 'pending_rpc_action_ = "servo_calib_all"' in hardware_source
    assert 'pending_rpc_action_ == "servo_calib_all"' in hardware_source
    assert "for (int index = 0; index < 4; ++index)" in hardware_source
    assert "setServoAngleLabel(index, true, 2048, QString::fromUtf8(\"cache\"))" in hardware_source
    assert "setServoAngleLabel(index, false, 2048, QString::fromUtf8(\"cache\"))" in hardware_source


def test_hardware_config_page_shows_all_four_bays_in_scrollable_two_column_grid():
    hardware_header = read("src/agv_ui/include/agv_ui/pages/HardwareConfigPage.h")
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "QWidget* makeBayPage" not in hardware_header
    assert "#include <QScrollArea>" in hardware_source
    assert "#include <QTabWidget>" not in hardware_source
    assert "#include <QTabBar>" not in hardware_source
    assert "auto* pageSelector" not in hardware_source
    assert "auto* tabs" not in hardware_source
    assert "auto* commonPanel" not in hardware_source
    assert "auto* scroll = new QScrollArea;" in hardware_source
    assert "scroll->setWidgetResizable(true);" in hardware_source
    assert "scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);" in hardware_source
    assert "auto* compactGrid = new QGridLayout;" in hardware_source
    assert "outer->addLayout(compactGrid);" in hardware_source
    assert "auto* bayGrid = new QGridLayout;" in hardware_source
    assert "outer->addLayout(bayGrid);" in hardware_source
    assert "for (int index = 0; index < 4; ++index)" in hardware_source
    assert "bayGrid->addWidget(makeBayCard(index), index / 2, index % 2);" in hardware_source
    assert "field / 2" in hardware_source


def test_hardware_config_page_uses_compact_bottom_buttons_for_four_bay_view():
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "btnReadTof->setMinimumHeight(44);" in hardware_source
    assert "btnRead->setMinimumHeight(46);" in hardware_source
    assert "btnSave->setMinimumHeight(46);" in hardware_source
    assert "btnDefaults->setMinimumHeight(46);" in hardware_source
    assert "btnReset->setMinimumHeight(46);" in hardware_source
    assert "auto* buttons = new QHBoxLayout;" in hardware_source
    assert "buttons->addWidget(btnRead, 1);" in hardware_source
    assert "buttons->addWidget(btnSave, 1);" in hardware_source
    assert "buttons->addWidget(btnDefaults, 1);" in hardware_source
    assert "buttons->addWidget(btnReset, 1);" in hardware_source
    assert "cardRoot->addLayout(buttons);" in hardware_source
    assert "card->setMinimumHeight(0);" in hardware_source
    assert "card->setMaximumHeight(340);" in hardware_source


def test_hardware_config_action_times_are_displayed_as_ms_but_saved_as_10ms_ticks():
    hardware_source = read("src/agv_ui/src/pages/HardwareConfigPage.cpp")

    assert "constexpr int kDensoTickMs = 10;" in hardware_source
    assert "int ticksFromMs(int ms)" in hardware_source
    assert "int msFromTicks(int ticks)" in hardware_source
    assert "spin->setRange(kDensoTickMs, kDensoMaxTicks * kDensoTickMs);" in hardware_source
    generic_spin_body = hardware_source.split("auto addSpinRow", 1)[1].split("addSpinRow(0, 0", 1)[0]
    action_time_body = hardware_source.split("auto addActionTimeSpinRow", 1)[1].split(
        "auto* polarityGrid", 1)[0]
    assert "configureActionTimeSpin(spin);" not in generic_spin_body
    assert "configureActionTimeSpin(spin);" in action_time_body
    assert "ticksFromMs(denso_.conveyor_to_platform_timeout_ticks->value())" in hardware_source
    assert "ticksFromMs(denso_.platform_to_slot_timeout_ticks->value())" in hardware_source
    assert "ticksFromMs(denso_.slot_to_platform_timeout_ticks->value())" in hardware_source
    assert "ticksFromMs(denso_.platform_to_conveyor_timeout_ticks->value())" in hardware_source
    assert "ticksFromMs(denso_.electric_latch_action_ticks->value())" in hardware_source
    assert "msFromTicks(cfg.value(\"electric_latch_action_ticks\").toInt(1000))" in hardware_source
    assert "spin->setSingleStep(1000);" in hardware_source


def test_agv_msgs_registers_generic_mcu_rpc_service():
    cmake = read("src/agv_msgs/CMakeLists.txt")
    srv = read("src/agv_msgs/srv/McuRpc.srv")

    assert "srv/McuRpc.srv" in cmake
    assert "string request_json" in srv
    assert "string response_json" in srv
