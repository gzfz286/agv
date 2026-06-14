from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
LAUNCH = PKG / "launch" / "navigation_with_depth_avoidance.launch.py"
SETUP = PKG / "setup.py"
PARAMS = PKG / "config" / "nav2_params.yaml"
CAMERA_COSTMAP_PARAMS = PKG / "config" / "nav2_params_camera_costmap.yaml"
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
    assert "safety_timeout_s: 1.50" in params
    assert "hardware_health_timeout_s: 1.50" in params
    assert "fail_closed_on_safety_stale: true" in params
    assert "fail_closed_on_health_stale: true" in params


def test_safety_arbiter_timeout_covers_default_mcu_safety_rate():
    params = PARAMS.read_text(encoding="utf-8")

    assert "status_publish_rate_hz\", 1.0" in (
        PKG.parents[0]
        / "agv_mcu_bridge"
        / "agv_mcu_bridge"
        / "mcu_bridge_node.py"
    ).read_text(encoding="utf-8")
    assert "safety_timeout_s: 1.50" in params
    assert "hardware_health_timeout_s: 1.50" in params


def test_safety_stale_launch_overrides_apply_to_arbiter():
    text = LAUNCH.read_text(encoding="utf-8")
    motion_block = text[
        text.index("executable='motion_policy_node'") : text.index(
            "executable='safety_velocity_arbiter_node'"
        )
    ]
    arbiter_block = text[
        text.index("executable='safety_velocity_arbiter_node'") : text.index(
            "executable='controller_server'"
        )
    ]

    assert "safety_fail_closed_on_safety_stale_param" not in motion_block
    assert "safety_fail_closed_on_health_stale_param" not in motion_block
    assert "'fail_closed_on_safety_stale': safety_fail_closed_on_safety_stale_param" in arbiter_block
    assert "'fail_closed_on_health_stale': safety_fail_closed_on_health_stale_param" in arbiter_block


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


def test_depth_points_are_staged_but_not_enabled_in_local_costmap():
    params = PARAMS.read_text(encoding="utf-8")
    local_costmap = params[
        params.index("local_costmap:") : params.index("global_costmap:")
    ]
    global_costmap = params[
        params.index("global_costmap:") : params.index("planner_server:")
    ]

    assert "observation_sources: scan\n" in local_costmap
    assert "observation_sources: scan camera_points" not in local_costmap
    assert "camera_points:" in local_costmap
    assert "topic: /camera/depth/points" in local_costmap
    assert 'data_type: "PointCloud2"' in local_costmap
    assert "camera_points:" not in global_costmap
    assert "/camera/depth/points" not in global_costmap


def test_camera_costmap_params_enable_depth_points_only_in_local_costmap():
    params = CAMERA_COSTMAP_PARAMS.read_text(encoding="utf-8")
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
    assert "observation_sources: scan\n" in global_costmap
    assert "camera_points:" not in global_costmap
    assert "/camera/depth/points" not in global_costmap


def test_depth_obstacle_mode_selects_simple_or_local_costmap_params():
    launch = NAV_LAUNCH.read_text(encoding="utf-8")
    orch = ORCH.read_text(encoding="utf-8")

    assert "DeclareLaunchArgument('depth_obstacle_mode', default_value='saved'" in launch
    assert "'nav2_camera_costmap_params_file'" in launch
    assert "'depth_obstacle_mode': depth_obstacle_mode" in launch
    assert "'nav2_camera_costmap_params_file': nav2_camera_costmap_params_file" in launch
    assert 'self.declare_parameter("depth_obstacle_mode", "saved")' in orch
    assert '"nav2_camera_costmap_params_file"' in orch
    assert "def _select_nav2_params_file" in orch
    assert 'mode == "costmap"' in orch
    assert "requires full program restart" in orch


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
