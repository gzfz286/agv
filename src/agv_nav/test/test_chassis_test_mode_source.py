from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AGV_NAV = ROOT / "agv_nav"
AGV_BRINGUP = ROOT / "agv_bringup"


def test_chassis_test_launch_disables_real_cabin_and_collision_inputs():
    text = (AGV_BRINGUP / "launch" / "chassis_test.launch.py").read_text(
        encoding="utf-8"
    )

    assert "'use_real_wheel': 'true'" in text
    assert "'use_real_lidar': 'true'" in text
    assert "'use_real_imu': 'true'" in text
    assert "'use_real_mcu': 'false'" in text
    assert "'use_real_camera': 'false'" in text
    assert "'headless': 'true'" in text
    assert "'realtime_priority': 'false'" in text
    assert "'depth_avoidance_enabled': 'false'" in text
    assert "'tof_safety_enabled': 'false'" in text
    assert "'safety_fail_closed_on_safety_stale': 'false'" in text
    assert "'safety_fail_closed_on_health_stale': 'false'" in text


def test_chassis_test_hardware_health_does_not_require_mcu():
    text = (AGV_NAV / "config" / "hardware_health_chassis_test.yaml").read_text(
        encoding="utf-8"
    )

    assert "wheel_required: true" in text
    assert "imu_required: true" in text
    assert "lidar_required: true" in text
    assert "mcu_required: false" in text


def test_nav_launch_exposes_chassis_test_parameter_files_and_flags():
    text = (AGV_NAV / "launch" / "nav.launch.py").read_text(encoding="utf-8")

    assert "DeclareLaunchArgument('nav2_params_file'" in text
    assert "DeclareLaunchArgument('depth_obstacle_mode', default_value='saved'" in text
    assert "'nav2_camera_costmap_params_file'" in text
    assert "DeclareLaunchArgument('realtime_priority'" in text
    assert "'hardware_health_params_file'" in text
    assert "depth_avoidance_enabled" in text
    assert "tof_safety_enabled" in text
    assert "safety_fail_closed_on_safety_stale" in text
    assert "safety_fail_closed_on_health_stale" in text
    assert "'nav2_params_file': nav2_params_file" in text
    assert "'depth_obstacle_mode': depth_obstacle_mode" in text
    assert "'nav2_camera_costmap_params_file': nav2_camera_costmap_params_file" in text
    assert "'realtime_priority': ParameterValue(" in text
    assert "parameters=[hardware_health_params]" in text


def test_agv_full_forwards_realtime_priority_to_nav_launch():
    text = (AGV_BRINGUP / "launch" / "agv_full.launch.py").read_text(
        encoding="utf-8"
    )

    nav_include = text.split("FindPackageShare('agv_nav'), 'launch', 'nav.launch.py'")[
        1
    ]
    assert "'realtime_priority': realtime_priority" in nav_include
    assert "'depth_obstacle_mode': depth_obstacle_mode" in nav_include
    assert "'nav2_camera_costmap_params_file': nav2_camera_costmap_params_file" in nav_include


def test_agv_full_disables_stub_mcu_battery_when_real_wheel_is_active():
    text = (AGV_BRINGUP / "launch" / "agv_full.launch.py").read_text(
        encoding="utf-8"
    )

    assert "stub_mcu_publish_battery" in text
    assert "ParameterValue" in text
    assert "False if '" in text
    assert "real_wheel_eff" in text
    assert "'publish_battery_state': stub_mcu_publish_battery" in text


def test_agv_full_keeps_mcu_bridge_out_of_tof_safety_chain():
    text = (AGV_BRINGUP / "launch" / "agv_full.launch.py").read_text(
        encoding="utf-8"
    )

    mcu_include = text.split(
        "FindPackageShare('agv_mcu_bridge'), 'launch', 'mcu_bridge.launch.py'"
    )[1]
    mcu_include = mcu_include.split("condition=IfCondition(real_mcu_eff)", 1)[0]

    tof_include = text.split(
        "FindPackageShare('agv_tof_hllas'), 'launch', 'hllas_tof.launch.py'"
    )[1]
    tof_include = tof_include.split("condition=IfCondition(real_tof_eff)", 1)[0]

    assert "'tof_collision_enabled': tof_safety_enabled" not in mcu_include
    assert "'tof_collision_enabled': tof_safety_enabled" in tof_include


def test_nav2_launch_can_override_safety_nodes_from_launch_arguments():
    text = (
        AGV_NAV / "launch" / "navigation_with_depth_avoidance.launch.py"
    ).read_text(encoding="utf-8")

    assert "DeclareLaunchArgument('realtime_priority'" in text
    assert "PythonExpression" in text
    assert "nav_control_prefix = PythonExpression" in text
    assert "DeclareLaunchArgument('depth_avoidance_enabled'" in text
    assert "DeclareLaunchArgument('tof_safety_enabled'" in text
    assert "DeclareLaunchArgument('tof_fail_closed_on_stale'" in text
    assert "'safety_fail_closed_on_safety_stale'" in text
    assert "'safety_fail_closed_on_health_stale'" in text
    assert "{'enabled': depth_avoidance_enabled_param}" in text
    assert "'enabled': tof_safety_enabled_param" in text
    assert "'fail_closed_on_stale': tof_fail_closed_on_stale_param" in text
    assert "'fail_closed_on_safety_stale': safety_fail_closed_on_safety_stale_param" in text
    assert "'fail_closed_on_health_stale': safety_fail_closed_on_health_stale_param" in text
    assert "prefix=nav_control_prefix" in text
    assert "prefix=NAV_CONTROL_PRIORITY_PREFIX" not in text


def test_nav_orchestrator_forwards_chassis_test_nav2_flags():
    text = (AGV_NAV / "agv_nav" / "nav_orchestrator_node.py").read_text(
        encoding="utf-8"
    )

    assert 'self.declare_parameter("realtime_priority", True)' in text
    assert 'self.declare_parameter("depth_obstacle_mode", "saved")' in text
    assert '"nav2_camera_costmap_params_file"' in text
    assert 'self.declare_parameter("depth_avoidance_enabled", True)' in text
    assert 'self.declare_parameter("tof_safety_enabled", True)' in text
    assert 'self.declare_parameter("tof_fail_closed_on_stale", True)' in text
    assert 'self.declare_parameter("safety_fail_closed_on_safety_stale", True)' in text
    assert 'self.declare_parameter("safety_fail_closed_on_health_stale", True)' in text
    assert "realtime_priority:=" in text
    assert "depth_avoidance_enabled:=" in text
    assert "tof_safety_enabled:=" in text
    assert "tof_fail_closed_on_stale:=" in text
    assert "safety_fail_closed_on_safety_stale:=" in text
    assert "safety_fail_closed_on_health_stale:=" in text
