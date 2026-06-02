from __future__ import annotations

import dataclasses
import http.server
import json
import threading
from typing import Protocol

from app.adapters.scheduler_v14 import (
    AgvForwardRequest,
    SchedulerApiError,
    build_agv_forward_request,
    error_response,
)


class AgvClient(Protocol):
    def request(self, vehicle_id: str, forward_request: AgvForwardRequest) -> dict:
        ...


@dataclasses.dataclass
class GatewayContext:
    default_vehicle_id: str
    agv_client: AgvClient | None


def dispatch_scheduler_http(
    method: str,
    path: str,
    body: dict | None,
    ctx: GatewayContext,
) -> tuple[int, dict]:
    try:
        if ctx.agv_client is None:
            raise SchedulerApiError(503, "AGV_UNAVAILABLE", "AGV client is not configured")
        forward = build_agv_forward_request(
            method,
            path,
            body,
            expected_vehicle_id=ctx.default_vehicle_id,
        )
        vehicle_id = _vehicle_for_forward(path, body, ctx.default_vehicle_id)
        return 200, ctx.agv_client.request(vehicle_id, forward)
    except SchedulerApiError as exc:
        return exc.status, error_response(exc.code, exc.message)
    except Exception as exc:
        return 500, error_response("SYS_ERROR", str(exc))


class GatewayHttpServer:
    def __init__(self, host: str, port: int, ctx: GatewayContext):
        context = ctx

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self._handle("GET")

            def do_POST(self):
                self._handle("POST")

            def _handle(self, method: str):
                body = None
                if method == "POST":
                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                        raw = self.rfile.read(length) if length > 0 else b"{}"
                        body = json.loads(raw.decode("utf-8") or "{}")
                    except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
                        self._send_json(400, error_response("INVALID_JSON", "invalid JSON body"))
                        return

                status, payload = dispatch_scheduler_http(method, self.path, body, context)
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
        if not self._started:
            self._thread.start()
            self._started = True

    def stop(self) -> None:
        if self._started:
            self._server.shutdown()
            self._thread.join(timeout=2.0)
            self._started = False
        self._server.server_close()


def _vehicle_for_forward(path: str, body: dict | None, default_vehicle_id: str) -> str:
    if isinstance(body, dict) and str(body.get("vehicleId", "")).strip():
        return str(body["vehicleId"]).strip()
    prefix = "/api/v1/agv/vehicles/"
    text = str(path).split("?", 1)[0]
    if text.startswith(prefix):
        tail = text[len(prefix):]
        return tail.split("/", 1)[0] or default_vehicle_id
    return default_vehicle_id
