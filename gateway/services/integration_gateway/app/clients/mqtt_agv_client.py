from __future__ import annotations

import json
import threading
from typing import Protocol

from app.adapters.scheduler_v14 import AgvForwardRequest, SchedulerApiError
from app.core.agv_standard_protocol import (
    CHANNEL_ACKS,
    CHANNEL_COMMANDS,
    COMMAND_API_FORWARD,
    build_command_payload,
    parse_command_payload,
    topic_for,
)


class MqttTransport(Protocol):
    def publish(self, topic: str, payload: str) -> None:
        ...


class PahoMqttTransport:
    def __init__(self, *, host: str, port: int, username: str = "", password: str = ""):
        try:
            import paho.mqtt.client as mqtt
        except Exception as exc:
            raise RuntimeError(f"paho-mqtt is not available: {exc}") from exc
        self._client = mqtt.Client()
        if username:
            self._client.username_pw_set(username, password or None)
        self._client.connect(host, int(port), keepalive=30)
        self._client.loop_start()

    def publish(self, topic: str, payload: str) -> None:
        self._client.publish(topic, payload, qos=1)

    def subscribe_acks(self, callback) -> None:
        def on_message(client, userdata, msg):
            callback(msg.payload)

        self._client.on_message = on_message
        self._client.subscribe("agv/+/acks")

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()


class MqttAgvClient:
    def __init__(self, *, transport: MqttTransport, timeout_sec: float = 5.0):
        self.transport = transport
        self.timeout_sec = float(timeout_sec)
        self._condition = threading.Condition()
        self._acks: dict[str, dict] = {}

    def request(self, vehicle_id: str, forward_request: AgvForwardRequest) -> dict:
        command = build_command_payload(
            vehicle_id=vehicle_id,
            command=COMMAND_API_FORWARD,
            data={
                "method": forward_request.method,
                "path": forward_request.path,
                "body": forward_request.body,
            },
        )
        request_id = command["requestId"]
        payload = json.dumps(command, ensure_ascii=False, separators=(",", ":"))
        self.transport.publish(topic_for(vehicle_id, CHANNEL_COMMANDS), payload)

        with self._condition:
            self._condition.wait_for(lambda: request_id in self._acks, timeout=self.timeout_sec)
            ack = self._acks.pop(request_id, None)
        if ack is None:
            raise SchedulerApiError(503, "AGV_TIMEOUT", "AGV acknowledgement timed out")
        return _scheduler_payload_from_ack(ack)

    def handle_ack(self, payload: str | bytes | dict) -> None:
        ack = _decode_ack(payload)
        request_id = str(ack.get("requestId", ""))
        if not request_id:
            return
        with self._condition:
            self._acks[request_id] = ack
            self._condition.notify_all()

    def ack_topic(self, vehicle_id: str) -> str:
        return topic_for(vehicle_id, CHANNEL_ACKS)


def _decode_ack(payload: str | bytes | dict) -> dict:
    if isinstance(payload, dict):
        return payload
    raw = payload.decode("utf-8") if isinstance(payload, bytes) else str(payload)
    body = json.loads(raw)
    if not isinstance(body, dict):
        raise SchedulerApiError(500, "SYS_ERROR", "invalid AGV ack payload")
    return body


def _scheduler_payload_from_ack(ack: dict) -> dict:
    data = ack.get("data")
    if bool(ack.get("ok")) and isinstance(data, dict) and isinstance(data.get("payload"), dict):
        return data["payload"]
    if isinstance(data, dict) and isinstance(data.get("payload"), dict):
        return data["payload"]
    raise SchedulerApiError(
        503,
        str(ack.get("errorCode", "AGV_ERROR")),
        str(ack.get("errorMsg", "AGV command failed")),
    )
