import sys
from pathlib import Path

import pytest


SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from app.adapters.scheduler_v14 import (  # noqa: E402
    SchedulerApiError,
    build_agv_forward_request,
    build_task_control_payload,
    error_response,
    ok_response,
    parse_task_request,
    to_agv_task_payload,
)


def test_parse_sample_in_task_normalizes_steps_for_agv_forwarding():
    task = parse_task_request(
        {
            "vehicleId": "AGV-01",
            "missionType": "SAMPLE_IN",
            "priority": "HIGH",
            "steps": [
                {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "UPPER"}},
                {
                    "id": "S2",
                    "type": "PICK",
                    "params": {"pointId": "DP001", "targetCabin": "2"},
                },
            ],
        },
        expected_vehicle_id="AGV-01",
    )

    assert task.vehicle_id == "AGV-01"
    assert task.mission_type == "SAMPLE_IN"
    assert task.steps[1].params == {"pointId": "DP001", "layer": "NONE", "targetCabin": 2}
    assert to_agv_task_payload(task) == {
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "priority": "HIGH",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "UPPER"}},
            {"id": "S2", "type": "PICK", "params": {"pointId": "DP001", "layer": "NONE", "targetCabin": 2}},
        ],
    }


def test_parse_rejects_pick_and_unload_or_multiple_single_sample_steps():
    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {
                "vehicleId": "AGV-01",
                "missionType": "SAMPLE_IN",
                "steps": [
                    {"id": "S1", "type": "PICK", "params": {"pointId": "DP001"}},
                    {"id": "S2", "type": "UNLOAD", "params": {"pointId": "DP002", "rfid": "R1"}},
                ],
            }
        )
    assert err.value.code == "INVALID_STEP"

    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {
                "vehicleId": "AGV-01",
                "missionType": "SAMPLE_IN",
                "steps": [
                    {"id": "S1", "type": "PICK", "params": {"pointId": "DP001"}},
                    {"id": "S2", "type": "PICK", "params": {"pointId": "DP001"}},
                ],
            }
        )
    assert err.value.code == "INVALID_STEP"


def test_parse_rejects_invalid_layer_and_disabled_virtual_cabin():
    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {
                "vehicleId": "AGV-01",
                "missionType": "MOVE_ONLY",
                "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "MIDDLE"}}],
            }
        )
    assert err.value.code == "INVALID_LAYER"

    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {
                "vehicleId": "AGV-01",
                "missionType": "SAMPLE_IN",
                "steps": [{"id": "S1", "type": "PICK", "params": {"pointId": "DP001", "targetCabin": 8}}],
            }
        )
    assert err.value.code == "CABIN_DISABLED"


def test_parse_unload_requires_point_rfid_and_valid_source_cabin():
    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {
                "vehicleId": "AGV-01",
                "missionType": "SAMPLE_OUT",
                "steps": [{"id": "S1", "type": "UNLOAD", "params": {"pointId": "DP003", "sourceCabin": 2}}],
            }
        )
    assert err.value.code == "INVALID_PARAM"

    task = parse_task_request(
        {
            "vehicleId": "AGV-01",
            "missionType": "SAMPLE_OUT",
            "steps": [
                {
                    "id": "S1",
                    "type": "UNLOAD",
                    "params": {"pointId": "DP003", "layer": "LOWER", "rfid": "85465415", "sourceCabin": "2"},
                }
            ],
        }
    )
    assert task.steps[0].params == {
        "pointId": "DP003",
        "layer": "LOWER",
        "rfid": "85465415",
        "sourceCabin": 2,
    }


def test_parse_enforces_expected_vehicle_id():
    with pytest.raises(SchedulerApiError) as err:
        parse_task_request(
            {"vehicleId": "AGV-02", "missionType": "MOVE_ONLY", "steps": []},
            expected_vehicle_id="AGV-01",
        )
    assert err.value.status == 404
    assert err.value.code == "VEHICLE_NOT_FOUND"


def test_task_control_payload_requires_vehicle_and_task_id():
    payload = build_task_control_payload(
        {"taskId": "TASK_2001", "vehicleId": "AGV-01", "reason": "manual"},
        expected_vehicle_id="AGV-01",
        include_reason=True,
    )
    assert payload == {"taskId": "TASK_2001", "vehicleId": "AGV-01", "reason": "manual"}

    with pytest.raises(SchedulerApiError) as err:
        build_task_control_payload({"taskId": "", "vehicleId": "AGV-01"}, expected_vehicle_id="AGV-01")
    assert err.value.code == "INVALID_PARAM"


def test_build_agv_forward_request_validates_scheduler_task_before_forwarding():
    request = build_agv_forward_request(
        "POST",
        "/api/v1/agv/tasks",
        {
            "vehicleId": "AGV-01",
            "missionType": "MOVE_ONLY",
            "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}],
        },
        expected_vehicle_id="AGV-01",
    )

    assert request.method == "POST"
    assert request.path == "/api/v1/agv/tasks"
    assert request.body == {
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "priority": "NORMAL",
        "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005", "layer": "NONE"}}],
    }


def test_build_agv_forward_request_routes_status_and_control_paths():
    assert build_agv_forward_request(
        "GET",
        "/api/v1/agv/fleet/status?page=1",
        None,
        expected_vehicle_id="AGV-01",
    ).path == "/api/v1/agv/fleet/status"

    stop = build_agv_forward_request(
        "POST",
        "/api/v1/agv/task/stop",
        {"taskId": "TASK_2001", "vehicleId": "AGV-01", "reason": "manual"},
        expected_vehicle_id="AGV-01",
    )
    assert stop.path == "/api/v1/agv/task/stop"
    assert stop.body["reason"] == "manual"

    with pytest.raises(SchedulerApiError) as err:
        build_agv_forward_request("GET", "/api/v1/agv/unknown", None)
    assert err.value.status == 404
    assert err.value.code == "NOT_FOUND"


def test_response_helpers_match_scheduler_v14_envelope():
    assert ok_response({"taskId": "TASK_2001"}, "task created", now="2026-04-11T10:30:00Z") == {
        "ok": True,
        "data": {"taskId": "TASK_2001"},
        "message": "task created",
        "timestamp": "2026-04-11T10:30:00Z",
    }
    assert error_response("INVALID_PARAM", "bad request", now="2026-04-11T10:30:00Z") == {
        "ok": False,
        "errorCode": "INVALID_PARAM",
        "errorMsg": "bad request",
        "timestamp": "2026-04-11T10:30:00Z",
    }
