from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
LAUNCH = PKG / "launch" / "navigation_with_depth_avoidance.launch.py"
SETUP = PKG / "setup.py"
PARAMS = PKG / "config" / "nav2_params.yaml"
ORCH = PKG / "agv_nav" / "nav_orchestrator_node.py"


def test_depth_node_console_script_and_params_are_registered():
    setup = SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")

    assert "depth_nav_avoidance_node = agv_nav.depth_nav_avoidance_node:main" in setup
    assert "depth_nav_avoidance_node:" in params
    assert "slow_distance: 0.9" in params
    assert "depth_timeout_s: 1.0" in params


def test_navigation_launch_inserts_depth_velocity_chain():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "executable='depth_nav_avoidance_node'" in text
    assert "('cmd_vel', 'cmd_vel_nav')" in text
    assert "('cmd_vel', 'cmd_vel_depth_avoid')" in text
    assert "('cmd_vel_smoothed', 'cmd_vel')" in text


def test_depth_not_connected_to_costmaps():
    params = PARAMS.read_text(encoding="utf-8")

    assert "observation_sources: scan" in params
    assert "camera_obstacles" not in params
    assert "/camera/depth/points" not in params


def test_orchestrator_uses_agv_nav_depth_launch():
    text = ORCH.read_text(encoding="utf-8")

    assert '_BRINGUP_PKG = "agv_nav"' in text
    assert '_BRINGUP_LAUNCH = "navigation_with_depth_avoidance.launch.py"' in text
