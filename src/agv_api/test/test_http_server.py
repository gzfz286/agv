import http.client
import json
import threading

from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, ApiHttpServer, dispatch
from agv_api.models import ApiError
from agv_api.task_store import TaskStore


def _ctx():
    cabins = CabinStateStore()
    return ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore(vehicle_id="AGV-01", cabins=cabins),
    )


def _request(server, method, path, *, body=None, headers=None):
    host, port = server.server_address
    conn = http.client.HTTPConnection(host, port, timeout=2)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        return response.status, payload
    finally:
        conn.close()


def test_fleet_status_contains_disabled_virtual_cabin_8():
    status, payload = dispatch("GET", "/api/v1/agv/fleet/status", {}, None, _ctx())
    assert status == 200
    vehicle = payload["data"]["vehicles"][0]
    assert vehicle["cabins"][7]["loc"] == 8
    assert vehicle["cabins"][7]["disabled"] is True
    assert vehicle["pickupReadiness"]["details"]["xyzHomed"] is False


def test_create_task_endpoint_returns_task_id():
    ctx = _ctx()
    body = {
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001"}},
            {"id": "S2", "type": "PICK", "params": {"pointId": "DP001", "targetCabin": 1}},
        ],
    }
    status, payload = dispatch("POST", "/api/v1/agv/tasks", {}, body, ctx)
    assert status == 200
    assert payload["ok"] is True
    assert payload["data"]["stepCount"] == 2
    task_id = payload["data"]["taskId"]
    status, query = dispatch("GET", f"/api/v1/agv/tasks/{task_id}", {}, None, ctx)
    assert query["data"]["taskId"] == task_id


def test_create_task_endpoint_starts_ros_task_when_executor_configured():
    class FakeExecutor:
        def __init__(self):
            self.calls = []

        def start_task(self, payload, created, *, map_id, cabins):
            self.calls.append({
                "payload": payload,
                "created": created,
                "map_id": map_id,
                "cabins": cabins,
            })
            return {"rosService": "/start_task", "accepted": True, "detail": "task started"}

    ctx = _ctx()
    fake = FakeExecutor()
    ctx.task_executor = fake
    body = {
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "home"}}],
    }

    status, payload = dispatch("POST", "/api/v1/agv/tasks", {}, body, ctx)

    assert status == 200
    assert payload["message"] == "task started"
    assert payload["data"]["status"] == "RUNNING"
    assert payload["data"]["execution"]["rosService"] == "/start_task"
    assert fake.calls[0]["created"]["taskId"] == payload["data"]["taskId"]
    assert ctx.tasks.get_task(payload["data"]["taskId"])["status"] == "RUNNING"


def test_create_task_endpoint_clears_current_task_when_executor_rejects():
    class RejectingExecutor:
        def start_task(self, payload, created, *, map_id, cabins):
            raise ApiError(503, "ROS_SERVICE_UNAVAILABLE", "/start_task unavailable")

    ctx = _ctx()
    ctx.task_executor = RejectingExecutor()
    body = {
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "home"}}],
    }

    status, payload = dispatch("POST", "/api/v1/agv/tasks", {}, body, ctx)

    assert status == 503
    assert payload["errorCode"] == "ROS_SERVICE_UNAVAILABLE"
    assert ctx.tasks.current_task() is None


def test_stop_endpoint_cancels_running_task():
    ctx = _ctx()
    created = ctx.tasks.create_task({
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}],
    })
    ctx.tasks.start_task(created["taskId"])
    status, payload = dispatch("POST", "/api/v1/agv/task/stop", {}, {
        "taskId": created["taskId"], "vehicleId": "AGV-01", "reason": "manual"
    }, ctx)
    assert status == 200
    assert payload["data"]["status"] == "CANCELLED"


def test_http_handler_rejects_missing_bearer_token():
    server = ApiHttpServer("127.0.0.1", 0, _ctx())
    server.start()
    try:
        status, payload = _request(server, "GET", "/api/v1/agv/fleet/status")
    finally:
        server.stop()
    assert status == 401
    assert payload["ok"] is False
    assert payload["errorCode"] == "AUTH_FAILED"


def test_http_handler_returns_json_error_for_malformed_json():
    server = ApiHttpServer("127.0.0.1", 0, _ctx())
    server.start()
    try:
        status, payload = _request(
            server,
            "POST",
            "/api/v1/agv/tasks",
            body="{bad",
            headers={"Authorization": "Bearer dev-token"},
        )
    finally:
        server.stop()
    assert status == 400
    assert payload["ok"] is False
    assert payload["errorCode"] == "INVALID_JSON"


def test_dispatch_rejects_non_object_control_body():
    status, payload = dispatch("POST", "/api/v1/agv/task/stop", {}, [1], _ctx())
    assert status == 400
    assert payload["ok"] is False
    assert payload["errorCode"] == "INVALID_PARAM"


def test_http_server_stop_before_start_is_safe():
    server = ApiHttpServer("127.0.0.1", 0, _ctx())
    thread = threading.Thread(target=server.stop, daemon=True)
    thread.start()
    thread.join(timeout=1.0)
    assert not thread.is_alive()
