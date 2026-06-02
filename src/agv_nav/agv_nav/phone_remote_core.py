from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PhoneRemoteConfig:
    command_timeout_s: float = 0.50
    max_linear_mps: float = 0.12
    max_angular_rps: float = 0.35


@dataclass(frozen=True)
class PhoneRemoteCommand:
    linear_x: float = 0.0
    angular_z: float = 0.0
    active: bool = False


@dataclass(frozen=True)
class PhoneRemoteDecision:
    state: str
    linear_x: float
    angular_z: float


def evaluate_phone_remote(
    command: PhoneRemoteCommand,
    *,
    enabled: bool,
    last_command_s: float | None,
    now_s: float,
    config: PhoneRemoteConfig,
) -> PhoneRemoteDecision:
    if not enabled:
        return PhoneRemoteDecision("disabled", 0.0, 0.0)
    if not _fresh(last_command_s, now_s, config.command_timeout_s):
        return PhoneRemoteDecision("stale", 0.0, 0.0)
    if not command.active:
        return PhoneRemoteDecision("idle", 0.0, 0.0)
    return PhoneRemoteDecision(
        "active",
        _clamp(command.linear_x, config.max_linear_mps),
        _clamp(command.angular_z, config.max_angular_rps),
    )


def _fresh(last_command_s: float | None, now_s: float, timeout_s: float) -> bool:
    if last_command_s is None:
        return False
    age_s = now_s - last_command_s
    return 0.0 <= age_s <= max(0.0, timeout_s)


def _clamp(value: float, limit: float) -> float:
    limit = abs(float(limit))
    return max(-limit, min(limit, float(value)))
