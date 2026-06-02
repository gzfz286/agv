from agv_nav.turn_speed_limiter_core import (
    TurnCommand,
    TurnSpeedLimiterConfig,
    apply_turn_speed_limit,
)


def test_straight_command_keeps_full_linear_speed():
    out = apply_turn_speed_limit(
        TurnCommand(linear_x=0.33, angular_z=0.05),
        TurnSpeedLimiterConfig(),
    )

    assert out.linear_x == 0.33
    assert out.angular_z == 0.05
    assert out.state == "straight"


def test_medium_turn_caps_linear_speed_without_changing_direction():
    out = apply_turn_speed_limit(
        TurnCommand(linear_x=0.33, angular_z=0.28),
        TurnSpeedLimiterConfig(),
    )

    assert out.linear_x == 0.22
    assert out.angular_z == 0.28
    assert out.state == "medium_turn"


def test_sharp_turn_caps_reverse_speed_by_magnitude():
    out = apply_turn_speed_limit(
        TurnCommand(linear_x=-0.30, angular_z=-0.38),
        TurnSpeedLimiterConfig(),
    )

    assert out.linear_x == -0.12
    assert out.angular_z == -0.38
    assert out.state == "sharp_turn"


def test_spin_command_clamps_angular_speed_and_keeps_zero_linear():
    out = apply_turn_speed_limit(
        TurnCommand(linear_x=0.0, angular_z=0.70),
        TurnSpeedLimiterConfig(),
    )

    assert out.linear_x == 0.0
    assert out.angular_z == 0.45
    assert out.state == "spin"


def test_disabled_limiter_passes_command_through():
    out = apply_turn_speed_limit(
        TurnCommand(linear_x=0.33, angular_z=0.70),
        TurnSpeedLimiterConfig(enabled=False),
    )

    assert out.linear_x == 0.33
    assert out.angular_z == 0.70
    assert out.state == "disabled"
