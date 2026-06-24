from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
START_SCRIPT = ROOT / "scripts" / "start_agv_full_saved_mode.sh"
RESTART_SCRIPT = ROOT / "scripts" / "restart_agv_full_saved_mode.sh"


def test_full_saved_mode_autoloads_active_static_map():
    text = START_SCRIPT.read_text(encoding="utf-8")

    assert "autoload_active_map" in text
    assert "/home/ok/agv_ws/maps/.active_static_map" in text
    assert "ros2 service call /load_map agv_msgs/srv/LoadMap" in text
    assert "force_reload: false" in text
    assert "ros2 service type /load_map" not in text
    assert "ros2 run tf2_ros tf2_echo map base_link" in text
    assert "active map TF ready" in text
    assert "active map TF not ready after load request" in text
    assert "load_attempts" not in text
    assert "autoload_active_map &" in text
    assert text.index("autoload_active_map &") < text.index("exec ros2 launch")
    assert "use_real_tof:=true" in text
    assert "use_real_imu:=true" in text
    assert "use_real_mcu:=false" in text
    assert "use_real_camera:=false" in text
    assert "tof_safety_enabled:=true" in text
    assert "tof_safety_enabled:=false" not in text


def test_restart_cleans_up_all_full_stack_and_nav2_nodes():
    text = RESTART_SCRIPT.read_text(encoding="utf-8")

    required_patterns = [
        "nav_diagnostics_node",
        "ros2 launch agv_nav navigation_with_depth_avoidance.launch.py",
        "nav2_map_server/map_server",
        "nav2_map_server/costmap_filter_info_server",
        "nav2_controller/controller_server",
        "nav2_planner/planner_server",
        "nav2_behaviors/behavior_server",
        "nav2_bt_navigator/bt_navigator",
        "nav2_waypoint_follower/waypoint_follower",
        "nav2_velocity_smoother/velocity_smoother",
        "nav2_lifecycle_manager/lifecycle_manager",
        "smoother_server",
        "slam_toolbox",
        "depth_nav_avoidance_node",
        "tof_safety_guard_node",
        "tof_modbus_node",
        "motion_policy_node",
        "safety_velocity_arbiter_node",
        "stub_imu",
        "stub_mcu",
        "stub_wheel",
        "stub_lidar",
    ]

    for pattern in required_patterns:
        assert pattern in text
