from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_settings_page_has_phone_remote_enable_card():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    for token in (
        "buildPhoneRemoteCard",
        "updatePhoneRemoteEnabled",
        "togglePhoneRemote",
        "onPhoneRemoteSetResult",
        "phone_remote_label_",
        "phone_remote_toggle_btn_",
        "phone_remote_enabled_",
    ):
        assert token in header

    assert "buildPhoneRemoteCard" in source
    assert "RosBridge::phoneRemoteEnabledChanged" in source
    assert "RosBridge::phoneRemoteSetResult" in source
    assert "bridge_->setPhoneRemoteEnabled(!phone_remote_enabled_)" in source
    assert "手机 WiFi 遥控" in source
    assert "http://" in source


def test_ros_bridge_wires_phone_remote_set_bool_service_and_state_topic():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    for token in (
        "setPhoneRemoteEnabled",
        "phoneRemoteEnabledChanged",
        "phoneRemoteSetResult",
        "cli_set_phone_remote_enabled_",
        "sub_phone_remote_enabled_",
    ):
        assert token in header

    assert '"phone_remote/enabled"' in source
    assert '"set_phone_remote_enabled"' in source
    assert "emit phoneRemoteEnabledChanged" in source
    assert "emit phoneRemoteSetResult" in source
