from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class VisualDockingConfig:
    enabled: bool = False
    desired_distance_m: float = 0.45
    lateral_tolerance_m: float = 0.015
    distance_tolerance_m: float = 0.03
    yaw_tolerance_rad: float = 0.035
    max_linear_mps: float = 0.05
    max_angular_z: float = 0.18
    linear_kp: float = 0.35
    lateral_kp: float = 0.75
    yaw_kp: float = 0.65


@dataclass(frozen=True)
class MarkerObservation:
    lateral_m: float
    forward_m: float
    yaw_rad: float
    tag_id: str = ""


@dataclass(frozen=True)
class VisualDockingDecision:
    state: str
    linear_x: float
    angular_z: float
    aligned: bool
    detail: str


def _clamp(value: float, limit: float) -> float:
    limit = max(0.0, float(limit))
    return max(-limit, min(limit, float(value)))


def is_visual_observation_fresh(
    last_seen_s: Optional[float],
    now_s: float,
    timeout_s: float,
) -> bool:
    if last_seen_s is None or timeout_s <= 0.0:
        return False
    age_s = now_s - last_seen_s
    return 0.0 <= age_s <= timeout_s


def compute_visual_docking_command(
    observation: MarkerObservation | None,
    config: VisualDockingConfig,
) -> VisualDockingDecision:
    if not config.enabled:
        return VisualDockingDecision("disabled", 0.0, 0.0, False, "visual docking disabled")
    if observation is None:
        return VisualDockingDecision("missing_target", 0.0, 0.0, False, "no visual docking target")

    lateral_error = observation.lateral_m
    distance_error = observation.forward_m - config.desired_distance_m
    yaw_error = observation.yaw_rad

    aligned = (
        abs(lateral_error) <= config.lateral_tolerance_m
        and abs(distance_error) <= config.distance_tolerance_m
        and abs(yaw_error) <= config.yaw_tolerance_rad
    )
    if aligned:
        return VisualDockingDecision("aligned", 0.0, 0.0, True, "visual docking aligned")

    linear_x = _clamp(distance_error * config.linear_kp, config.max_linear_mps)
    angular_z = _clamp(
        lateral_error * config.lateral_kp + yaw_error * config.yaw_kp,
        config.max_angular_z,
    )
    return VisualDockingDecision(
        "aligning",
        linear_x,
        angular_z,
        False,
        "visual docking correction active",
    )
