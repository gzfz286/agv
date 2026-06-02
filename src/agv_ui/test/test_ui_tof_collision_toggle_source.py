from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_settings_page_has_chassis_tof_collision_toggle():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    for token in (
        "buildTofCollisionCard",
        "updateTofCollisionEnabled",
        "toggleTofCollision",
        "onTofCollisionSetResult",
        "tof_collision_label_",
        "tof_collision_toggle_btn_",
        "tof_collision_enabled_",
    ):
        assert token in header

    assert "buildTofCollisionCard" in source
    assert "RosBridge::tofCollisionEnabledChanged" in source
    assert "RosBridge::tofCollisionSetResult" in source
    assert "bridge_->setTofCollisionEnabled(!tof_collision_enabled_)" in source
    assert "底盘 TOF 防撞" in source


def test_ros_bridge_wires_tof_collision_set_bool_service_and_state_topic():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    for token in (
        "std_msgs/msg/bool.hpp",
        "setTofCollisionEnabled",
        "tofCollisionEnabledChanged",
        "tofCollisionSetResult",
        "cli_set_tof_collision_enabled_",
        "sub_tof_collision_enabled_",
    ):
        assert token in header

    assert '"tof_collision_enabled"' in source
    assert '"set_tof_collision_enabled"' in source
    assert "create_subscription<std_msgs::msg::Bool>" in source
    assert "create_client<std_srvs::srv::SetBool>" in source
    assert "emit tofCollisionEnabledChanged" in source
    assert "emit tofCollisionSetResult" in source
