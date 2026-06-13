from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import time
from typing import Any

from .models import ApiError


@dataclass(frozen=True)
class SemanticPoint:
    point_id: str
    name: str
    x: float
    y: float
    theta: float
    position_tolerance_m: float = 0.20
    heading_tolerance_rad: float = 0.20


class SemanticPointResolver:
    def __init__(self, points: dict[str, SemanticPoint] | None = None, map_id: str = ""):
        self._points = dict(points or {})
        self.map_id = map_id
        self._aliases = {key.casefold(): key for key in self._points}

    @property
    def point_count(self) -> int:
        return len(self._points)

    @classmethod
    def from_file(cls, path: str | Path) -> "SemanticPointResolver":
        map_path = Path(path).expanduser()
        if not map_path.exists():
            raise ApiError(500, "SEMANTIC_MAP_NOT_FOUND", f"semantic map not found: {map_path}")
        try:
            import yaml

            with map_path.open("r", encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(500, "SEMANTIC_MAP_INVALID", f"failed to load semantic map: {exc}") from exc
        return cls.from_data(data)

    @classmethod
    def from_data(cls, data: dict[str, Any]) -> "SemanticPointResolver":
        points: dict[str, SemanticPoint] = {}
        for node in data.get("route_nodes", []) or []:
            point = _point_from_node(node)
            points[point.point_id] = point

        for dock in data.get("dock_points", []) or []:
            dock_id = str(dock.get("id", "")).strip()
            node_id = str(dock.get("node_id", "")).strip()
            if not dock_id or node_id not in points:
                continue
            base = points[node_id]
            points[dock_id] = SemanticPoint(
                point_id=dock_id,
                name=base.name,
                x=base.x,
                y=base.y,
                theta=base.theta,
                position_tolerance_m=float(dock.get("final_tolerance_m", base.position_tolerance_m)),
                heading_tolerance_rad=float(dock.get("final_tolerance_rad", base.heading_tolerance_rad)),
            )

        return cls(points=points, map_id=str(data.get("map_id", "")))

    def resolve(self, point_id: str) -> SemanticPoint:
        raw = str(point_id or "").strip()
        if not raw:
            raise ApiError(400, "BAD_POINT", "MOVE pointId is required")
        if not self._points:
            raise ApiError(400, "BAD_POINT", "semantic map has no API task points")
        key = self._points.get(raw)
        if key is not None:
            return key
        alias_key = self._aliases.get(raw.casefold())
        if alias_key is None and raw.casefold().startswith("p_"):
            alias_key = self._aliases.get(raw[2:].casefold())
        if alias_key is None:
            raise ApiError(400, "BAD_POINT", f"pointId not found in semantic map: {raw}")
        return self._points[alias_key]


class _SimplePose2D:
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0


class _SimpleAction:
    TYPE_CUSTOM = 99

    def __init__(self):
        self.type = self.TYPE_CUSTOM
        self.name = ""
        self.params_json = ""
        self.timeout_ms = 30000
        self.critical = False


class _SimpleWaypoint:
    def __init__(self):
        self.name = ""
        self.pose = _SimplePose2D()
        self.position_tolerance_m = 0.10
        self.heading_tolerance_rad = 0.10
        self.actions_on_arrival = []


class _SimpleTask:
    MODE_DELIVERY = 0
    MODE_CRUISE = 1
    FAIL_RETRY = 0
    FAIL_SKIP = 1
    FAIL_ABORT = 2

    def __init__(self):
        self.id = ""
        self.name = ""
        self.mode = self.MODE_DELIVERY
        self.waypoints = []
        self.cruise_loops = 1
        self.on_fail = self.FAIL_RETRY
        self.max_retries = 2
        self.map_id = ""


class SimpleMessageFactory:
    Task = _SimpleTask
    Waypoint = _SimpleWaypoint
    Action = _SimpleAction
    Pose2D = _SimplePose2D

    def task(self):
        return self.Task()

    def waypoint(self):
        return self.Waypoint()

    def action(self):
        return self.Action()

    def pose2d(self):
        return self.Pose2D()


class RosMessageFactory:
    def __init__(self):
        from agv_msgs.msg import Action, Task, Waypoint
        from geometry_msgs.msg import Pose2D

        self.Task = Task
        self.Waypoint = Waypoint
        self.Action = Action
        self.Pose2D = Pose2D

    def task(self):
        return self.Task()

    def waypoint(self):
        return self.Waypoint()

    def action(self):
        return self.Action()

    def pose2d(self):
        return self.Pose2D()


class RosTaskExecutor:
    def __init__(
        self,
        node,
        start_client,
        resolver: SemanticPointResolver,
        *,
        service_timeout_sec: float = 2.0,
        request_timeout_sec: float = 5.0,
        message_factory=None,
        start_service_type=None,
    ):
        if start_service_type is None:
            from agv_msgs.srv import StartTask

            start_service_type = StartTask
        self._node = node
        self._start_client = start_client
        self._resolver = resolver
        self._service_timeout_sec = service_timeout_sec
        self._request_timeout_sec = request_timeout_sec
        self._message_factory = message_factory or RosMessageFactory()
        self._start_service_type = start_service_type

    def start_task(self, payload: dict, created: dict, *, map_id: str, cabins=None) -> dict:
        if not self._start_client.wait_for_service(timeout_sec=self._service_timeout_sec):
            raise ApiError(503, "ROS_SERVICE_UNAVAILABLE", "/start_task service unavailable")

        task = build_start_task(
            payload,
            created,
            resolver=self._resolver,
            map_id=map_id,
            cabins=cabins,
            message_factory=self._message_factory,
        )
        request = self._start_service_type.Request()
        request.task = task
        future = self._start_client.call_async(request)

        deadline = time.monotonic() + self._request_timeout_sec
        while not future.done():
            if time.monotonic() >= deadline:
                raise ApiError(504, "ROS_SERVICE_TIMEOUT", "/start_task service timeout")
            time.sleep(0.02)

        try:
            response = future.result()
        except Exception as exc:
            raise ApiError(503, "ROS_SERVICE_FAILED", f"/start_task call failed: {exc}") from exc

        detail = str(getattr(response, "detail", "") or "")
        if not bool(getattr(response, "accepted", False)):
            raise ApiError(409, "TASK_REJECTED", detail or "task_manager rejected task")

        return {
            "rosService": "/start_task",
            "accepted": True,
            "detail": detail or "task started",
            "waypointCount": len(task.waypoints),
        }


def build_start_task(
    payload: dict,
    created: dict,
    *,
    resolver: SemanticPointResolver,
    map_id: str,
    cabins=None,
    message_factory=None,
):
    factory = message_factory or RosMessageFactory()
    task = factory.task()
    task.id = str(created.get("taskId", ""))
    mission_type = str(payload.get("missionType", ""))
    task.name = f"{mission_type} {task.id}".strip()
    task.mode = _constant(task, "MODE_DELIVERY", 0)
    task.cruise_loops = 1
    task.on_fail = _constant(task, "FAIL_RETRY", 0)
    task.max_retries = 2
    task.map_id = resolver.map_id or str(map_id or "")

    for step in payload.get("steps", []) or []:
        step_type = str(step.get("type", ""))
        params = step.get("params", {}) or {}
        if step_type == "MOVE":
            task.waypoints.append(_build_waypoint(factory, resolver.resolve(str(params.get("pointId", "")))))
        elif step_type == "PICK":
            _append_action(
                task,
                _build_cargo_action(
                    factory,
                    name="PICK",
                    action_name="denso.sequence.pickup",
                    slot=_resolve_pick_slot(params, cabins),
                    params=params,
                ),
            )
        elif step_type == "UNLOAD":
            _append_action(
                task,
                _build_cargo_action(
                    factory,
                    name="UNLOAD",
                    action_name="denso.sequence.unload",
                    slot=_resolve_unload_slot(params, cabins),
                    params=params,
                ),
            )

    if not task.waypoints:
        raise ApiError(400, "INVALID_STEP", "task requires at least one MOVE step")
    return task


def _point_from_node(node: dict[str, Any]) -> SemanticPoint:
    pose = node.get("pose", {}) or {}
    point_id = str(node.get("id", "")).strip()
    if not point_id:
        raise ApiError(500, "SEMANTIC_MAP_INVALID", "route node id is required")
    return SemanticPoint(
        point_id=point_id,
        name=str(node.get("name", point_id)),
        x=float(pose.get("x", 0.0)),
        y=float(pose.get("y", 0.0)),
        theta=float(pose.get("theta", 0.0)),
        position_tolerance_m=float(node.get("position_tolerance_m", 0.20)),
        heading_tolerance_rad=float(node.get("heading_tolerance_rad", 0.20)),
    )


def _build_waypoint(factory, point: SemanticPoint):
    waypoint = factory.waypoint()
    waypoint.name = point.point_id
    waypoint.pose = factory.pose2d()
    waypoint.pose.x = point.x
    waypoint.pose.y = point.y
    waypoint.pose.theta = point.theta
    waypoint.position_tolerance_m = point.position_tolerance_m
    waypoint.heading_tolerance_rad = point.heading_tolerance_rad
    return waypoint


def _build_cargo_action(factory, *, name: str, action_name: str, slot: int, params: dict):
    action = factory.action()
    action.type = _constant(action, "TYPE_CUSTOM", 99)
    action.name = name
    payload = dict(params)
    payload["action"] = action_name
    payload["slot"] = slot
    action.params_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    action.timeout_ms = _optional_int(params.get("timeoutMs", params.get("timeout_ms")), "timeoutMs") or 60000
    action.critical = True
    return action


def _append_action(task, action) -> None:
    if not task.waypoints:
        raise ApiError(400, "INVALID_STEP", f"{action.name} requires a previous MOVE step")
    task.waypoints[-1].actions_on_arrival.append(action)


def _resolve_pick_slot(params: dict, cabins) -> int:
    target = _optional_int(params.get("targetCabin"), "targetCabin")
    if target is not None:
        return target
    if cabins is None:
        raise ApiError(400, "INVALID_PARAM", "PICK targetCabin is required for execution")
    return cabins.require_pick_target(None)


def _resolve_unload_slot(params: dict, cabins) -> int:
    source = _optional_int(params.get("sourceCabin"), "sourceCabin")
    if source is not None:
        return source
    if cabins is None:
        raise ApiError(400, "INVALID_PARAM", "UNLOAD sourceCabin is required for execution")
    rfid = params.get("rfid")
    return cabins.find_unload_source(None, str(rfid) if rfid is not None else None)


def _optional_int(value, field_name: str) -> int | None:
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


def _constant(obj, name: str, default: int) -> int:
    return int(getattr(obj, name, default))
