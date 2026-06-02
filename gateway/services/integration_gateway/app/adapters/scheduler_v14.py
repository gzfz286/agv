from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
import urllib.parse


MISSION_SAMPLE_IN = "SAMPLE_IN"
MISSION_SAMPLE_OUT = "SAMPLE_OUT"
MISSION_MOVE_ONLY = "MOVE_ONLY"

STEP_MOVE = "MOVE"
STEP_PICK = "PICK"
STEP_UNLOAD = "UNLOAD"

VALID_MISSION_TYPES = {MISSION_SAMPLE_IN, MISSION_SAMPLE_OUT, MISSION_MOVE_ONLY}
VALID_STEP_TYPES = {STEP_MOVE, STEP_PICK, STEP_UNLOAD}
VALID_PRIORITIES = {"LOW", "NORMAL", "HIGH"}
VALID_LAYERS = {"UPPER", "LOWER", "NONE"}
FINISHED_TASK_STATES = {"DONE", "CANCELLED", "ERROR"}


class SchedulerApiError(ValueError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = int(status)
        self.code = str(code)
        self.message = str(message)


@dataclass(frozen=True)
class SchedulerStep:
    id: str
    type: str
    params: dict[str, Any]


@dataclass(frozen=True)
class SchedulerTask:
    vehicle_id: str
    mission_type: str
    priority: str
    steps: tuple[SchedulerStep, ...]


@dataclass(frozen=True)
class AgvForwardRequest:
    method: str
    path: str
    body: dict[str, Any] | None = None


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ok_response(data: dict[str, Any], message: str = "success", *, now: str | None = None) -> dict[str, Any]:
    return {
        "ok": True,
        "data": data,
        "message": message,
        "timestamp": now or utc_now(),
    }


def error_response(error_code: str, error_msg: str, *, now: str | None = None) -> dict[str, Any]:
    return {
        "ok": False,
        "errorCode": str(error_code),
        "errorMsg": str(error_msg),
        "timestamp": now or utc_now(),
    }


def parse_task_request(payload: dict[str, Any], *, expected_vehicle_id: str | None = None) -> SchedulerTask:
    if not isinstance(payload, dict):
        raise SchedulerApiError(400, "INVALID_PARAM", "request body must be an object")

    vehicle_id = _require_text(payload, "vehicleId")
    if expected_vehicle_id is not None and vehicle_id != expected_vehicle_id:
        raise SchedulerApiError(404, "VEHICLE_NOT_FOUND", "vehicle not found")

    mission_type = _require_text(payload, "missionType")
    if mission_type not in VALID_MISSION_TYPES:
        raise SchedulerApiError(400, "INVALID_PARAM", "missionType is invalid")

    priority = str(payload.get("priority", "NORMAL")).strip() or "NORMAL"
    if priority not in VALID_PRIORITIES:
        raise SchedulerApiError(400, "INVALID_PARAM", "priority is invalid")

    raw_steps = payload.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise SchedulerApiError(400, "INVALID_STEP", "steps must be a non-empty array")

    steps = tuple(_parse_step(step, index) for index, step in enumerate(raw_steps))
    _validate_step_combination(mission_type, steps)

    return SchedulerTask(
        vehicle_id=vehicle_id,
        mission_type=mission_type,
        priority=priority,
        steps=steps,
    )


def to_agv_task_payload(task: SchedulerTask) -> dict[str, Any]:
    return {
        "vehicleId": task.vehicle_id,
        "missionType": task.mission_type,
        "priority": task.priority,
        "steps": [
            {
                "id": step.id,
                "type": step.type,
                "params": dict(step.params),
            }
            for step in task.steps
        ],
    }


def build_task_control_payload(
    payload: dict[str, Any],
    *,
    expected_vehicle_id: str | None = None,
    include_reason: bool = False,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise SchedulerApiError(400, "INVALID_PARAM", "request body must be an object")

    vehicle_id = _require_text(payload, "vehicleId")
    if expected_vehicle_id is not None and vehicle_id != expected_vehicle_id:
        raise SchedulerApiError(404, "VEHICLE_NOT_FOUND", "vehicle not found")

    task_id = _require_text(payload, "taskId")
    result = {"taskId": task_id, "vehicleId": vehicle_id}
    if include_reason:
        result["reason"] = str(payload.get("reason", ""))
    return result


def build_agv_forward_request(
    method: str,
    path: str,
    body: dict[str, Any] | None,
    *,
    expected_vehicle_id: str | None = None,
) -> AgvForwardRequest:
    normalized_method = str(method).upper()
    normalized_path = urllib.parse.urlparse(str(path)).path

    if normalized_method == "GET":
        return _build_get_forward_request(normalized_path, expected_vehicle_id=expected_vehicle_id)

    if normalized_method != "POST":
        raise SchedulerApiError(404, "NOT_FOUND", "resource not found")
    payload = body if body is not None else {}
    if not isinstance(payload, dict):
        raise SchedulerApiError(400, "INVALID_PARAM", "request body must be an object")

    if normalized_path == "/api/v1/agv/tasks":
        task = parse_task_request(payload, expected_vehicle_id=expected_vehicle_id)
        return AgvForwardRequest("POST", normalized_path, to_agv_task_payload(task))
    if normalized_path == "/api/v1/agv/task/pause":
        return AgvForwardRequest(
            "POST",
            normalized_path,
            build_task_control_payload(payload, expected_vehicle_id=expected_vehicle_id),
        )
    if normalized_path == "/api/v1/agv/task/resume":
        return AgvForwardRequest(
            "POST",
            normalized_path,
            build_task_control_payload(payload, expected_vehicle_id=expected_vehicle_id),
        )
    if normalized_path == "/api/v1/agv/task/stop":
        return AgvForwardRequest(
            "POST",
            normalized_path,
            build_task_control_payload(payload, expected_vehicle_id=expected_vehicle_id, include_reason=True),
        )

    vehicle_id = _vehicle_id_from_path(normalized_path, suffix="/reset-cargo-state")
    if vehicle_id is not None:
        _validate_expected_vehicle(vehicle_id, expected_vehicle_id)
        return AgvForwardRequest("POST", normalized_path, dict(payload))

    raise SchedulerApiError(404, "NOT_FOUND", "resource not found")


def _parse_step(step: Any, index: int) -> SchedulerStep:
    if not isinstance(step, dict):
        raise SchedulerApiError(400, "INVALID_PARAM", "step must be an object")

    step_id = str(step.get("id", f"S{index + 1}")).strip() or f"S{index + 1}"
    step_type = _require_text(step, "type")
    if step_type not in VALID_STEP_TYPES:
        raise SchedulerApiError(400, "INVALID_STEP", "step type is invalid")

    params = step.get("params", {})
    if not isinstance(params, dict):
        raise SchedulerApiError(400, "INVALID_PARAM", "step params must be an object")

    return SchedulerStep(id=step_id, type=step_type, params=_parse_step_params(step_type, params))


def _parse_step_params(step_type: str, params: dict[str, Any]) -> dict[str, Any]:
    point_id = _require_text(params, "pointId")
    normalized: dict[str, Any] = {
        "pointId": point_id,
        "layer": _normalize_layer(params.get("layer", "NONE")),
    }

    if step_type == STEP_PICK:
        target = _optional_cabin(params.get("targetCabin"), "targetCabin")
        if target is not None:
            normalized["targetCabin"] = target
    elif step_type == STEP_UNLOAD:
        normalized["rfid"] = _require_text(params, "rfid")
        source = _optional_cabin(params.get("sourceCabin"), "sourceCabin")
        if source is not None:
            normalized["sourceCabin"] = source

    return normalized


def _validate_step_combination(mission_type: str, steps: tuple[SchedulerStep, ...]) -> None:
    step_types = [step.type for step in steps]
    if step_types.count(STEP_PICK) > 1 or step_types.count(STEP_UNLOAD) > 1:
        raise SchedulerApiError(400, "INVALID_STEP", "only one PICK or UNLOAD step is allowed")
    if STEP_PICK in step_types and STEP_UNLOAD in step_types:
        raise SchedulerApiError(400, "INVALID_STEP", "PICK and UNLOAD cannot be in one task")

    if mission_type == MISSION_SAMPLE_IN:
        if STEP_PICK not in step_types or any(step_type not in {STEP_MOVE, STEP_PICK} for step_type in step_types):
            raise SchedulerApiError(400, "INVALID_STEP", "SAMPLE_IN requires MOVE/PICK")
    elif mission_type == MISSION_SAMPLE_OUT:
        if STEP_UNLOAD not in step_types or any(step_type not in {STEP_MOVE, STEP_UNLOAD} for step_type in step_types):
            raise SchedulerApiError(400, "INVALID_STEP", "SAMPLE_OUT requires MOVE/UNLOAD")
    elif mission_type == MISSION_MOVE_ONLY:
        if any(step_type != STEP_MOVE for step_type in step_types):
            raise SchedulerApiError(400, "INVALID_STEP", "MOVE_ONLY only allows MOVE")


def _normalize_layer(value: Any) -> str:
    layer = str(value).strip() or "NONE"
    if layer not in VALID_LAYERS:
        raise SchedulerApiError(400, "INVALID_LAYER", "layer is invalid")
    return layer


def _optional_cabin(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise SchedulerApiError(400, "INVALID_PARAM", f"{field_name} must be an integer")
    if isinstance(value, int):
        cabin = value
    elif isinstance(value, str):
        text = value.strip()
        digits = text[1:] if text.startswith("-") else text
        if not digits.isdigit():
            raise SchedulerApiError(400, "INVALID_PARAM", f"{field_name} must be an integer")
        cabin = int(text)
    else:
        raise SchedulerApiError(400, "INVALID_PARAM", f"{field_name} must be an integer")

    if cabin == 8:
        raise SchedulerApiError(400, "CABIN_DISABLED", "cabin is disabled")
    if cabin < 1 or cabin > 7:
        raise SchedulerApiError(400, "INVALID_PARAM", f"{field_name} must be 1-7")
    return cabin


def _require_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    text = "" if value is None else str(value).strip()
    if not text:
        raise SchedulerApiError(400, "INVALID_PARAM", f"{key} is required")
    return text


def _build_get_forward_request(path: str, *, expected_vehicle_id: str | None) -> AgvForwardRequest:
    if path in {
        "/api/v1/agv/map",
        "/api/v1/agv/map/geometry",
        "/api/v1/agv/map/dock-points",
        "/api/v1/agv/fleet/status",
    }:
        return AgvForwardRequest("GET", path, None)

    vehicle_id = _vehicle_id_from_path(path, suffix="/status")
    if vehicle_id is not None:
        _validate_expected_vehicle(vehicle_id, expected_vehicle_id)
        return AgvForwardRequest("GET", path, None)

    if path.startswith("/api/v1/agv/tasks/") and len(path) > len("/api/v1/agv/tasks/"):
        return AgvForwardRequest("GET", path, None)

    raise SchedulerApiError(404, "NOT_FOUND", "resource not found")


def _vehicle_id_from_path(path: str, *, suffix: str) -> str | None:
    prefix = "/api/v1/agv/vehicles/"
    if not path.startswith(prefix) or not path.endswith(suffix):
        return None
    vehicle_id = path[len(prefix) : -len(suffix)]
    if not vehicle_id or "/" in vehicle_id:
        return None
    return vehicle_id


def _validate_expected_vehicle(vehicle_id: str, expected_vehicle_id: str | None) -> None:
    if expected_vehicle_id is not None and vehicle_id != expected_vehicle_id:
        raise SchedulerApiError(404, "VEHICLE_NOT_FOUND", "vehicle not found")
