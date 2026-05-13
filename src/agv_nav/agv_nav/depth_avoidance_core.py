from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


_IN_PLACE_LINEAR_EPSILON = 0.02
_IN_PLACE_ANGULAR_EPSILON = 0.02


@dataclass(frozen=True)
class DepthAvoidanceConfig:
    enabled: bool = True
    slow_distance: float = 0.9
    avoid_distance: float = 0.6
    stop_distance: float = 0.35
    side_clearance: float = 0.20
    max_avoid_angular_z: float = 0.25
    min_depth: float = 0.2
    max_depth: float = 1.5
    trigger_frames: int = 2


@dataclass(frozen=True)
class DepthCommand:
    linear_x: float
    angular_z: float


@dataclass(frozen=True)
class GuardDecision:
    state: str
    linear_x: float
    angular_z: float


def _to_meters(frame: np.ndarray) -> np.ndarray:
    return np.where(frame > 10.0, frame / 1000.0, frame)


def extract_sector_distances(
    frame: np.ndarray,
    config: DepthAvoidanceConfig,
) -> tuple[float, float, float]:
    meters = _to_meters(frame.astype(np.float32))
    mask = (
        np.isfinite(meters)
        & (meters >= config.min_depth)
        & (meters <= config.max_depth)
    )
    valid = np.where(mask, meters, np.nan)
    sectors = np.array_split(valid, 3, axis=1)
    distances: list[float] = []

    for sector in sectors:
        if np.isnan(sector).all():
            distances.append(float("inf"))
        else:
            distances.append(float(np.nanpercentile(sector, 25)))

    return tuple(distances)


def is_depth_observation_fresh(
    last_seen_s: Optional[float],
    now_s: float,
    timeout_s: float,
) -> bool:
    if last_seen_s is None or timeout_s <= 0.0:
        return False
    age_s = now_s - last_seen_s
    return 0.0 <= age_s <= timeout_s


def _side_clear_for_turn(distance: float, config: DepthAvoidanceConfig) -> bool:
    return np.isinf(distance) or (
        np.isfinite(distance)
        and distance >= config.stop_distance + config.side_clearance
    )


def _clamp_turn_speed(angular_z: float, config: DepthAvoidanceConfig) -> float:
    if angular_z > 0.0:
        return min(config.max_avoid_angular_z, angular_z)
    return max(-config.max_avoid_angular_z, angular_z)


def compute_nav_avoidance(
    command: DepthCommand,
    left_distance: float,
    center_distance: float,
    right_distance: float,
    config: DepthAvoidanceConfig,
) -> GuardDecision:
    if not config.enabled:
        return GuardDecision("disabled", command.linear_x, command.angular_z)

    if center_distance <= config.stop_distance:
        if (
            abs(command.linear_x) <= _IN_PLACE_LINEAR_EPSILON
            and abs(command.angular_z) > _IN_PLACE_ANGULAR_EPSILON
        ):
            if command.angular_z > 0.0 and _side_clear_for_turn(left_distance, config):
                return GuardDecision(
                    "turn_in_place",
                    0.0,
                    _clamp_turn_speed(command.angular_z, config),
                )
            if command.angular_z < 0.0 and _side_clear_for_turn(right_distance, config):
                return GuardDecision(
                    "turn_in_place",
                    0.0,
                    _clamp_turn_speed(command.angular_z, config),
                )
        return GuardDecision("stop", 0.0, 0.0)

    if center_distance <= config.avoid_distance:
        turn_left = left_distance >= right_distance + config.side_clearance
        turn_right = right_distance >= left_distance + config.side_clearance
        if turn_left:
            return GuardDecision(
                "avoid_left",
                command.linear_x * 0.45,
                min(config.max_avoid_angular_z, max(command.angular_z, 0.18)),
            )
        if turn_right:
            return GuardDecision(
                "avoid_right",
                command.linear_x * 0.45,
                max(-config.max_avoid_angular_z, min(command.angular_z, -0.18)),
            )
        return GuardDecision("stop", 0.0, 0.0)

    if center_distance <= config.slow_distance:
        ratio = max(
            0.25,
            (center_distance - config.stop_distance)
            / (config.slow_distance - config.stop_distance),
        )
        return GuardDecision("slow", command.linear_x * ratio, command.angular_z)

    return GuardDecision("normal", command.linear_x, command.angular_z)
