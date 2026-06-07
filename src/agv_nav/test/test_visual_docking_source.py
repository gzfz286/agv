from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "src" / "agv_nav"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_visual_docking_node_is_registered_launched_and_default_disabled():
    setup = read(PKG / "setup.py")
    launch = read(PKG / "launch" / "nav.launch.py")
    config = read(PKG / "config" / "visual_docking.yaml")

    assert "visual_docking_node = agv_nav.visual_docking_node:main" in setup
    assert "executable='visual_docking_node'" in launch
    assert "visual_docking.yaml" in launch
    assert "enabled: false" in config


def test_visual_docking_node_exposes_enable_state_and_alignment_interfaces():
    node = read(PKG / "agv_nav" / "visual_docking_node.py")

    assert "set_visual_docking_enabled" in node
    assert "visual_docking/enabled" in node
    assert "visual_docking/status" in node
    assert "visual_docking/tag_pose" in node
    assert "visual_docking/cmd_vel" in node
    assert "cmd_vel_nav" in node
    assert "run_visual_docking_alignment" in node
    assert "std_srvs.srv import SetBool" in node
    assert "Trigger" in node
    assert "MarkerObservation" in node


def test_action_dispatcher_can_request_visual_docking_alignment_action():
    header = read(ROOT / "src/agv_task/include/agv_task/action_dispatcher.h")
    source = read(ROOT / "src/agv_task/src/action_dispatcher.cpp")

    assert '#include "std_srvs/srv/trigger.hpp"' in header
    assert "cli_visual_docking_align_" in header
    assert "startVisualDockingAlign" in header
    assert "visual_docking.align" in source
    assert '"run_visual_docking_alignment"' in source


def test_settings_page_has_visual_docking_toggle_card_and_ros_wiring():
    header = read(ROOT / "src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    settings = read(ROOT / "src/agv_ui/src/pages/SettingsPage.cpp")
    bridge_h = read(ROOT / "src/agv_ui/include/agv_ui/RosBridge.h")
    bridge_cpp = read(ROOT / "src/agv_ui/src/RosBridge.cpp")

    for symbol in [
        "buildVisualDockingCard",
        "visual_docking_label_",
        "visual_docking_toggle_btn_",
        "visual_docking_enabled_",
        "updateVisualDockingEnabled",
        "toggleVisualDocking",
    ]:
        assert symbol in header
        assert symbol in settings

    assert "RosBridge::visualDockingEnabledChanged" in settings
    assert "RosBridge::visualDockingSetResult" in settings
    assert "setVisualDockingEnabled" in bridge_h
    assert "visualDockingEnabledChanged" in bridge_h
    assert "visualDockingSetResult" in bridge_h
    assert "sub_visual_docking_enabled_" in bridge_h
    assert "cli_set_visual_docking_enabled_" in bridge_h
    assert '"visual_docking/enabled"' in bridge_cpp
    assert '"set_visual_docking_enabled"' in bridge_cpp
