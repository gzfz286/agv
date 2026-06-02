from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MotionCommand:
    linear_x: float
    angular_z: float


@dataclass(frozen=True)
class MotionPolicyConfig:
    enabled: bool = True
    load_mode: str = "empty"
    zone_mode: str = "normal"
    straight_angular_z_max: float = 0.10
    medium_turn_angular_z: float = 0.25
    sharp_turn_angular_z: float = 0.35
    medium_turn_linear_mps: float = 0.22
    sharp_turn_linear_mps: float = 0.12
    max_angular_z: float = 0.45
    spin_linear_epsilon_mps: float = 0.02
    loaded_max_linear_mps: float = 0.28
    loaded_max_angular_z: float = 0.40
    heavy_max_linear_mps: float = 0.24
    heavy_max_angular_z: float = 0.35
    narrow_max_linear_mps: float = 0.18
    narrow_max_angular_z: float = 0.35
    dock_max_linear_mps: float = 0.08
    dock_max_angular_z: float = 0.25


@dataclass(frozen=True)
class MotionPolicyDecision:
    state: str
    turn_state: str
    load_mode: str
    zone_mode: str
    linear_x: float
    angular_z: float
    limits: tuple[str, ...]


def apply_motion_policy(
    command: MotionCommand,
    config: MotionPolicyConfig,
) -> MotionPolicyDecision:
    linear_x = float(command.linear_x)
    angular_z = float(command.angular_z)
    load_mode = _load_mode(config.load_mode)
    zone_mode = _zone_mode(config.zone_mode)
    if not config.enabled:
        return MotionPolicyDecision(
            "disabled", "disabled", load_mode, zone_mode, linear_x, angular_z, ()
        )

    limits: list[str] = []
    angular_limit = abs(config.max_angular_z)
    load_linear_limit = _load_linear_limit(config, load_mode)
    load_angular_limit = _load_angular_limit(config, load_mode)
    zone_linear_limit = _zone_linear_limit(config, zone_mode)
    zone_angular_limit = _zone_angular_limit(config, zone_mode)
    if load_angular_limit is not None:
        angular_limit = min(angular_limit, load_angular_limit)
        limits.append("load")
    if zone_angular_limit is not None:
        angular_limit = min(angular_limit, zone_angular_limit)
        limits.append("zone")
    angular_z = _clamp_abs(angular_z, angular_limit)

    linear_x, turn_state = _apply_turn_limit(linear_x, angular_z, config)
    if turn_state not in ("straight", "gentle_turn", "disabled"):
        limits.append("turn")

    if load_linear_limit is not None:
        linear_x = _clamp_abs(linear_x, load_linear_limit)
        if "load" not in limits:
            limits.append("load")
    if zone_linear_limit is not None:
        linear_x = _clamp_abs(linear_x, zone_linear_limit)
        if "zone" not in limits:
            limits.append("zone")

    state = "+".join(dict.fromkeys(limits)) if limits else "normal"
    return MotionPolicyDecision(
        state=state,
        turn_state=turn_state,
        load_mode=load_mode,
        zone_mode=zone_mode,
        linear_x=linear_x,
        angular_z=angular_z,
        limits=tuple(dict.fromkeys(limits)),
    )


def _apply_turn_limit(
    linear_x: float,
    angular_z: float,
    config: MotionPolicyConfig,
) -> tuple[float, str]:
    abs_linear = abs(linear_x)
    abs_angular = abs(angular_z)
    if abs_linear <= max(0.0, config.spin_linear_epsilon_mps) and abs_angular > 0.0:
        return 0.0, "spin"
    if abs_angular <= max(0.0, config.straight_angular_z_max):
        return linear_x, "straight"
    if abs_angular >= max(0.0, config.sharp_turn_angular_z):
        return _clamp_abs(linear_x, max(0.0, config.sharp_turn_linear_mps)), "sharp_turn"
    if abs_angular >= max(0.0, config.medium_turn_angular_z):
        return _clamp_abs(linear_x, max(0.0, config.medium_turn_linear_mps)), "medium_turn"
    return linear_x, "gentle_turn"


def _load_mode(value: str) -> str:
    return value if value in {"empty", "loaded", "heavy"} else "empty"


def _zone_mode(value: str) -> str:
    return value if value in {"normal", "narrow", "dock"} else "normal"


def _load_linear_limit(config: MotionPolicyConfig, mode: str) -> float | None:
    if mode == "loaded":
        return max(0.0, config.loaded_max_linear_mps)
    if mode == "heavy":
        return max(0.0, config.heavy_max_linear_mps)
    return None


def _load_angular_limit(config: MotionPolicyConfig, mode: str) -> float | None:
    if mode == "loaded":
        return max(0.0, config.loaded_max_angular_z)
    if mode == "heavy":
        return max(0.0, config.heavy_max_angular_z)
    return None


def _zone_linear_limit(config: MotionPolicyConfig, mode: str) -> float | None:
    if mode == "narrow":
        return max(0.0, config.narrow_max_linear_mps)
    if mode == "dock":
        return max(0.0, config.dock_max_linear_mps)
    return None


def _zone_angular_limit(config: MotionPolicyConfig, mode: str) -> float | None:
    if mode == "narrow":
        return max(0.0, config.narrow_max_angular_z)
    if mode == "dock":
        return max(0.0, config.dock_max_angular_z)
    return None


def _clamp_abs(value: float, limit: float) -> float:
    if limit <= 0.0:
        return 0.0
    return max(-limit, min(limit, value))
