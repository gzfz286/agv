from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "src" / "agv_nav"
SOURCE = PKG / "agv_nav" / "nav_diagnostics_node.py"
SETUP = PKG / "setup.py"
LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "nav_diagnostics.yaml"
PACKAGE = PKG / "package.xml"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_diagnostics_node_is_installed_and_launched():
    setup = _text(SETUP)
    launch = _text(LAUNCH)

    assert "nav_diagnostics_node = agv_nav.nav_diagnostics_node:main" in setup
    assert "executable='nav_diagnostics_node'" in launch
    assert "name='nav_diagnostics'" in launch
    assert "nav_diagnostics.yaml" in launch


def test_diagnostics_config_contains_industrial_thresholds():
    config = _text(CONFIG)

    required = [
        "debug_enabled: false",
        'mode_file: "/home/ok/agv_ws/config/diagnostics_mode.json"',
        "baseline_hz: 1.0",
        "navigation_hz: 10.0",
        "rotate_loop_min_duration_s: 5.0",
        "cmd_odom_mismatch_duration_s: 2.0",
        "localization_jump_translation_m: 0.20",
        "localization_jump_yaw_deg: 8.0",
        "tf_dropout_s: 0.5",
        "replan_storm_count: 5",
        "max_sessions: 20",
        "max_total_mb: 200",
    ]
    for item in required:
        assert item in config


def test_diagnostics_source_records_required_topics_and_flags():
    source = _text(SOURCE)

    topics = [
        "/goal_pose",
        "/plan",
        "/cmd_vel_nav",
        "/cmd_vel_depth_avoid",
        "/cmd_vel_motion_policy",
        "/cmd_vel_tof_guard",
        "/cmd_vel_safe",
        "/cmd_vel",
        "/depth_nav_avoidance/status",
        "/motion_policy/status",
        "/tof_safety_guard/status",
        "/safety_velocity_arbiter/status",
        "/odom",
        "/odom/wheel",
        "/imu/data",
        "/navigate_to_pose/_action/status",
        "/diagnostics_zlac",
        "/local_costmap/costmap_raw",
        "/global_costmap/costmap_raw",
    ]
    for topic in topics:
        assert topic in source

    flags = [
        "ROTATE_LOOP",
        "CMD_ODOM_MISMATCH",
        "ODOM_IMU_YAW_MISMATCH",
        "LOCALIZATION_JUMP",
        "TF_DROPOUT",
        "REPLAN_STORM",
        "DUPLICATE_NODE",
        "DUPLICATE_TF_STATIC",
        "COSTMAP_BLOCKED",
        "ANGULAR_SIGN_FLIP_STORM",
        "CMD_ODOM_ANGULAR_SIGN_MISMATCH",
        "CMD_IMU_ANGULAR_SIGN_MISMATCH",
    ]
    for flag in flags:
        assert flag in source


def test_diagnostics_source_records_velocity_chain_and_wheel_targets():
    source = _text(SOURCE)

    required = [
        "cmd_vel_depth_avoid",
        "cmd_vel_tof_guard",
        "depth_nav_status",
        "motion_policy_status",
        "tof_safety_status",
        "safety_arbiter_status",
        "velocity_chain",
        "angular_diagnostics",
        "cmd_nav_to_cmd_sign_changed",
        "cmd_to_odom_sign_mismatch",
        "cmd_to_imu_sign_mismatch",
        "cmd_vel_nav_flip_count",
        "cmd_vel_flip_count",
        "target_left_mps",
        "target_right_mps",
        "target_left_rpm",
        "target_right_rpm",
        "clamped_left",
        "clamped_right",
        "_diagnostic_array_dict",
        "_json_status_dict",
    ]
    for item in required:
        assert item in source


def test_diagnostics_source_handles_ros_byte_level_fields():
    source = _text(SOURCE)

    assert "def _ros_int" in source
    assert "int.from_bytes" in source
    assert '"level": self._ros_int(status.level)' in source


def test_diagnostics_defaults_to_production_and_switches_debug_collection():
    source = _text(SOURCE)

    assert "from std_srvs.srv import SetBool" in source
    assert "from std_msgs.msg import String" in source
    assert '"set_diagnostics_debug"' in source
    assert '"nav_diagnostics/mode"' in source
    assert "create_service(SetBool" in source
    assert "create_publisher(String" in source
    assert "def _start_debug_diagnostics" in source
    assert "def _stop_debug_diagnostics" in source
    assert "def _persist_mode" in source
    assert "def _load_persisted_mode" in source
    assert "if self.debug_enabled:" in source
    assert "self._start_debug_diagnostics()" in source
    assert "self._stop_debug_diagnostics()" in source


def test_diagnostics_source_writes_jsonl_and_latest_summary():
    source = _text(SOURCE)

    assert "nav_diag_" in source
    assert ".jsonl" in source
    assert "latest_nav_summary.txt" in source
    assert "json.dumps" in source
    assert "write_summary" in source


def test_diagnostics_costmap_uses_matching_pose_frames():
    source = _text(SOURCE)

    assert '"local_robot_cost": self._robot_cost(self.local_costmap, pose_odom)' in source
    assert '"global_robot_cost": self._robot_cost(self.global_costmap, pose_map)' in source


def test_diagnostics_tracks_each_goal_as_a_separate_session():
    source = _text(SOURCE)

    assert "self.goal_id" in source
    assert "self.goal_started_t" in source
    assert "self.goal_flag_counts" in source
    assert "self.goal_start_distance_m" in source
    assert "self.goal_min_distance_m" in source
    assert 'sample["goal_id"]' in source
    assert "goal_elapsed_s" in source
    assert "goal_progress_m" in source
    assert "goal_flag_counts" in source
    assert 'self.create_subscription(PoseStamped, "/goal_pose", self._on_goal, latched)' in source


def test_replan_storm_requires_abnormally_high_plan_rate():
    source = _text(SOURCE)
    config = _text(CONFIG)

    assert "replan_storm_min_hz: 3.0" in config
    assert '"replan_storm_min_hz": 3.0' in source
    assert "replan_rate_hz" in source
    assert "replan_rate_hz >= float(self.replan_storm_min_hz)" in source


def test_localization_jump_flag_is_not_sticky():
    source = _text(SOURCE)

    assert '_clear_flag("LOCALIZATION_JUMP")' in source


def test_diagnostics_node_is_read_only():
    source = _text(SOURCE)
    forbidden = [
        "create_client",
        "call_async",
        "send_goal",
    ]
    for token in forbidden:
        assert token not in source


def test_package_declares_runtime_dependencies():
    package = _text(PACKAGE)
    for dep in ["action_msgs", "sensor_msgs", "diagnostic_msgs", "tf2_ros", "std_msgs"]:
        assert f"<exec_depend>{dep}</exec_depend>" in package
