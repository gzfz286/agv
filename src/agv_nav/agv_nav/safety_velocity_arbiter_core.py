from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TwistCommand:
    linear_x: float
    angular_z: float


@dataclass(frozen=True)
class SafetyArbiterConfig:
    safety_timeout_s: float = 0.50
    hardware_health_timeout_s: float = 1.00
    fail_closed_on_safety_stale: bool = True
    fail_closed_on_health_stale: bool = True
    max_linear_mps: float = 0.33
    max_angular_rps: float = 0.45


@dataclass(frozen=True)
class SafetyInputs:
    safety_stamp_s: float | None = None
    emergency_stop: bool = False
    bumper: bool = False
    hardware_health_stamp_s: float | None = None
    hardware_stop_required: bool = False


@dataclass(frozen=True)
class SafetyDecision:
    linear_x: float
    angular_z: float
    state: str
    reasons: list[str] = field(default_factory=list)


def _is_fresh(stamp_s: float | None, now_s: float, timeout_s: float) -> bool:
    if stamp_s is None:
        return False
    age = now_s - stamp_s
    return 0.0 <= age <= max(0.0, timeout_s)


def _clamp(value: float, limit: float) -> float:
    limit = abs(float(limit))
    return max(-limit, min(limit, float(value)))


def arbitrate_velocity(
    command: TwistCommand,
    inputs: SafetyInputs,
    config: SafetyArbiterConfig,
    *,
    now_s: float,
) -> SafetyDecision:
    reasons: list[str] = []

    if inputs.emergency_stop:
        reasons.append("emergency_stop")
    if inputs.bumper:
        reasons.append("bumper")
    if inputs.hardware_stop_required:
        reasons.append("hardware_stop_required")
    if (
        config.fail_closed_on_safety_stale
        and not _is_fresh(inputs.safety_stamp_s, now_s, config.safety_timeout_s)
    ):
        reasons.append("safety_state_stale")
    if (
        config.fail_closed_on_health_stale
        and not _is_fresh(
            inputs.hardware_health_stamp_s,
            now_s,
            config.hardware_health_timeout_s,
        )
    ):
        reasons.append("hardware_health_stale")

    if reasons:
        return SafetyDecision(
            linear_x=0.0,
            angular_z=0.0,
            state="stopped",
            reasons=reasons,
        )

    return SafetyDecision(
        linear_x=_clamp(command.linear_x, config.max_linear_mps),
        angular_z=_clamp(command.angular_z, config.max_angular_rps),
        state="clear",
        reasons=[],
    )
