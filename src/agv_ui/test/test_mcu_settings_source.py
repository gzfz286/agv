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


def test_settings_page_exposes_denso_cabin_hardware_config_form():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert "DensoCabinEditors" in header
    assert "rs485_drive_uart" in header
    assert "电装箱体配置" in source
    assert "requestMcuRpc" in source
    assert '"device"] = "config"' in source
    assert '"op"] = "set"' in source
    assert "door_upper_addr" in source
    assert "door_lower_addr" in source
    assert "bldc_speed_mv" in source
    assert "home_polarity_mask" in source
    assert "roller_dir_invert_mask" in source
    assert 'addSpinRow(0, 0, "RS485_1", denso_.rs485_drive_uart, 1, 5, 1)' in source
    assert 'addSpinRow(0, 1, "RS485_2", denso_.rs485_tof_uart, 1, 5, 2)' in source


def test_settings_page_exposes_denso_tof_config_and_manual_snapshot():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert "tof_cabin_end_addr" in header
    assert "tof_distance_labels_" in header
    assert "requestTofSnapshot" in header
    assert "updateTofDistanceLabels" in header
    assert "tof_present_mm" in source
    assert "tof_full_mm" in source
    assert "tof_clear_mm" in source
    assert 'sendDensoRpc("sensor", "tof_read", id)' in source
    assert 'beginMcuRpcAction("tof_snapshot")' in source
    assert '"tof_snapshot"' in source
    assert '"distance_mm"' in source
    assert '"tof_mm"' in source
