from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_settings_page_has_dock_alignment_mode_card():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    for token in (
        "buildDockAlignmentModeCard",
        "updateDockAlignmentMode",
        "setDockAlignmentMode",
        "onDockAlignmentModeSetResult",
        "dock_alignment_mode_label_",
        "dock_alignment_laser_btn_",
        "dock_alignment_reflector_btn_",
        "dock_alignment_hybrid_btn_",
        "dock_alignment_mode_",
    ):
        assert token in header

    assert "buildDockAlignmentModeCard" in source
    assert "RosBridge::dockAlignmentModeChanged" in source
    assert "RosBridge::dockAlignmentModeSetResult" in source
    assert 'setDockAlignmentMode("laser_range")' in source
    assert 'setDockAlignmentMode("reflector")' in source
    assert 'setDockAlignmentMode("hybrid")' in source
    assert "对接模式" in source
    assert "激光测距" in source
    assert "反光板" in source
    assert "测距 + 反光" in source


def test_ros_bridge_wires_dock_alignment_mode_service_and_state_topic():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    for token in (
        "setDockAlignmentMode",
        "dockAlignmentModeChanged",
        "dockAlignmentModeSetResult",
        "cli_set_dock_alignment_mode_",
        "sub_dock_alignment_mode_",
    ):
        assert token in header

    assert '#include "agv_msgs/srv/set_dock_alignment_mode.hpp"' in source
    assert '"dock_alignment/mode"' in source
    assert '"set_dock_alignment_mode"' in source
    assert "emit dockAlignmentModeChanged" in source
    assert "emit dockAlignmentModeSetResult" in source
