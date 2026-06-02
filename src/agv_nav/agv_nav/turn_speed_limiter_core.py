from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TurnCommand:
    linear_x: float
    angular_z: float


@dataclass(frozen=True)
class TurnSpeedLimiterConfig:
    enabled: bool = True
    straight_angular_z_max: float = 0.10
    medium_turn_angular_z: float = 0.25
    sharp_turn_angular_z: float = 0.35
    medium_turn_linear_mps: float = 0.22
    sharp_turn_linear_mps: float = 0.12
    max_angular_z: float = 0.45
    spin_linear_epsilon_mps: float = 0.02


@dataclass(frozen=True)
class TurnSpeedDecision:
    state: str
    linear_x: float
    angular_z: float


def apply_turn_speed_limit(
    command: TurnCommand,
    config: TurnSpeedLimiterConfig,
) -> TurnSpeedDecision:
    linear_x = float(command.linear_x)
    angular_z = float(command.angular_z)
    if not config.enabled:
        return TurnSpeedDecision("disabled", linear_x, angular_z)

    angular_z = _clamp_abs(angular_z, abs(config.max_angular_z))
    abs_linear = abs(linear_x)
    abs_angular = abs(angular_z)

    if abs_linear <= max(0.0, config.spin_linear_epsilon_mps) and abs_angular > 0.0:
        return TurnSpeedDecision("spin", 0.0, angular_z)

    if abs_angular <= max(0.0, config.straight_angular_z_max):
        return TurnSpeedDecision("straight", linear_x, angular_z)

    if abs_angular >= max(0.0, config.sharp_turn_angular_z):
        limited = _clamp_abs(linear_x, max(0.0, config.sharp_turn_linear_mps))
        return TurnSpeedDecision("sharp_turn", limited, angular_z)

    if abs_angular >= max(0.0, config.medium_turn_angular_z):
        limited = _clamp_abs(linear_x, max(0.0, config.medium_turn_linear_mps))
        return TurnSpeedDecision("medium_turn", limited, angular_z)

    return TurnSpeedDecision("gentle_turn", linear_x, angular_z)


def _clamp_abs(value: float, limit: float) -> float:
    if limit <= 0.0:
        return 0.0
    return max(-limit, min(limit, value))
