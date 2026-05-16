from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, dispatch
from agv_api.task_store import TaskStore


def _ctx():
    cabins = CabinStateStore()
    return ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore(vehicle_id="AGV-01", cabins=cabins),
    )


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
