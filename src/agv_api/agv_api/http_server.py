from __future__ import annotations

import dataclasses
import http.server
import json
import threading
from typing import Protocol
import urllib.parse

from .cabin_state import CabinStateStore
from .models import ApiError, error_response, ok_response
from .task_store import TaskStore


class TaskExecutor(Protocol):
    def start_task(self, payload: dict, created: dict, *, map_id: str, cabins: CabinStateStore) -> dict:
        ...


@dataclasses.dataclass
class ApiContext:
    vehicle_id: str
    map_id: str
    cabins: CabinStateStore
    tasks: TaskStore
    bearer_token: str = "dev-token"
    position: dict | None = None
    battery: float = 0.0
    alarm: bool = False
    error_code: str = ""
    error_msg: str = ""
    xyz_homed: bool = False
    origin_switch_ok: bool = False
    laser_ready: bool = False
    door_open: bool = False
    tray_in_position: bool = False
    task_executor: TaskExecutor | None = None


def vehicle_status(ctx: ApiContext) -> dict:
    ready = (
        ctx.door_open
        and ctx.tray_in_position
        and ctx.xyz_homed
        and ctx.origin_switch_ok
        and ctx.laser_ready
    )
    return {
        "vehicleId": ctx.vehicle_id,
        "mapId": ctx.map_id,
        "position": ctx.position or {"x": 0.0, "y": 0.0, "angle": 0.0},
        "cabins": ctx.cabins.to_api_list(),
        "vehicle": {
            "state": "RUNNING" if ctx.tasks.current_task() else "IDLE",
            "battery": ctx.battery,
            "alarm": ctx.alarm,
            "errorCode": ctx.error_code,
            "errorMsg": ctx.error_msg,
        },
        "pickupReadiness": {
            "ready": bool(ready),
            "details": {
                "doorOpen": ctx.door_open,
                "trayInPosition": ctx.tray_in_position,
                "xyzHomed": ctx.xyz_homed,
                "originSwitchOk": ctx.origin_switch_ok,
                "laserReady": ctx.laser_ready,
            },
        },
        "cargoState": ctx.cabins.cargo_state(),
        "currentTask": ctx.tasks.vehicle_current_task_api(),
    }


def dispatch(
    method: str,
    path: str,
    headers: dict,
    body: dict | None,
    ctx: ApiContext,
) -> tuple[int, dict]:
    try:
        normalized_method = method.upper()
        normalized_path = urllib.parse.urlparse(path).path
        if normalized_method == "POST":
            if body is None:
                body = {}
            elif not isinstance(body, dict):
                raise ApiError(400, "INVALID_PARAM", "request body must be an object")
        return _dispatch(normalized_method, normalized_path, body or {}, ctx)
    except ApiError as exc:
        return exc.status, error_response(exc.code, exc.message)


def _dispatch(method: str, path: str, body: dict, ctx: ApiContext) -> tuple[int, dict]:
    if method == "GET" and path == "/api/v1/agv/map":
        return 200, ok_response({
            "mapId": ctx.map_id,
            "name": ctx.map_id,
            "coordinateSystem": "meter",
            "version": "dev",
            "assets": {},
        })

    if method == "GET" and path == "/api/v1/agv/map/geometry":
        return 200, ok_response({"mapId": ctx.map_id, "points": [], "edges": []})

    if method == "GET" and path == "/api/v1/agv/map/dock-points":
        return 200, ok_response({
            "mapId": ctx.map_id,
            "total": 0,
            "page": 1,
            "pageSize": 20,
            "items": [],
        })

    if method == "GET" and path == "/api/v1/agv/fleet/status":
        return 200, ok_response({"mapId": ctx.map_id, "vehicles": [vehicle_status(ctx)]})

    if method == "GET" and path == f"/api/v1/agv/vehicles/{ctx.vehicle_id}/status":
        return 200, ok_response(vehicle_status(ctx))

    if method == "POST" and path == "/api/v1/agv/tasks":
        created = ctx.tasks.create_task(body)
        if ctx.task_executor is None:
            return 200, ok_response(created, "task created")
        try:
            execution = ctx.task_executor.start_task(
                body,
                created,
                map_id=ctx.map_id,
                cabins=ctx.cabins,
            )
        except ApiError as exc:
            try:
                ctx.tasks.stop(created["taskId"], reason=exc.message)
            except ApiError:
                pass
            raise
        created.update(ctx.tasks.start_task(created["taskId"]))
        created["execution"] = execution
        return 200, ok_response(created, "task started")

    if method == "POST" and path == "/api/v1/agv/task/pause":
        return 200, ok_response(ctx.tasks.pause(str(body.get("taskId", ""))), "task paused")

    if method == "POST" and path == "/api/v1/agv/task/resume":
        return 200, ok_response(ctx.tasks.resume(str(body.get("taskId", ""))), "task resumed")

    if method == "POST" and path == "/api/v1/agv/task/stop":
        return 200, ok_response(
            ctx.tasks.stop(str(body.get("taskId", "")), reason=str(body.get("reason", ""))),
            "task stopped",
        )

    if method == "POST" and path == f"/api/v1/agv/vehicles/{ctx.vehicle_id}/reset-cargo-state":
        if ctx.tasks.current_task() is not None:
            raise ApiError(400, "TASK_IN_PROGRESS", "current task exists")
        data = ctx.cabins.reset_cargo_state(
            operator=str(body.get("operator", "")),
            reason=str(body.get("reason", "")),
        )
        data["vehicleId"] = ctx.vehicle_id
        return 200, ok_response(data, "cargo state reset")

    task_prefix = "/api/v1/agv/tasks/"
    if method == "GET" and path.startswith(task_prefix):
        return 200, ok_response(ctx.tasks.get_task(path[len(task_prefix):]))

    raise ApiError(404, "NOT_FOUND", "resource not found")


class ApiHttpServer:
    def __init__(self, host: str, port: int, ctx: ApiContext):
        self._ctx = ctx
        context = ctx

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self._handle("GET")

            def do_POST(self):
                self._handle("POST")

            def _handle(self, method: str):
                if context.bearer_token:
                    auth = self.headers.get("Authorization", "")
                    if auth != f"Bearer {context.bearer_token}":
                        self._send_json(401, error_response("AUTH_FAILED", "authentication failed"))
                        return

                body = None
                if method == "POST":
                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                        raw = self.rfile.read(length) if length > 0 else b"{}"
                        body = json.loads(raw.decode("utf-8") or "{}")
                    except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
                        self._send_json(400, error_response("INVALID_JSON", "invalid JSON body"))
                        return

                status, payload = dispatch(method, self.path, dict(self.headers), body, context)
                self._send_json(status, payload)

            def _send_json(self, status: int, payload: dict):
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, fmt, *args):
                return

        self._server = http.server.ThreadingHTTPServer((host, port), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._started = False

    @property
    def server_address(self):
        return self._server.server_address

    def start(self) -> None:
        if self._started:
            return
        self._thread.start()
        self._started = True

    def stop(self) -> None:
        if not self._started:
            self._server.server_close()
            return
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)
        self._started = False
