from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
ORCH = PKG / "agv_nav" / "nav_orchestrator_node.py"
NAV_LAUNCH = PKG / "launch" / "nav.launch.py"
FULL_LAUNCH = PKG.parents[0] / "agv_bringup" / "launch" / "agv_full.launch.py"


def test_depth_obstacle_mode_defaults_to_saved_with_simple_fallback():
    nav_launch = NAV_LAUNCH.read_text(encoding="utf-8")
    full_launch = FULL_LAUNCH.read_text(encoding="utf-8")
    orch = ORCH.read_text(encoding="utf-8")

    assert "DeclareLaunchArgument('depth_obstacle_mode', default_value='saved'" in nav_launch
    assert "default_value='saved'" in full_launch
    assert "depth_obstacle_mode_file" in orch
    assert "def _read_saved_depth_obstacle_mode" in orch
    assert "return \"simple\"" in orch
    assert '{"off", "simple", "costmap"}' in orch


def test_depth_obstacle_mode_exposes_persistent_setting_service_and_topic():
    orch = ORCH.read_text(encoding="utf-8")

    assert "from agv_msgs.srv import SetDepthObstacleMode" in orch
    assert "from std_msgs.msg import String" in orch
    assert '"depth_obstacle_mode"' in orch
    assert '"set_depth_obstacle_mode"' in orch
    assert "def _on_set_depth_obstacle_mode" in orch
    assert "def _write_depth_obstacle_mode" in orch
    assert "restart full program to take effect" in orch


def test_depth_obstacle_modes_control_costmap_and_velocity_guard():
    orch = ORCH.read_text(encoding="utf-8")

    assert "def _effective_depth_avoidance_enabled" in orch
    assert 'self.depth_obstacle_mode != "off"' in orch
    assert 'if mode == "costmap":' in orch
    assert 'depth_avoidance_enabled:="' in orch
