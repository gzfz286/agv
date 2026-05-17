from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json


def _json_line(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def _rpc(device: str, op: str, **params) -> bytes:
    payload = {"cmd": "rpc", "device": device, "op": op}
    for key, value in params.items():
        if value is not None:
            payload[key] = value
    return _json_line(payload)


def build_door_rpc(op: str, *, door_id: int | None = None) -> bytes:
    return _rpc("door", op, id=door_id)


def build_slot_rpc(
    op: str,
    *,
    slot: int | None = None,
    speed: int | None = None,
    direction: str | None = None,
    speed_mv: int | None = None,
) -> bytes:
    return _rpc("slot", op, id=slot, speed=speed, direction=direction, speed_mv=speed_mv)


def build_xyz_rpc(
    op: str,
    *,
    slot: int | None = None,
    x: int | None = None,
    y: int | None = None,
    z: int | None = None,
) -> bytes:
    return _rpc("xyz", op, slot=slot, x=x, y=y, z=z)


def build_sensor_rpc(op: str, **params) -> bytes:
    return _rpc("sensor", op, **params)


def build_tof_rpc(op: str, *, sensor: int | None = None) -> bytes:
    rpc_op = "tof_read" if op == "read" else op
    return _rpc("sensor", rpc_op, id=sensor)


def build_sequence_rpc(op: str, *, slot: int | None = None) -> bytes:
    return _rpc("sequence", op, slot=slot)


def build_config_rpc(op: str, **params) -> bytes:
    return _rpc("config", op, **params)


def _coerce_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value != 0
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off", ""}:
            return False
        return False
    if value is None:
        return False
    return False


def _coerce_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


@dataclass(frozen=True)
class XyzHomeEvent:
    ok: bool
    x_home: bool
    y_home: bool
    z1_home: bool
    z2_home: bool

    @property
    def origin_switch_ok(self) -> bool:
        return self.ok and self.x_home and self.y_home and self.z1_home and self.z2_home


def try_parse_xyz_home_event(payload: dict) -> XyzHomeEvent | None:
    if not isinstance(payload, Mapping):
        return None
    if payload.get("type") != "event":
        return None
    if payload.get("device") != "xyz" or payload.get("event") != "home":
        return None
    return XyzHomeEvent(
        ok=_coerce_bool(payload.get("ok", False)),
        x_home=_coerce_bool(payload.get("x", payload.get("x_home", False))),
        y_home=_coerce_bool(payload.get("y", payload.get("y_home", False))),
        z1_home=_coerce_bool(payload.get("z1", payload.get("z1_home", False))),
        z2_home=_coerce_bool(payload.get("z2", payload.get("z2_home", False))),
    )


@dataclass(frozen=True)
class DensoStatusEvent:
    x_home: bool
    y_home: bool
    z1_home: bool
    z2_home: bool
    tof_mm: int
    slot: int
    roller_running: bool
    fault: bool

    @property
    def origin_switch_ok(self) -> bool:
        return self.x_home and self.y_home and self.z1_home and self.z2_home


def try_parse_denso_status_event(payload: dict) -> DensoStatusEvent | None:
    if not isinstance(payload, Mapping):
        return None
    if payload.get("type") != "event":
        return None
    if payload.get("device") != "denso" or payload.get("event") != "status":
        return None
    return DensoStatusEvent(
        x_home=_coerce_bool(payload.get("x_home", payload.get("x", False))),
        y_home=_coerce_bool(payload.get("y_home", payload.get("y", False))),
        z1_home=_coerce_bool(payload.get("z1_home", payload.get("z1", False))),
        z2_home=_coerce_bool(payload.get("z2_home", payload.get("z2", False))),
        tof_mm=_coerce_int(payload.get("tof_mm", 0)),
        slot=_coerce_int(payload.get("slot", 0)),
        roller_running=_coerce_bool(payload.get("roller_running", False)),
        fault=_coerce_bool(payload.get("fault", False)),
    )
