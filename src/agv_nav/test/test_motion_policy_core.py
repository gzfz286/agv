import pytest

from agv_nav.motion_policy_core import (
    MotionCommand,
    MotionPolicyConfig,
    apply_motion_policy,
)


def test_straight_command_keeps_full_speed_in_normal_policy():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.33, angular_z=0.05),
        MotionPolicyConfig(),
    )

    assert out.linear_x == pytest.approx(0.33)
    assert out.angular_z == pytest.approx(0.05)
    assert out.turn_state == "straight"
    assert out.load_mode == "empty"
    assert out.zone_mode == "normal"


def test_turning_caps_linear_speed_before_smoother():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.33, angular_z=0.28),
        MotionPolicyConfig(),
    )

    assert out.linear_x == pytest.approx(0.22)
    assert out.angular_z == pytest.approx(0.28)
    assert out.turn_state == "medium_turn"


def test_heavy_load_caps_straight_and_turn_speed():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.33, angular_z=0.08),
        MotionPolicyConfig(load_mode="heavy"),
    )

    assert out.linear_x == pytest.approx(0.24)
    assert out.angular_z == pytest.approx(0.08)
    assert out.load_mode == "heavy"
    assert "load" in out.limits


def test_dock_zone_overrides_to_low_speed_for_alignment():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.30, angular_z=0.40),
        MotionPolicyConfig(zone_mode="dock"),
    )

    assert out.linear_x == pytest.approx(0.08)
    assert out.angular_z == pytest.approx(0.25)
    assert out.zone_mode == "dock"
    assert "zone" in out.limits


def test_spin_clamps_angular_speed_and_zeroes_linear():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.0, angular_z=-0.70),
        MotionPolicyConfig(load_mode="loaded"),
    )

    assert out.linear_x == pytest.approx(0.0)
    assert out.angular_z == pytest.approx(-0.40)
    assert out.turn_state == "spin"


def test_unknown_load_and_zone_fall_back_to_safe_defaults():
    out = apply_motion_policy(
        MotionCommand(linear_x=0.33, angular_z=0.30),
        MotionPolicyConfig(load_mode="bad", zone_mode="bad"),
    )

    assert out.linear_x == pytest.approx(0.22)
    assert out.angular_z == pytest.approx(0.30)
    assert out.load_mode == "empty"
    assert out.zone_mode == "normal"
