from __future__ import annotations

from copy import deepcopy
import threading

from .cabin_state import CabinStateStore
from .models import ApiError, utc_now


FINISHED = {"DONE", "CANCELLED", "ERROR"}
_ALLOWED_STEP_TYPES = {"MOVE", "PICK", "UNLOAD"}


class TaskStore:
    def __init__(self, vehicle_id: str, cabins: CabinStateStore):
        self.vehicle_id = vehicle_id
        self.cabins = cabins
        self._seq = 2000
        self._tasks: dict[str, dict] = {}
        self._lock = threading.RLock()

    def create_task(self, payload: dict, now: str | None = None) -> dict:
        if not isinstance(payload, dict):
            raise ApiError(400, "INVALID_PARAM", "payload must be an object")
        if payload.get("vehicleId") != self.vehicle_id:
            raise ApiError(404, "VEHICLE_NOT_FOUND", "vehicle not found")
        mission_type = str(payload.get("missionType", ""))
        steps = payload.get("steps")
        if not isinstance(steps, list) or not steps:
            raise ApiError(400, "INVALID_STEP", "steps must be a non-empty array")
        self._validate_steps(mission_type, steps)

        with self._lock:
            if self._current_task_unlocked() is not None:
                raise ApiError(400, "AGV_BUSY", "vehicle has unfinished task")

            self._seq += 1
            task_id = f"TASK_{self._seq}"
            task = {
                "taskId": task_id,
                "vehicleId": self.vehicle_id,
                "missionType": mission_type,
                "priority": payload.get("priority", "NORMAL"),
                "status": "IDLE",
                "progress": 0,
                "currentStepId": None,
                "steps": [
                    {
                        "id": str(step.get("id", f"S{idx + 1}")),
                        "type": step["type"],
                        "status": "IDLE",
                        "params": dict(step.get("params", {})),
                    }
                    for idx, step in enumerate(steps)
                ],
                "result": None,
                "createdAt": now or utc_now(),
                "startedAt": None,
                "completedAt": None,
                "errorCode": "",
                "errorMsg": "",
            }
            self._tasks[task_id] = task
            return {
                "taskId": task_id,
                "vehicleId": self.vehicle_id,
                "estimatedTime": 120,
                "stepCount": len(steps),
            }

    def _validate_steps(self, mission_type: str, steps: list[dict]) -> None:
        for step in steps:
            if not isinstance(step, dict):
                raise ApiError(400, "INVALID_PARAM", "step must be an object")

        step_types = [str(step.get("type", "")) for step in steps]
        if any(step_type not in _ALLOWED_STEP_TYPES for step_type in step_types):
            raise ApiError(400, "INVALID_STEP", "step type is invalid")
        if step_types.count("PICK") > 1 or step_types.count("UNLOAD") > 1:
            raise ApiError(400, "INVALID_STEP", "only one PICK or UNLOAD step is allowed")
        if "PICK" in step_types and "UNLOAD" in step_types:
            raise ApiError(400, "INVALID_STEP", "PICK and UNLOAD cannot be in one task")

        if mission_type == "SAMPLE_IN":
            if "PICK" not in step_types or any(step_type not in {"MOVE", "PICK"} for step_type in step_types):
                raise ApiError(400, "INVALID_STEP", "SAMPLE_IN requires MOVE/PICK")
        elif mission_type == "SAMPLE_OUT":
            if "UNLOAD" not in step_types or any(step_type not in {"MOVE", "UNLOAD"} for step_type in step_types):
                raise ApiError(400, "INVALID_STEP", "SAMPLE_OUT requires MOVE/UNLOAD")
        elif mission_type == "MOVE_ONLY":
            if any(step_type != "MOVE" for step_type in step_types):
                raise ApiError(400, "INVALID_STEP", "MOVE_ONLY only allows MOVE")
        else:
            raise ApiError(400, "INVALID_PARAM", "missionType is invalid")

        for step in steps:
            step_type = step.get("type")
            params = step.get("params", {})
            if not isinstance(params, dict):
                raise ApiError(400, "INVALID_PARAM", "step params must be an object")
            if step_type == "MOVE":
                if not params.get("pointId"):
                    raise ApiError(400, "BAD_POINT", "MOVE pointId is required")
            elif step_type == "PICK":
                target = self._optional_int(params.get("targetCabin"), "targetCabin")
                self.cabins.require_pick_target(target)
            elif step_type == "UNLOAD":
                source = self._optional_int(params.get("sourceCabin"), "sourceCabin")
                rfid = params.get("rfid")
                if source is None and not rfid:
                    raise ApiError(400, "INVALID_PARAM", "UNLOAD requires rfid or sourceCabin")
                if source is not None:
                    self._validate_source_cabin(source)

    def _optional_int(self, value, field_name: str) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ApiError(400, "INVALID_PARAM", f"{field_name} must be an integer")
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            text = value.strip()
            digits = text[1:] if text.startswith("-") else text
            if digits.isdigit():
                return int(text)
        raise ApiError(400, "INVALID_PARAM", f"{field_name} must be an integer")

    def _validate_source_cabin(self, source_cabin: int) -> None:
        if source_cabin == 8:
            raise ApiError(400, "CABIN_DISABLED", "cabin is disabled")
        if source_cabin < 1 or source_cabin > 7:
            raise ApiError(400, "INVALID_PARAM", "sourceCabin must be 1-7")

    def current_task(self) -> dict | None:
        with self._lock:
            return self._current_task_unlocked()

    def _current_task_unlocked(self) -> dict | None:
        for task in self._tasks.values():
            if task["status"] not in FINISHED:
                return task
        return None

    def get_task(self, task_id: str) -> dict:
        with self._lock:
            task = deepcopy(self._raw_task(task_id))
        for step in task["steps"]:
            step.pop("params", None)
        return task

    def start_task(self, task_id: str, now: str | None = None) -> dict:
        with self._lock:
            task = self._raw_task(task_id)
            if task["status"] != "IDLE":
                raise ApiError(400, "INVALID_STATE", "task cannot be started")
            task["status"] = "RUNNING"
            task["startedAt"] = now or utc_now()
            task["currentStepId"] = task["steps"][0]["id"]
            task["steps"][0]["status"] = "RUNNING"
            return {"taskId": task_id, "status": "RUNNING"}

    def pause(self, task_id: str) -> dict:
        with self._lock:
            task = self._raw_task(task_id)
            if task["status"] != "RUNNING":
                raise ApiError(400, "INVALID_STATE", "task cannot be paused")
            task["status"] = "PAUSED"
            return {"taskId": task_id, "status": "PAUSED"}

    def resume(self, task_id: str) -> dict:
        with self._lock:
            task = self._raw_task(task_id)
            if task["status"] != "PAUSED":
                raise ApiError(400, "INVALID_STATE", "task cannot be resumed")
            task["status"] = "RUNNING"
            return {"taskId": task_id, "status": "RUNNING"}

    def stop(self, task_id: str, reason: str = "") -> dict:
        with self._lock:
            task = self._raw_task(task_id)
            if task["status"] in FINISHED:
                raise ApiError(400, "INVALID_STATE", "task cannot be stopped")
            task["status"] = "CANCELLED"
            task["completedAt"] = utc_now()
            task["result"] = {"reason": reason}
            for step in task["steps"]:
                if step["status"] == "RUNNING":
                    step["status"] = "CANCELLED"
                elif step["status"] == "IDLE":
                    step["status"] = "SKIPPED"
            task["currentStepId"] = None
            return {"taskId": task_id, "status": "CANCELLED"}

    def vehicle_current_task_api(self) -> dict | None:
        with self._lock:
            task = self._current_task_unlocked()
            if task is None:
                return None
            return {
                "taskId": task["taskId"],
                "missionType": task["missionType"],
                "status": task["status"],
                "progress": task["progress"],
                "currentStepId": task["currentStepId"],
            }

    def _raw_task(self, task_id: str) -> dict:
        if task_id not in self._tasks:
            raise ApiError(404, "TASK_NOT_FOUND", "task not found")
        return self._tasks[task_id]
