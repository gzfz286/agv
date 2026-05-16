import pytest

from agv_api.cabin_state import CabinStateStore
from agv_api.models import ApiError
from agv_api.task_store import TaskStore


def _store():
    return TaskStore(vehicle_id="AGV-01", cabins=CabinStateStore())


def test_sample_in_accepts_move_then_single_pick():
    store = _store()
    task = store.create_task({
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "priority": "NORMAL",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "UPPER"}},
            {"id": "S2", "type": "PICK", "params": {"pointId": "DP001", "targetCabin": 1}},
        ],
    }, now="2026-04-11T10:30:00Z")
    assert task["taskId"].startswith("TASK_")
    detail = store.get_task(task["taskId"])
    assert detail["status"] == "IDLE"
    assert detail["steps"][1] == {"id": "S2", "type": "PICK", "status": "IDLE"}


def test_busy_rejects_second_unfinished_task():
    store = _store()
    store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
        {"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}
    ]})
    with pytest.raises(ApiError) as err:
        store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP006"}}
        ]})
    assert err.value.code == "AGV_BUSY"


def test_rejects_pick_and_unload_in_same_task():
    store = _store()
    with pytest.raises(ApiError) as err:
        store.create_task({"vehicleId": "AGV-01", "missionType": "SAMPLE_IN", "steps": [
            {"id": "S1", "type": "PICK", "params": {"pointId": "DP001"}},
            {"id": "S2", "type": "UNLOAD", "params": {"pointId": "DP003", "rfid": "R1"}},
        ]})
    assert err.value.code == "INVALID_STEP"


def test_pause_resume_stop_state_transitions():
    store = _store()
    created = store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
        {"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}
    ]})
    task_id = created["taskId"]
    store.start_task(task_id, now="2026-04-11T10:31:00Z")
    assert store.pause(task_id)["status"] == "PAUSED"
    assert store.resume(task_id)["status"] == "RUNNING"
    assert store.stop(task_id, reason="用户手动取消")["status"] == "CANCELLED"
