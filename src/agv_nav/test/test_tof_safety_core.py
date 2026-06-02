import pytest

from agv_nav.tof_safety_core import (
    TofCommand,
    TofSafetyConfig,
    TofObservation,
    can_reverse_recover,
    compute_tof_guard,
    is_tof_observation_fresh,
)


def test_tof_guard_stops_forward_motion_when_front_zone_is_too_close():
    result = compute_tof_guard(
        TofCommand(linear_x=0.22, angular_z=0.05),
        TofObservation(front_min_m=0.34, rear_min_m=0.90, stale=False),
        TofSafetyConfig(stop_distance_m=0.45),
    )

    assert result.state == "front_stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_tof_guard_respects_lower_computer_front_stop_flag():
    result = compute_tof_guard(
        TofCommand(linear_x=0.22, angular_z=0.0),
        TofObservation(
            front_min_m=0.62,
            rear_min_m=0.90,
            stale=False,
            front_stop=True,
        ),
        TofSafetyConfig(stop_distance_m=0.45),
    )

    assert result.state == "front_stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_tof_guard_scales_forward_motion_inside_warning_band():
    result = compute_tof_guard(
        TofCommand(linear_x=0.30, angular_z=0.0),
        TofObservation(front_min_m=0.62, rear_min_m=0.90, stale=False),
        TofSafetyConfig(slow_distance_m=0.80, stop_distance_m=0.45),
    )

    assert result.state == "front_slow"
    assert 0.0 < result.linear_x < 0.30
    assert result.angular_z == 0.0


def test_tof_guard_allows_reverse_recovery_when_rear_zone_is_clear():
    result = compute_tof_guard(
        TofCommand(linear_x=-0.08, angular_z=0.0),
        TofObservation(front_min_m=0.30, rear_min_m=0.85, stale=False),
        TofSafetyConfig(stop_distance_m=0.45),
    )

    assert result.state == "reverse_clear"
    assert result.linear_x == pytest.approx(-0.08)
    assert result.angular_z == 0.0


def test_tof_guard_blocks_reverse_when_rear_zone_is_too_close():
    result = compute_tof_guard(
        TofCommand(linear_x=-0.08, angular_z=0.0),
        TofObservation(front_min_m=0.80, rear_min_m=0.32, stale=False),
        TofSafetyConfig(stop_distance_m=0.45),
    )

    assert result.state == "rear_stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_tof_guard_respects_lower_computer_rear_stop_flag():
    result = compute_tof_guard(
        TofCommand(linear_x=-0.08, angular_z=0.0),
        TofObservation(
            front_min_m=0.90,
            rear_min_m=0.70,
            stale=False,
            rear_stop=True,
        ),
        TofSafetyConfig(stop_distance_m=0.45),
    )

    assert result.state == "rear_stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_reverse_recovery_requires_clear_fresh_rear_zone():
    cfg = TofSafetyConfig(release_distance_m=0.60)

    assert can_reverse_recover(
        TofObservation(front_min_m=0.30, rear_min_m=0.85, stale=False),
        cfg,
    ) is True
    assert can_reverse_recover(
        TofObservation(front_min_m=0.30, rear_min_m=0.45, stale=False),
        cfg,
    ) is False
    assert can_reverse_recover(
        TofObservation(front_min_m=0.30, rear_min_m=0.85, stale=True),
        cfg,
    ) is False


def test_tof_guard_fails_closed_when_observation_is_stale():
    result = compute_tof_guard(
        TofCommand(linear_x=0.20, angular_z=0.0),
        TofObservation(front_min_m=None, rear_min_m=None, stale=True),
        TofSafetyConfig(fail_closed_on_stale=True),
    )

    assert result.state == "tof_stale_stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_tof_freshness_requires_recent_observation():
    assert is_tof_observation_fresh(None, now_s=5.0, timeout_s=0.35) is False
    assert is_tof_observation_fresh(4.80, now_s=5.0, timeout_s=0.35) is True
    assert is_tof_observation_fresh(4.50, now_s=5.0, timeout_s=0.35) is False
    assert is_tof_observation_fresh(5.10, now_s=5.0, timeout_s=0.35) is False
