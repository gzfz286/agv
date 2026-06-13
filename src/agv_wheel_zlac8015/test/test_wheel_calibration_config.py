from pathlib import Path
import re


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _param(text: str, name: str) -> float:
    match = re.search(
        rf"^\s*{re.escape(name)}:\s*([-+]?\d+(?:\.\d+)?)\s*(?:#.*)?$",
        text,
        re.M,
    )
    assert match, f"missing {name}"
    return float(match.group(1))


def test_manual_push_calibration_matches_latest_field_measurement():
    text = (_repo_root() / "src/agv_wheel_zlac8015/config/zlac_wheel.yaml").read_text(
        encoding="utf-8"
    )

    straight_correction = 1.0 / 0.98
    expected_position_feedback_scale = 0.22164 * straight_correction

    # The position-feedback scale also multiplies yaw because yaw is derived
    # from left/right wheel distances, so odom_yaw_scale only corrects the
    # remaining turn error after the straight-line trim.
    expected_yaw_scale = 1.28007 * (90.0 / 89.0) / straight_correction

    assert _param(text, "odom_distance_scale") == 1.0
    assert _param(text, "position_feedback_scale") == pytest_approx(
        expected_position_feedback_scale
    )
    assert _param(text, "odom_yaw_scale") == pytest_approx(expected_yaw_scale)


def test_navigation_wheel_speed_limit_is_slightly_above_legacy_cap():
    text = (_repo_root() / "src/agv_wheel_zlac8015/config/zlac_wheel.yaml").read_text(
        encoding="utf-8"
    )

    assert _param(text, "max_rpm") == 44
    assert _param(text, "max_v_mps") == pytest_approx(0.33)


def test_navigation_wheel_motion_ramp_is_responsive_for_heading_correction():
    text = (_repo_root() / "src/agv_wheel_zlac8015/config/zlac_wheel.yaml").read_text(
        encoding="utf-8"
    )

    assert _param(text, "accel_time_ms") == 600
    assert _param(text, "decel_time_ms") == 600


def test_wheel_motion_limits_can_be_updated_at_runtime():
    header = (
        _repo_root() / "src/agv_wheel_zlac8015/include/agv_wheel_zlac8015/zlac_driver.h"
    ).read_text(encoding="utf-8")
    source = (
        _repo_root() / "src/agv_wheel_zlac8015/src/zlac_wheel_node.cpp"
    ).read_text(encoding="utf-8")

    assert "configureMotionLimits" in header
    assert "add_on_set_parameters_callback" in source
    assert 'name == "max_rpm"' in source
    assert 'name == "max_v_mps"' in source
    assert 'name == "accel_time_ms"' in source
    assert 'name == "decel_time_ms"' in source


def pytest_approx(value: float):
    import pytest

    return pytest.approx(value, rel=1e-4)
