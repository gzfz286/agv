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


def test_malformed_payloads_raise_api_error_not_python_errors():
    store = _store()

    with pytest.raises(ApiError) as err:
        store.create_task(None)
    assert err.value.code == "INVALID_PARAM"

    with pytest.raises(ApiError) as err:
        store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [None]})
    assert err.value.code == "INVALID_PARAM"

    with pytest.raises(ApiError) as err:
        store.create_task({
            "vehicleId": "AGV-01",
            "missionType": "SAMPLE_IN",
            "steps": [{"id": "S1", "type": "PICK", "params": {"targetCabin": "abc"}}],
        })
    assert err.value.code == "INVALID_PARAM"

    with pytest.raises(ApiError) as err:
        store.create_task({
            "vehicleId": "AGV-01",
            "missionType": "SAMPLE_OUT",
            "steps": [{"id": "S1", "type": "UNLOAD", "params": {"sourceCabin": "bad"}}],
        })
    assert err.value.code == "INVALID_PARAM"


def test_stop_marks_running_step_cancelled_and_idle_steps_skipped():
    store = _store()
    created = store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
        {"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}},
        {"id": "S2", "type": "MOVE", "params": {"pointId": "DP006"}},
    ]})
    task_id = created["taskId"]

    store.start_task(task_id)
    store.stop(task_id, reason="manual")

    detail = store.get_task(task_id)
    assert detail["status"] == "CANCELLED"
    assert detail["currentStepId"] is None
    assert detail["steps"][0] == {"id": "S1", "type": "MOVE", "status": "CANCELLED"}
    assert detail["steps"][1] == {"id": "S2", "type": "MOVE", "status": "SKIPPED"}


def test_cabin_params_must_be_strict_integers():
    invalid_payloads = [
        {"vehicleId": "AGV-01", "missionType": "SAMPLE_IN", "steps": [
            {"id": "S1", "type": "PICK", "params": {"targetCabin": True}},
        ]},
        {"vehicleId": "AGV-01", "missionType": "SAMPLE_IN", "steps": [
            {"id": "S1", "type": "PICK", "params": {"targetCabin": 1.9}},
        ]},
        {"vehicleId": "AGV-01", "missionType": "SAMPLE_OUT", "steps": [
            {"id": "S1", "type": "UNLOAD", "params": {"sourceCabin": True}},
        ]},
        {"vehicleId": "AGV-01", "missionType": "SAMPLE_OUT", "steps": [
            {"id": "S1", "type": "UNLOAD", "params": {"sourceCabin": 1.9}},
        ]},
    ]

    for payload in invalid_payloads:
        store = _store()
        with pytest.raises(ApiError) as err:
            store.create_task(payload)
        assert err.value.code == "INVALID_PARAM"

    store = _store()
    task = store.create_task({"vehicleId": "AGV-01", "missionType": "SAMPLE_IN", "steps": [
        {"id": "S1", "type": "PICK", "params": {"targetCabin": "1"}},
    ]})
    assert task["stepCount"] == 1
