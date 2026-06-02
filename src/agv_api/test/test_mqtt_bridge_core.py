from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext
from agv_api.mqtt_bridge_core import handle_standard_command
from agv_api.standard_protocol import build_command_payload
from agv_api.task_store import TaskStore


def _ctx():
    cabins = CabinStateStore()
    return ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore("AGV-01", cabins),
    )


def test_handle_api_forward_command_dispatches_to_local_agv_api():
    payload = build_command_payload(
        vehicle_id="AGV-01",
        command="api.forward",
        data={
            "method": "POST",
            "path": "/api/v1/agv/tasks",
            "body": {
                "vehicleId": "AGV-01",
                "missionType": "MOVE_ONLY",
                "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005", "layer": "NONE"}}],
            },
        },
        request_id="req-1",
        now="2026-04-11T10:30:00Z",
    )

    ack = handle_standard_command(payload, _ctx(), expected_vehicle_id="AGV-01", now="2026-04-11T10:30:01Z")

    assert ack["ok"] is True
    assert ack["requestId"] == "req-1"
    assert ack["vehicleId"] == "AGV-01"
    assert ack["data"]["status"] == 200
    assert ack["data"]["payload"]["data"]["taskId"].startswith("TASK_")


def test_handle_api_forward_rejects_wrong_vehicle_before_dispatch():
    payload = build_command_payload(
        vehicle_id="AGV-02",
        command="api.forward",
        data={"method": "GET", "path": "/api/v1/agv/fleet/status"},
        request_id="req-2",
    )

    ack = handle_standard_command(payload, _ctx(), expected_vehicle_id="AGV-01")

    assert ack["ok"] is False
    assert ack["errorCode"] == "VEHICLE_NOT_FOUND"


def test_handle_standard_command_rejects_unsupported_command():
    payload = build_command_payload(
        vehicle_id="AGV-01",
        command="door.open",
        data={},
        request_id="req-3",
    )

    ack = handle_standard_command(payload, _ctx(), expected_vehicle_id="AGV-01")

    assert ack["ok"] is False
    assert ack["errorCode"] == "UNSUPPORTED_COMMAND"
