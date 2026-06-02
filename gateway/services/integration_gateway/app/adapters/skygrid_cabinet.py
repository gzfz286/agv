from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


TOPIC_PREFIX = "connector/robot/skygrid2"
COMMAND_TOPIC = "command"
COMMAND_ACK_TOPIC = "command_ack"
EVENTS_TOPIC = "events"
EVENTS_ACK_TOPIC = "events_ack"

METHOD_ROBOT_ARRIVED = "robot_arrived"
METHOD_PACKAGE_ARRIVED = "package_arrived"
METHOD_PACKAGE_LOAD_ROBOT = "package_load_robot"

_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    METHOD_ROBOT_ARRIVED: ("code", "grid", "order_no"),
    METHOD_PACKAGE_ARRIVED: ("code", "grid", "address_code"),
    METHOD_PACKAGE_LOAD_ROBOT: ("order_no", "status"),
}


class SkyGridProtocolError(ValueError):
    """Raised when a SkyGrid MQTT message does not match the expected contract."""


@dataclass(frozen=True)
class SkyGridMessage:
    topic: str
    channel: str
    device_id: str
    bid: str
    tid: str
    method: str
    data: dict[str, Any]
    timestamp: str
    raw: dict[str, Any]


def topic_for(device_id: str, channel: str) -> str:
    channel = str(channel).strip()
    if channel not in {COMMAND_TOPIC, COMMAND_ACK_TOPIC, EVENTS_TOPIC, EVENTS_ACK_TOPIC}:
        raise SkyGridProtocolError(f"unsupported topic channel: {channel}")
    dev = str(device_id).strip()
    if not dev:
        raise SkyGridProtocolError("device_id is required")
    return f"{TOPIC_PREFIX}/{dev}/{channel}"


def parse_skygrid_message(
    topic: str,
    payload: str | bytes | dict[str, Any],
    *,
    expected_device_id: str | None = None,
) -> SkyGridMessage:
    topic_device_id, channel = _parse_topic(topic)
    body = _decode_payload(payload)
    content = body.get("content")
    if not isinstance(content, dict):
        raise SkyGridProtocolError("missing content object")

    device_id = _require_text(content, "device_id")
    if device_id != topic_device_id:
        raise SkyGridProtocolError(f"device_id mismatch: topic={topic_device_id}, content={device_id}")
    if expected_device_id is not None and device_id != expected_device_id:
        raise SkyGridProtocolError(f"device_id mismatch: expected={expected_device_id}, content={device_id}")

    method = _require_text(content, "method")
    data = content.get("data")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise SkyGridProtocolError("content.data must be an object")
    _validate_method_data(method, data)

    return SkyGridMessage(
        topic=str(topic),
        channel=channel,
        device_id=device_id,
        bid=_require_text(content, "bid"),
        tid=_require_text(content, "tid"),
        method=method,
        data=dict(data),
        timestamp=str(content.get("timestamp", "")),
        raw=body,
    )


def build_robot_arrived_ack(
    *,
    device_id: str,
    bid: str,
    tid: str,
    code: int = 0,
    msg: str = "successed",
    timestamp: str | None = None,
) -> tuple[str, str]:
    return (
        topic_for(device_id, COMMAND_ACK_TOPIC),
        _json_dumps(
            _envelope(
                device_id=device_id,
                bid=bid,
                tid=tid,
                method=METHOD_ROBOT_ARRIVED,
                data={"code": int(code), "msg": str(msg)},
                timestamp=timestamp,
            )
        ),
    )


def build_package_arrived_ack(
    *,
    device_id: str,
    bid: str,
    tid: str,
    timestamp: str | None = None,
) -> tuple[str, str]:
    return (
        topic_for(device_id, EVENTS_ACK_TOPIC),
        _json_dumps(
            _envelope(
                device_id=device_id,
                bid=bid,
                tid=tid,
                method=METHOD_PACKAGE_ARRIVED,
                data={},
                timestamp=timestamp,
            )
        ),
    )


def build_package_load_robot_event(
    *,
    device_id: str,
    order_no: str,
    success: bool,
    bid: str | None = None,
    tid: str | None = None,
    timestamp: str | None = None,
) -> tuple[str, str]:
    return (
        topic_for(device_id, EVENTS_TOPIC),
        _json_dumps(
            _envelope(
                device_id=device_id,
                bid=bid or str(uuid4()),
                tid=tid or str(uuid4()),
                method=METHOD_PACKAGE_LOAD_ROBOT,
                data={"order_no": str(order_no), "status": 1 if success else 0},
                timestamp=timestamp,
            )
        ),
    )


def build_events_ack(
    *,
    device_id: str,
    bid: str,
    tid: str,
    method: str,
    timestamp: str | None = None,
) -> tuple[str, str]:
    return (
        topic_for(device_id, EVENTS_ACK_TOPIC),
        _json_dumps(
            _envelope(
                device_id=device_id,
                bid=bid,
                tid=tid,
                method=method,
                data={},
                timestamp=timestamp,
            )
        ),
    )


def _parse_topic(topic: str) -> tuple[str, str]:
    parts = str(topic).strip("/").split("/")
    expected_prefix = TOPIC_PREFIX.split("/")
    if len(parts) != len(expected_prefix) + 2 or parts[: len(expected_prefix)] != expected_prefix:
        raise SkyGridProtocolError(f"invalid SkyGrid topic: {topic}")
    device_id = parts[-2]
    channel = parts[-1]
    if channel not in {COMMAND_TOPIC, COMMAND_ACK_TOPIC, EVENTS_TOPIC, EVENTS_ACK_TOPIC}:
        raise SkyGridProtocolError(f"unsupported topic channel: {channel}")
    if not device_id:
        raise SkyGridProtocolError("topic device_id is required")
    return device_id, channel


def _decode_payload(payload: str | bytes | dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    raw = payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SkyGridProtocolError(f"invalid JSON payload: {exc.msg}") from exc
    if not isinstance(body, dict):
        raise SkyGridProtocolError("payload must be a JSON object")
    return body


def _require_text(content: dict[str, Any], key: str) -> str:
    value = content.get(key)
    if value is None or str(value).strip() == "":
        raise SkyGridProtocolError(f"missing content.{key}")
    return str(value)


def _validate_method_data(method: str, data: dict[str, Any]) -> None:
    required = _REQUIRED_FIELDS.get(method)
    if required is None:
        raise SkyGridProtocolError(f"unsupported method: {method}")
    for key in required:
        if key not in data:
            raise SkyGridProtocolError(f"missing data.{key}")
    if method in {METHOD_ROBOT_ARRIVED, METHOD_PACKAGE_ARRIVED}:
        _require_int(data, "code")
        _require_int(data, "grid")
    if method == METHOD_PACKAGE_LOAD_ROBOT:
        _require_int(data, "status")


def _require_int(data: dict[str, Any], key: str) -> None:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise SkyGridProtocolError(f"data.{key} must be an int")


def _envelope(
    *,
    device_id: str,
    bid: str,
    tid: str,
    method: str,
    data: dict[str, Any],
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "@context": {
            "description": "无人机控制命令",
            "standard": "MQTT协议预定义消息类型",
            "version": "1.0",
        },
        "content": {
            "bid": str(bid),
            "tid": str(tid),
            "device_id": str(device_id),
            "method": str(method),
            "data": data,
            "timestamp": timestamp or _utc_timestamp(),
        },
    }


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _json_dumps(body: dict[str, Any]) -> str:
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"))
