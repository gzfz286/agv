from pathlib import Path
import re


PARAMS = Path(__file__).resolve().parents[1] / "config" / "nav2_params.yaml"


def _string_param(text: str, name: str) -> str:
    match = re.search(rf"^\s*{name}:\s*\"([^\"]*)\"", text, re.M)
    assert match, f"missing {name}"
    return match.group(1)


def _numeric_param(text: str, name: str) -> float:
    match = re.search(rf"^\s*{name}:\s*([0-9.]+)", text, re.M)
    assert match, f"missing {name}"
    return float(match.group(1))


def _numeric_array_param(text: str, name: str) -> list[float]:
    match = re.search(rf"^\s*{name}:\s*\[([^\]]+)\]", text, re.M)
    assert match, f"missing {name}"
    return [float(part.strip()) for part in match.group(1).split(",")]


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
    assert _numeric_param(text, "rotate_to_heading_min_angle") >= 1.0
    assert _numeric_param(text, "rotate_to_heading_angular_vel") <= 0.60
    assert _numeric_param(text, "max_angular_accel") <= 1.0

    max_velocity = _numeric_array_param(text, "max_velocity")
    min_velocity = _numeric_array_param(text, "min_velocity")
    max_accel = _numeric_array_param(text, "max_accel")
    max_decel = _numeric_array_param(text, "max_decel")

    assert max_velocity[2] <= 0.90
    assert min_velocity[2] >= -0.90
    assert max_accel[2] <= 1.0
    assert max_decel[2] >= -1.0


def test_straight_navigation_speed_is_moderately_faster():
    text = PARAMS.read_text(encoding="utf-8")

    max_velocity = _numeric_array_param(text, "max_velocity")
    min_velocity = _numeric_array_param(text, "min_velocity")
    max_accel = _numeric_array_param(text, "max_accel")
    max_decel = _numeric_array_param(text, "max_decel")

    assert 0.37 <= _numeric_param(text, "desired_linear_vel") <= 0.39
    assert 0.44 <= max_velocity[0] <= 0.46
    assert -0.46 <= min_velocity[0] <= -0.44
    assert 0.25 <= max_accel[0] <= 0.35
    assert -0.45 <= max_decel[0] <= -0.35
