from __future__ import annotations

from dataclasses import dataclass


SUPPORTED_MODES = ("laser_range", "reflector", "hybrid")


@dataclass(frozen=True)
class ModeSelection:
    success: bool
    mode: str
    message: str


def normalize_mode(value: str | None, *, default: str = "hybrid") -> str:
    fallback = default.strip() if default else "hybrid"
    if fallback not in SUPPORTED_MODES:
        fallback = "hybrid"
    mode = value.strip() if value else ""
    return mode if mode in SUPPORTED_MODES else fallback


def select_mode(requested_mode: str | None, *, current_mode: str = "hybrid") -> ModeSelection:
    current = normalize_mode(current_mode)
    requested = requested_mode.strip() if requested_mode else ""
    if requested not in SUPPORTED_MODES:
        allowed = ", ".join(SUPPORTED_MODES)
        return ModeSelection(False, current, f"unsupported dock alignment mode: {requested or '<empty>'}; allowed: {allowed}")
    return ModeSelection(True, requested, f"dock alignment mode set to {requested}")
