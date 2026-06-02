from agv_nav.safety_velocity_arbiter_core import (
    SafetyArbiterConfig,
    SafetyInputs,
    TwistCommand,
    arbitrate_velocity,
)


def _healthy_inputs() -> SafetyInputs:
    return SafetyInputs(
        safety_stamp_s=9.9,
        emergency_stop=False,
        bumper=False,
        hardware_health_stamp_s=9.9,
        hardware_stop_required=False,
    )


def test_arbiter_stops_for_hardware_health_stop_required():
    decision = arbitrate_velocity(
        TwistCommand(linear_x=0.25, angular_z=0.10),
        SafetyInputs(
            safety_stamp_s=9.9,
            emergency_stop=False,
            bumper=False,
            hardware_health_stamp_s=9.9,
            hardware_stop_required=True,
        ),
        SafetyArbiterConfig(),
        now_s=10.0,
    )

    assert decision.linear_x == 0.0
    assert decision.angular_z == 0.0
    assert decision.state == "stopped"
    assert "hardware_stop_required" in decision.reasons


def test_arbiter_fails_closed_when_safety_state_is_stale():
    decision = arbitrate_velocity(
        TwistCommand(linear_x=0.20, angular_z=0.0),
        SafetyInputs(
            safety_stamp_s=8.0,
            emergency_stop=False,
            bumper=False,
            hardware_health_stamp_s=9.9,
            hardware_stop_required=False,
        ),
        SafetyArbiterConfig(safety_timeout_s=0.5),
        now_s=10.0,
    )

    assert decision.linear_x == 0.0
    assert decision.angular_z == 0.0
    assert "safety_state_stale" in decision.reasons


def test_arbiter_allows_healthy_command_but_clamps_speed():
    decision = arbitrate_velocity(
        TwistCommand(linear_x=1.0, angular_z=-2.0),
        _healthy_inputs(),
        SafetyArbiterConfig(max_linear_mps=0.33, max_angular_rps=0.45),
        now_s=10.0,
    )

    assert decision.state == "clear"
    assert decision.reasons == []
    assert decision.linear_x == 0.33
    assert decision.angular_z == -0.45
