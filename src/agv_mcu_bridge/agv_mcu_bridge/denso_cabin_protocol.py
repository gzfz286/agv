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


def build_slot_rpc(op: str, *, slot: int | None = None, speed: int | None = None) -> bytes:
    return _rpc("slot", op, id=slot, speed=speed)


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
