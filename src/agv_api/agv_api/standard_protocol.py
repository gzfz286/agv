from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


PROTOCOL = "agv-standard"
VERSION = "1.0"
COMMAND_API_FORWARD = "api.forward"
CHANNEL_COMMANDS = "commands"
CHANNEL_ACKS = "acks"
CHANNEL_STATUS = "status"
CHANNEL_EVENTS = "events"
CHANNELS = {CHANNEL_COMMANDS, CHANNEL_ACKS, CHANNEL_STATUS, CHANNEL_EVENTS}


class StandardProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class StandardCommand:
    request_id: str
    vehicle_id: str
    command: str
    data: dict[str, Any]
    raw: dict[str, Any]


def topic_for(vehicle_id: str, channel: str) -> str:
    vehicle = str(vehicle_id).strip()
    chan = str(channel).strip()
    if not vehicle:
        raise StandardProtocolError("vehicle_id is required")
    if chan not in CHANNELS:
        raise StandardProtocolError(f"unsupported channel: {chan}")
    return f"agv/{vehicle}/{chan}"


def build_command_payload(
    *,
    vehicle_id: str,
    command: str,
    data: dict[str, Any],
    request_id: str | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    return {
        "protocol": PROTOCOL,
        "version": VERSION,
        "requestId": request_id or str(uuid4()),
        "vehicleId": str(vehicle_id),
        "command": str(command),
        "data": dict(data),
        "timestamp": now or utc_now(),
    }


def parse_command_payload(payload: str | bytes | dict[str, Any]) -> StandardCommand:
    body = _decode(payload)
    if body.get("protocol") != PROTOCOL:
        raise StandardProtocolError("protocol mismatch")
    if body.get("version") != VERSION:
        raise StandardProtocolError("version mismatch")
    request_id = _require_text(body, "requestId")
    vehicle_id = _require_text(body, "vehicleId")
    command = _require_text(body, "command")
    data = body.get("data", {})
    if not isinstance(data, dict):
        raise StandardProtocolError("data must be an object")
    return StandardCommand(
        request_id=request_id,
        vehicle_id=vehicle_id,
        command=command,
        data=dict(data),
        raw=body,
    )


def build_ack_payload(
    *,
    vehicle_id: str,
    request_id: str,
    ok: bool,
    data: dict[str, Any] | None = None,
    error_code: str = "",
    error_msg: str = "",
    now: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "protocol": PROTOCOL,
        "version": VERSION,
        "requestId": str(request_id),
        "vehicleId": str(vehicle_id),
        "ok": bool(ok),
        "timestamp": now or utc_now(),
    }
    if ok:
        payload["data"] = data or {}
    else:
        payload["errorCode"] = str(error_code or "SYS_ERROR")
        payload["errorMsg"] = str(error_msg or "command failed")
    return payload


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _decode(payload: str | bytes | dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    raw = payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise StandardProtocolError(f"invalid JSON payload: {exc.msg}") from exc
    if not isinstance(body, dict):
        raise StandardProtocolError("payload must be a JSON object")
    return body


def _require_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    text = "" if value is None else str(value).strip()
    if not text:
        raise StandardProtocolError(f"{key} is required")
    return text
