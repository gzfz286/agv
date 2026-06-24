from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_settings_page_has_depth_obstacle_mode_card_with_restart_prompt():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    for token in (
        "buildDepthObstacleModeCard",
        "updateDepthObstacleMode",
        "setDepthObstacleMode",
        "onDepthObstacleModeSetResult",
        "depth_obstacle_mode_label_",
        "depth_obstacle_off_btn_",
        "depth_obstacle_simple_btn_",
        "depth_obstacle_costmap_btn_",
        "depth_obstacle_mode_",
    ):
        assert token in header

    assert "buildDepthObstacleModeCard" in source
    assert "RosBridge::depthObstacleModeChanged" in source
    assert "RosBridge::depthObstacleModeSetResult" in source
    assert 'setDepthObstacleMode("off")' in source
    assert 'setDepthObstacleMode("simple")' in source
    assert 'setDepthObstacleMode("costmap")' in source
    assert "重启整个程序" in source
    assert "关闭相机避障" in source
    assert "速度避障" in source
    assert "Local Costmap" in source


def test_depth_obstacle_mode_success_dialog_can_restart_full_program():
    header = read("src/agv_ui/include/agv_ui/pages/SettingsPage.h")
    source = read("src/agv_ui/src/pages/SettingsPage.cpp")
    body = source[
        source.index("void SettingsPage::onDepthObstacleModeSetResult") :
        source.index("void SettingsPage::updateDiagnosticsMode")
    ]

    assert "void showDepthObstacleRestartDialog();" in header
    assert "void restartFullProgram();" in header
    assert "#include <QMessageBox>" in source
    assert "#include <QProcess>" in source
    assert "重启系统" in source
    assert "restart_agv_full_saved_mode.sh" in source
    assert "QProcess::startDetached" in source
    assert "showDepthObstacleRestartDialog();" in body
    assert "if (!success)" in body


def test_ros_bridge_wires_depth_obstacle_mode_topic_and_service():
    header = read("src/agv_ui/include/agv_ui/RosBridge.h")
    source = read("src/agv_ui/src/RosBridge.cpp")

    for token in (
        "agv_msgs/srv/set_depth_obstacle_mode.hpp",
        "setDepthObstacleMode",
        "depthObstacleModeChanged",
        "depthObstacleModeSetResult",
        "sub_depth_obstacle_mode_",
        "cli_set_depth_obstacle_mode_",
    ):
        assert token in header

    assert '#include "agv_msgs/srv/set_depth_obstacle_mode.hpp"' in source
    assert '"depth_obstacle_mode"' in source
    assert '"set_depth_obstacle_mode"' in source
    assert "create_subscription<std_msgs::msg::String>" in source
    assert "create_client<agv_msgs::srv::SetDepthObstacleMode>" in source
    assert "emit depthObstacleModeChanged" in source
    assert "emit depthObstacleModeSetResult" in source
