from __future__ import annotations

from dataclasses import dataclass


_LEVEL_RANK = {
    "ok": 0,
    "degraded": 1,
    "stop_required": 2,
    "fault_latched": 3,
}


@dataclass(frozen=True)
class ComponentSnapshot:
    name: str
    last_seen_s: float | None
    timeout_s: float
    required: bool
    warning: bool = False
    fault: bool = False
    detail: str = ""


@dataclass(frozen=True)
class SafetySnapshot:
    emergency_stop: bool = False
    bumper: bool = False
    tof_stale: bool = False


@dataclass(frozen=True)
class BatterySnapshot:
    voltage: float | None = None
    warning_voltage: float | None = None
    stop_voltage: float | None = None


@dataclass(frozen=True)
class ComponentHealth:
    name: str
    state: str
    level: str
    age_s: float | None
    required: bool
    detail: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "level": self.level,
            "age_s": self.age_s,
            "required": self.required,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class HardwareHealth:
    state: str
    stop_required: bool
    reasons: list[str]
    components: dict[str, ComponentHealth]

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "stop_required": self.stop_required,
            "reasons": list(self.reasons),
            "components": {
                name: health.as_dict()
                for name, health in self.components.items()
            },
        }


def evaluate_hardware_health(
    now_s: float,
    components: list[ComponentSnapshot],
    safety: SafetySnapshot,
    battery: BatterySnapshot,
) -> HardwareHealth:
    component_health: dict[str, ComponentHealth] = {}
    reasons: list[str] = []
    overall = "ok"

    for snapshot in components:
        health, reason = _evaluate_component(now_s, snapshot)
        component_health[snapshot.name] = health
        overall = _worse_level(overall, health.level)
        if reason:
            reasons.append(reason)

    if safety.emergency_stop:
        overall = _worse_level(overall, "fault_latched")
        reasons.append("emergency_stop")
    if safety.bumper:
        overall = _worse_level(overall, "fault_latched")
        reasons.append("bumper")
    if safety.tof_stale:
        overall = _worse_level(overall, "stop_required")
        reasons.append("tof stale safety bit")

    battery_level, battery_reason = _evaluate_battery(battery)
    overall = _worse_level(overall, battery_level)
    if battery_reason:
        reasons.append(battery_reason)

    return HardwareHealth(
        state=overall,
        stop_required=_LEVEL_RANK[overall] >= _LEVEL_RANK["stop_required"],
        reasons=reasons,
        components=component_health,
    )


def should_update_last_seen(
    last_seen_s: float | None,
    now_s: float,
    min_interval_s: float,
) -> bool:
    if last_seen_s is None:
        return True
    return now_s - last_seen_s >= max(0.0, min_interval_s)


def normalize_uint8_level(level: object, default: int = 0) -> int:
    if isinstance(level, (bytes, bytearray)):
        return int(level[0]) if level else default
    return int(level)


def _evaluate_component(
    now_s: float,
    snapshot: ComponentSnapshot,
) -> tuple[ComponentHealth, str | None]:
    age_s = _age_s(now_s, snapshot.last_seen_s)
    detail = snapshot.detail

    if snapshot.fault:
        return (
            ComponentHealth(
                name=snapshot.name,
                state="fault",
                level="stop_required",
                age_s=age_s,
                required=snapshot.required,
                detail=detail,
            ),
            _reason(snapshot.name, "fault", detail),
        )
    if snapshot.warning:
        return (
            ComponentHealth(
                name=snapshot.name,
                state="warning",
                level="degraded",
                age_s=age_s,
                required=snapshot.required,
                detail=detail,
            ),
            _reason(snapshot.name, "warning", detail),
        )
    if snapshot.last_seen_s is None or age_s is None or age_s > snapshot.timeout_s:
        if snapshot.required:
            return (
                ComponentHealth(
                    name=snapshot.name,
                    state="stale",
                    level="stop_required",
                    age_s=age_s,
                    required=True,
                    detail=detail,
                ),
                f"{snapshot.name} stale",
            )
        return (
            ComponentHealth(
                name=snapshot.name,
                state="not_required",
                level="ok",
                age_s=age_s,
                required=False,
                detail=detail,
            ),
            None,
        )

    return (
        ComponentHealth(
            name=snapshot.name,
            state="ok",
            level="ok",
            age_s=age_s,
            required=snapshot.required,
            detail=detail,
        ),
        None,
    )


def _evaluate_battery(battery: BatterySnapshot) -> tuple[str, str | None]:
    if battery.voltage is None:
        return "ok", None
    if battery.stop_voltage is not None and battery.voltage <= battery.stop_voltage:
        return "stop_required", f"battery critical: {battery.voltage:.2f}V"
    if battery.warning_voltage is not None and battery.voltage <= battery.warning_voltage:
        return "degraded", f"battery low: {battery.voltage:.2f}V"
    return "ok", None


def _age_s(now_s: float, last_seen_s: float | None) -> float | None:
    if last_seen_s is None:
        return None
    return max(0.0, now_s - last_seen_s)


def _reason(name: str, state: str, detail: str) -> str:
    if detail:
        return f"{name} {state}: {detail}"
    return f"{name} {state}"


def _worse_level(left: str, right: str) -> str:
    if _LEVEL_RANK[right] > _LEVEL_RANK[left]:
        return right
    return left
