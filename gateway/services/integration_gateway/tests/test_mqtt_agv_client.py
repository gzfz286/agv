import sys
from pathlib import Path


SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from app.adapters.scheduler_v14 import AgvForwardRequest  # noqa: E402
from app.clients.mqtt_agv_client import MqttAgvClient  # noqa: E402
from app.core.agv_standard_protocol import build_ack_payload, parse_command_payload, topic_for  # noqa: E402


class InlineAckTransport:
    def __init__(self):
        self.published = []
        self.client = None

    def publish(self, topic, payload):
        self.published.append((topic, payload))
        command = parse_command_payload(payload)
        ack = build_ack_payload(
            vehicle_id=command.vehicle_id,
            request_id=command.request_id,
            ok=True,
            data={
                "status": 200,
                "payload": {
                    "ok": True,
                    "data": {"taskId": "TASK_2001"},
                    "message": "task created",
                    "timestamp": "2026-04-11T10:30:00Z",
                },
            },
            now="2026-04-11T10:30:01Z",
        )
        self.client.handle_ack(ack)


def test_mqtt_agv_client_publishes_api_forward_command_and_returns_scheduler_payload():
    transport = InlineAckTransport()
    client = MqttAgvClient(transport=transport, timeout_sec=0.2)
    transport.client = client

    payload = client.request(
        "AGV-01",
        AgvForwardRequest(
            method="POST",
            path="/api/v1/agv/tasks",
            body={
                "vehicleId": "AGV-01",
                "missionType": "MOVE_ONLY",
                "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}],
            },
        ),
    )

    topic, raw = transport.published[0]
    command = parse_command_payload(raw)
    assert topic == topic_for("AGV-01", "commands")
    assert command.command == "api.forward"
    assert command.data["method"] == "POST"
    assert command.data["path"] == "/api/v1/agv/tasks"
    assert payload["data"]["taskId"] == "TASK_2001"
