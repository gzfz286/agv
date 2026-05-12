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
        "/cmd_vel",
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
    ]
    for flag in flags:
        assert flag in source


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


def test_localization_jump_flag_is_not_sticky():
    source = _text(SOURCE)

    assert '_clear_flag("LOCALIZATION_JUMP")' in source


def test_diagnostics_node_is_read_only():
    source = _text(SOURCE)
    forbidden = [
        "create_publisher",
        "create_client",
        "call_async",
        "send_goal",
        "publish(",
    ]
    for token in forbidden:
        assert token not in source


def test_package_declares_runtime_dependencies():
    package = _text(PACKAGE)
    for dep in ["action_msgs", "sensor_msgs", "diagnostic_msgs", "tf2_ros"]:
        assert f"<exec_depend>{dep}</exec_depend>" in package
