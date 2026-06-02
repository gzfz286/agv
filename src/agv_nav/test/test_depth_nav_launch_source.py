from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
LAUNCH = PKG / "launch" / "navigation_with_depth_avoidance.launch.py"
SETUP = PKG / "setup.py"
PARAMS = PKG / "config" / "nav2_params.yaml"
ORCH = PKG / "agv_nav" / "nav_orchestrator_node.py"
NAV_LAUNCH = PKG / "launch" / "nav.launch.py"
SPEED_TUNER = PKG / "agv_nav" / "nav_speed_tuner_node.py"


def test_depth_node_console_script_and_params_are_registered():
    setup = SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")

    assert "depth_nav_avoidance_node = agv_nav.depth_nav_avoidance_node:main" in setup
    assert "depth_nav_avoidance_node:" in params
    assert "slow_distance: 0.9" in params
    assert "depth_timeout_s: 1.0" in params


def test_tof_guard_console_script_and_params_are_registered():
    setup = SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")

    assert "tof_safety_guard_node = agv_nav.tof_safety_guard_node:main" in setup
    assert "tof_safety_guard_node:" in params
    assert "stop_distance_m: 0.45" in params
    assert "tof_timeout_s: 0.35" in params


def test_safety_velocity_arbiter_console_script_and_params_are_registered():
    setup = SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")

    assert "safety_velocity_arbiter_node = agv_nav.safety_velocity_arbiter_node:main" in setup
    assert "safety_velocity_arbiter_node:" in params
    assert "safety_timeout_s: 0.50" in params
    assert "hardware_health_timeout_s: 1.00" in params
    assert "fail_closed_on_safety_stale: true" in params
    assert "fail_closed_on_health_stale: true" in params


def test_motion_policy_console_script_and_params_are_registered():
    setup = SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")

    assert "motion_policy_node = agv_nav.motion_policy_node:main" in setup
    assert "motion_policy_node:" in params
    assert "straight_angular_z_max: 0.10" in params
    assert "medium_turn_linear_mps: 0.22" in params
    assert "sharp_turn_linear_mps: 0.12" in params
    assert 'load_mode: "empty"' in params
    assert 'zone_mode: "normal"' in params
    assert "heavy_max_linear_mps: 0.24" in params
    assert "dock_max_linear_mps: 0.08" in params


def test_navigation_launch_inserts_depth_velocity_chain():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "executable='depth_nav_avoidance_node'" in text
    assert "executable='motion_policy_node'" in text
    assert "executable='tof_safety_guard_node'" in text
    assert "executable='safety_velocity_arbiter_node'" in text
    assert "('cmd_vel', 'cmd_vel_nav')" in text
    assert "('cmd_vel', 'cmd_vel_depth_avoid')" in text
    assert "('cmd_vel', 'cmd_vel_motion_policy')" in text
    assert "('cmd_vel', 'cmd_vel_tof_guard')" in text
    assert "('cmd_vel_smoothed', 'cmd_vel')" in text


def test_velocity_smoother_consumes_safety_arbiter_output():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "('cmd_vel', 'cmd_vel_tof_guard')" in text
    assert "('cmd_vel', 'cmd_vel_safe')" in text
    assert "('cmd_vel_smoothed', 'cmd_vel')" in text


def test_depth_points_feed_local_costmap_only():
    params = PARAMS.read_text(encoding="utf-8")
    local_costmap = params[
        params.index("local_costmap:") : params.index("global_costmap:")
    ]
    global_costmap = params[
        params.index("global_costmap:") : params.index("planner_server:")
    ]

    assert "observation_sources: scan camera_points" in local_costmap
    assert "camera_points:" in local_costmap
    assert "topic: /camera/depth/points" in local_costmap
    assert 'data_type: "PointCloud2"' in local_costmap
    assert "camera_points:" not in global_costmap
    assert "/camera/depth/points" not in global_costmap


def test_orchestrator_uses_agv_nav_depth_launch():
    text = ORCH.read_text(encoding="utf-8")

    assert '_BRINGUP_PKG = "agv_nav"' in text
    assert '_BRINGUP_LAUNCH = "navigation_with_depth_avoidance.launch.py"' in text


def test_navigation_speed_tuner_is_registered_and_launched():
    setup = SETUP.read_text(encoding="utf-8")
    launch = NAV_LAUNCH.read_text(encoding="utf-8")
    tuner = SPEED_TUNER.read_text(encoding="utf-8")

    assert "nav_speed_tuner_node = agv_nav.nav_speed_tuner_node:main" in setup
    assert "executable='nav_speed_tuner_node'" in launch
    assert "SetNavSpeed" in tuner
    assert '"slow": SpeedProfile' in tuner
    assert '"standard": SpeedProfile' in tuner
    assert '"fast": SpeedProfile' in tuner
    assert '"/controller_server/set_parameters"' in tuner
    assert '"/velocity_smoother/set_parameters"' in tuner
    assert '"/zlac_wheel/set_parameters"' in tuner


def test_navigation_speed_tuner_does_not_shadow_rclpy_node_internals():
    tuner = SPEED_TUNER.read_text(encoding="utf-8")

    assert "def _set_parameters(" not in tuner
