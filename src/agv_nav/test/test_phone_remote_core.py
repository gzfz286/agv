import pytest

from agv_nav.phone_remote_core import (
    PhoneRemoteCommand,
    PhoneRemoteConfig,
    evaluate_phone_remote,
)


def test_phone_remote_outputs_zero_when_disabled():
    decision = evaluate_phone_remote(
        PhoneRemoteCommand(linear_x=0.10, angular_z=0.0, active=True),
        enabled=False,
        last_command_s=9.9,
        now_s=10.0,
        config=PhoneRemoteConfig(),
    )

    assert decision.state == "disabled"
    assert decision.linear_x == 0.0
    assert decision.angular_z == 0.0


def test_phone_remote_clamps_fresh_active_command():
    decision = evaluate_phone_remote(
        PhoneRemoteCommand(linear_x=1.0, angular_z=-2.0, active=True),
        enabled=True,
        last_command_s=9.9,
        now_s=10.0,
        config=PhoneRemoteConfig(max_linear_mps=0.12, max_angular_rps=0.35),
    )

    assert decision.state == "active"
    assert decision.linear_x == pytest.approx(0.12)
    assert decision.angular_z == pytest.approx(-0.35)


def test_phone_remote_stops_when_command_is_stale():
    decision = evaluate_phone_remote(
        PhoneRemoteCommand(linear_x=0.10, angular_z=0.0, active=True),
        enabled=True,
        last_command_s=9.0,
        now_s=10.0,
        config=PhoneRemoteConfig(command_timeout_s=0.50),
    )

    assert decision.state == "stale"
    assert decision.linear_x == 0.0
    assert decision.angular_z == 0.0


def test_phone_remote_stops_when_button_not_active():
    decision = evaluate_phone_remote(
        PhoneRemoteCommand(linear_x=0.10, angular_z=0.0, active=False),
        enabled=True,
        last_command_s=9.9,
        now_s=10.0,
        config=PhoneRemoteConfig(),
    )

    assert decision.state == "idle"
    assert decision.linear_x == 0.0
    assert decision.angular_z == 0.0
