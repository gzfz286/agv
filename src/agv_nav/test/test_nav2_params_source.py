from pathlib import Path
import re


PARAMS = Path(__file__).resolve().parents[1] / "config" / "nav2_params.yaml"
CAMERA_PARAMS = (
    Path(__file__).resolve().parents[1] / "config" / "nav2_params_camera_costmap.yaml"
)
SCAN_MERGER = (
    Path(__file__).resolve().parents[2]
    / "agv_lidar_s3"
    / "config"
    / "scan_merger.yaml"
)


def _string_param(text: str, name: str) -> str:
    match = re.search(rf"^\s*{name}:\s*\"([^\"]*)\"", text, re.M)
    assert match, f"missing {name}"
    return match.group(1)


def _numeric_param(text: str, name: str) -> float:
    match = re.search(rf"^\s*{name}:\s*([0-9.]+)", text, re.M)
    assert match, f"missing {name}"
    return float(match.group(1))


def _numeric_params(text: str, name: str) -> list[float]:
    matches = re.findall(rf"^\s*{name}:\s*([0-9.]+)", text, re.M)
    assert matches, f"missing {name}"
    return [float(value) for value in matches]


def _numeric_array_param(text: str, name: str) -> list[float]:
    match = re.search(rf"^\s*{name}:\s*\[([^\]]+)\]", text, re.M)
    assert match, f"missing {name}"
    return [float(part.strip()) for part in match.group(1).split(",")]


def _bool_param(text: str, name: str) -> bool:
    match = re.search(rf"^\s*{name}:\s*(true|false)", text, re.M)
    assert match, f"missing {name}"
    return match.group(1) == "true"


def test_bt_navigator_uses_non_empty_behavior_tree_xml_files():
    text = PARAMS.read_text(encoding="utf-8")

    nav_to_pose = _string_param(text, "default_nav_to_pose_bt_xml")
    nav_through_poses = _string_param(text, "default_nav_through_poses_bt_xml")

    assert nav_to_pose.endswith("navigate_to_pose_w_replanning_and_recovery.xml")
    assert nav_through_poses.endswith(
        "navigate_through_poses_w_replanning_and_recovery.xml"
    )
    assert "/opt/ros/humble/share/nav2_bt_navigator/behavior_trees/" in nav_to_pose
    assert "/opt/ros/humble/share/nav2_bt_navigator/behavior_trees/" in nav_through_poses


def test_navfn_planner_does_not_snap_half_meter_goals_to_current_pose():
    text = PARAMS.read_text(encoding="utf-8")

    assert _numeric_param(text, "tolerance") <= 0.10


def test_click_navigation_is_position_first_with_gentle_rotation():
    text = PARAMS.read_text(encoding="utf-8")

    assert _numeric_param(text, "xy_goal_tolerance") <= 0.20
    assert _numeric_param(text, "yaw_goal_tolerance") >= 3.0
    assert _bool_param(text, "use_rotate_to_heading") is False
    assert _numeric_param(text, "rotate_to_heading_min_angle") >= 1.0
    assert _numeric_param(text, "rotate_to_heading_angular_vel") <= 0.42
    assert _numeric_param(text, "max_angular_accel") <= 0.50

    max_velocity = _numeric_array_param(text, "max_velocity")
    min_velocity = _numeric_array_param(text, "min_velocity")
    max_accel = _numeric_array_param(text, "max_accel")
    max_decel = _numeric_array_param(text, "max_decel")

    assert max_velocity[2] <= 0.50
    assert min_velocity[2] >= -0.50
    assert max_accel[2] <= 0.50
    assert max_decel[2] >= -0.50


def test_navigation_uses_stable_fixed_lookahead_from_baseline():
    text = PARAMS.read_text(encoding="utf-8")

    assert _bool_param(text, "use_velocity_scaled_lookahead_dist") is False
    assert _numeric_param(text, "lookahead_dist") == 0.6
    assert _numeric_param(text, "min_lookahead_dist") == 0.3
    assert _numeric_param(text, "max_lookahead_dist") == 0.9
    assert _numeric_param(text, "lookahead_time") == 1.5


def test_navigation_tf_tolerance_absorbs_localization_jitter():
    text = PARAMS.read_text(encoding="utf-8")

    tolerances = _numeric_params(text, "transform_tolerance")

    assert min(tolerances) >= 0.30
    assert max(tolerances) <= 0.50


def test_default_navigation_speed_uses_fast_profile_limits():
    for path in (PARAMS, CAMERA_PARAMS):
        text = path.read_text(encoding="utf-8")

        max_velocity = _numeric_array_param(text, "max_velocity")
        min_velocity = _numeric_array_param(text, "min_velocity")
        max_accel = _numeric_array_param(text, "max_accel")
        max_decel = _numeric_array_param(text, "max_decel")

        assert _numeric_param(text, "desired_linear_vel") == 0.648
        assert max_velocity[0] == 0.666
        assert min_velocity[0] == -0.666
        assert 0.25 <= max_accel[0] <= 0.35
        assert -0.45 <= max_decel[0] <= -0.35
        assert _numeric_param(text, "max_linear_mps") == 0.666


def test_navigation_slows_earlier_before_goal_to_avoid_hard_braking():
    for path in (PARAMS, CAMERA_PARAMS):
        text = path.read_text(encoding="utf-8")

        assert _numeric_param(text, "approach_velocity_scaling_dist") >= 1.0
        assert 0.07 <= _numeric_param(text, "min_approach_linear_velocity") <= 0.10


def test_costmap_obstacle_ranges_match_merged_scan_range():
    nav_text = PARAMS.read_text(encoding="utf-8")
    scan_text = SCAN_MERGER.read_text(encoding="utf-8")
    scan_max = _numeric_param(scan_text, "output_range_max")

    assert scan_max <= 12.0
    assert all(value <= scan_max for value in _numeric_params(nav_text, "raytrace_max_range"))
    assert all(
        value <= scan_max - 0.4
        for value in _numeric_params(nav_text, "obstacle_max_range")
    )


def test_depth_point_cloud_is_not_a_local_costmap_observation_source_until_mount_is_calibrated():
    text = PARAMS.read_text(encoding="utf-8")
    local_costmap = text[text.index("local_costmap:") : text.index("global_costmap:")]
    global_costmap = text[text.index("global_costmap:") : text.index("planner_server:")]

    assert "observation_sources: scan\n" in local_costmap
    assert "observation_sources: scan camera_points" not in local_costmap
    assert "camera_points:" in local_costmap
    assert "topic: /camera/depth/points" in local_costmap
    assert 'data_type: "PointCloud2"' in local_costmap
    assert "clearing: true" in local_costmap
    assert "marking: true" in local_costmap
    assert "observation_persistence: 0.2" in local_costmap
    assert "min_obstacle_height: 0.05" in local_costmap
    assert "max_obstacle_height: 1.20" in local_costmap
    assert "obstacle_min_range: 0.20" in local_costmap
    assert "obstacle_max_range: 2.00" in local_costmap
    assert "raytrace_min_range: 0.20" in local_costmap
    assert "raytrace_max_range: 2.50" in local_costmap
    assert "/camera/depth/points" not in global_costmap
    assert "camera_points:" not in global_costmap
