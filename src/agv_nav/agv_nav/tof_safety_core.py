from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


_FORWARD_LINEAR_EPSILON = 0.02
_REVERSE_LINEAR_EPSILON = -0.02


@dataclass(frozen=True)
class TofSafetyConfig:
    enabled: bool = True
    slow_distance_m: float = 0.80
    stop_distance_m: float = 0.45
    release_distance_m: float = 0.60
    fail_closed_on_stale: bool = True


@dataclass(frozen=True)
class TofCommand:
    linear_x: float
    angular_z: float


@dataclass(frozen=True)
class TofObservation:
    front_min_m: Optional[float]
    rear_min_m: Optional[float]
    stale: bool = False
    front_stop: bool = False
    rear_stop: bool = False


@dataclass(frozen=True)
class TofGuardDecision:
    state: str
    linear_x: float
    angular_z: float


def is_tof_observation_fresh(
    last_seen_s: Optional[float],
    now_s: float,
    timeout_s: float,
) -> bool:
    if last_seen_s is None or timeout_s <= 0.0:
        return False
    age_s = now_s - last_seen_s
    return 0.0 <= age_s <= timeout_s


def can_reverse_recover(
    observation: TofObservation,
    config: TofSafetyConfig,
) -> bool:
    if observation.stale or observation.rear_min_m is None:
        return False
    return observation.rear_min_m > config.release_distance_m


def compute_tof_guard(
    command: TofCommand,
    observation: TofObservation,
    config: TofSafetyConfig,
) -> TofGuardDecision:
    if not config.enabled:
        return TofGuardDecision("disabled", command.linear_x, command.angular_z)

    if observation.stale and config.fail_closed_on_stale:
        return TofGuardDecision("tof_stale_stop", 0.0, 0.0)

    if command.linear_x > _FORWARD_LINEAR_EPSILON:
        return _guard_forward(command, observation, config)

    if command.linear_x < _REVERSE_LINEAR_EPSILON:
        return _guard_reverse(command, observation, config)

    return TofGuardDecision(
        "non_translating_passthrough",
        command.linear_x,
        command.angular_z,
    )


def _guard_forward(
    command: TofCommand,
    observation: TofObservation,
    config: TofSafetyConfig,
) -> TofGuardDecision:
    front = observation.front_min_m
    if observation.front_stop:
        return TofGuardDecision("front_stop", 0.0, 0.0)
    if front is None:
        if config.fail_closed_on_stale:
            return TofGuardDecision("front_unknown_stop", 0.0, 0.0)
        return TofGuardDecision("front_unknown_passthrough", command.linear_x, command.angular_z)

    if front <= config.stop_distance_m:
        return TofGuardDecision("front_stop", 0.0, 0.0)

    if front <= config.slow_distance_m:
        span = max(0.01, config.slow_distance_m - config.stop_distance_m)
        ratio = max(0.20, min(1.0, (front - config.stop_distance_m) / span))
        return TofGuardDecision("front_slow", command.linear_x * ratio, command.angular_z)

    return TofGuardDecision("normal", command.linear_x, command.angular_z)


def _guard_reverse(
    command: TofCommand,
    observation: TofObservation,
    config: TofSafetyConfig,
) -> TofGuardDecision:
    rear = observation.rear_min_m
    if observation.rear_stop:
        return TofGuardDecision("rear_stop", 0.0, 0.0)
    if rear is None:
        if config.fail_closed_on_stale:
            return TofGuardDecision("rear_unknown_stop", 0.0, 0.0)
        return TofGuardDecision("rear_unknown_passthrough", command.linear_x, command.angular_z)

    if rear <= config.stop_distance_m:
        return TofGuardDecision("rear_stop", 0.0, 0.0)

    return TofGuardDecision("reverse_clear", command.linear_x, command.angular_z)
