from pathlib import Path
import re


ROOT = Path(__file__).parents[1]
MERGER_CONFIG = ROOT / "config" / "scan_merger.yaml"
DUAL_LAUNCH = ROOT / "launch" / "s3_dual.launch.py"


def _yaml_value(path: Path, name: str) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(name)}:\s*([^\s#]+)", text, re.MULTILINE)
    assert match is not None, f"{name} missing from {path}"
    return match.group(1)


def _launch_default(name: str) -> str:
    text = DUAL_LAUNCH.read_text(encoding="utf-8")
    pattern = (
        rf"DeclareLaunchArgument\('{re.escape(name)}',\s+"
        r"default_value=(?:'([^']+)'|str\(math\.pi\))"
    )
    match = re.search(pattern, text)
    assert match is not None, f"{name} default missing from {DUAL_LAUNCH}"
    return match.group(1) if match.group(1) is not None else "3.141592653589793"


def test_merged_scan_range_matches_slam_indoor_mapping_limits():
    assert float(_yaml_value(MERGER_CONFIG, "output_range_min")) >= 0.20
    assert float(_yaml_value(MERGER_CONFIG, "output_range_max")) <= 12.0


def test_merged_scan_self_filter_covers_navigation_footprint():
    assert float(_yaml_value(MERGER_CONFIG, "self_filter_min_x")) <= -0.35
    assert float(_yaml_value(MERGER_CONFIG, "self_filter_max_x")) >= 0.35
    assert float(_yaml_value(MERGER_CONFIG, "self_filter_min_y")) <= -0.24
    assert float(_yaml_value(MERGER_CONFIG, "self_filter_max_y")) >= 0.24


def test_dual_lidar_mount_defaults_match_measured_target_rig():
    assert _launch_default("front_x") == "0.304"
    assert _launch_default("front_y") == "0.150"
    assert _launch_default("rear_x") == "-0.304"
    assert _launch_default("rear_y") == "-0.150"


def test_dual_lidar_yaw_defaults_match_observed_front_back_direction():
    assert _launch_default("front_yaw") == "3.141592653589793"
    assert _launch_default("rear_yaw") == "0.0"
