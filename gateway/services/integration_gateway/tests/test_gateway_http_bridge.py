import sys
from pathlib import Path

import pytest


SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from app.server.gateway_http import GatewayContext, dispatch_scheduler_http  # noqa: E402


class FakeAgvClient:
    def __init__(self):
        self.calls = []

    def request(self, vehicle_id, forward_request):
        self.calls.append((vehicle_id, forward_request))
        if forward_request.method == "GET":
            return {
                "ok": True,
                "data": {"vehicleId": vehicle_id, "currentTask": None},
                "message": "query ok",
                "timestamp": "2026-04-11T10:30:00Z",
            }
        return {
            "ok": True,
            "data": {"taskId": "TASK_2001", "vehicleId": vehicle_id, "stepCount": 1},
            "message": "task created",
            "timestamp": "2026-04-11T10:30:00Z",
        }


def test_scheduler_http_task_is_validated_then_forwarded_to_agv_standard_client():
    agv = FakeAgvClient()
    ctx = GatewayContext(default_vehicle_id="AGV-01", agv_client=agv)

    status, payload = dispatch_scheduler_http(
        "POST",
        "/api/v1/agv/tasks",
        {
            "vehicleId": "AGV-01",
            "missionType": "MOVE_ONLY",
            "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}],
        },
        ctx,
    )

    assert status == 200
    assert payload["data"]["taskId"] == "TASK_2001"
    assert len(agv.calls) == 1
    vehicle_id, forward = agv.calls[0]
    assert vehicle_id == "AGV-01"
    assert forward.method == "POST"
    assert forward.path == "/api/v1/agv/tasks"
    assert forward.body["steps"][0]["params"] == {"pointId": "DP005", "layer": "NONE"}


def test_scheduler_http_rejects_invalid_task_before_forwarding():
    agv = FakeAgvClient()
    ctx = GatewayContext(default_vehicle_id="AGV-01", agv_client=agv)

    status, payload = dispatch_scheduler_http(
        "POST",
        "/api/v1/agv/tasks",
        {
            "vehicleId": "AGV-01",
            "missionType": "SAMPLE_IN",
            "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "BAD"}}],
        },
        ctx,
    )

    assert status == 400
    assert payload["ok"] is False
    assert payload["errorCode"] == "INVALID_LAYER"
    assert agv.calls == []


def test_scheduler_http_status_query_is_forwarded_through_gateway():
    agv = FakeAgvClient()
    ctx = GatewayContext(default_vehicle_id="AGV-01", agv_client=agv)

    status, payload = dispatch_scheduler_http("GET", "/api/v1/agv/vehicles/AGV-01/status", None, ctx)

    assert status == 200
    assert payload["data"]["vehicleId"] == "AGV-01"
    assert agv.calls[0][1].path == "/api/v1/agv/vehicles/AGV-01/status"


def test_scheduler_http_requires_agv_client():
    ctx = GatewayContext(default_vehicle_id="AGV-01", agv_client=None)

    status, payload = dispatch_scheduler_http("GET", "/api/v1/agv/fleet/status", None, ctx)

    assert status == 503
    assert payload["errorCode"] == "AGV_UNAVAILABLE"
