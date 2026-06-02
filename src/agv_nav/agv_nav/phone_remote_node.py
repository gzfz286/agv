from __future__ import annotations

import json
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String
from std_srvs.srv import SetBool

from .phone_remote_core import (
    PhoneRemoteCommand,
    PhoneRemoteConfig,
    evaluate_phone_remote,
)


class PhoneRemoteNode(Node):
    def __init__(self) -> None:
        super().__init__("phone_remote_node")
        self._enabled = bool(self.declare_parameter("enabled", False).value)
        self._bind_host = str(self.declare_parameter("bind_host", "0.0.0.0").value)
        self._port = int(self.declare_parameter("port", 8088).value)
        self._publish_hz = max(1.0, float(self.declare_parameter("publish_hz", 20.0).value))
        self._cfg = PhoneRemoteConfig(
            command_timeout_s=float(
                self.declare_parameter("command_timeout_s", 0.50).value
            ),
            max_linear_mps=float(self.declare_parameter("max_linear_mps", 0.12).value),
            max_angular_rps=float(self.declare_parameter("max_angular_rps", 0.35).value),
        )
        self._lock = threading.Lock()
        self._command = PhoneRemoteCommand()
        self._last_command_s: float | None = None
        self._last_state = "disabled" if not self._enabled else "stale"

        latched_qos = QoSProfile(depth=1)
        latched_qos.reliability = ReliabilityPolicy.RELIABLE
        latched_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self._enabled_pub = self.create_publisher(Bool, "phone_remote/enabled", latched_qos)
        self._status_pub = self.create_publisher(String, "phone_remote/status", 10)
        self._cmd_pub = self.create_publisher(Twist, "cmd_vel_nav", 10)
        self._enable_srv = self.create_service(
            SetBool,
            "set_phone_remote_enabled",
            self._on_set_enabled,
        )

        self._server = ThreadingHTTPServer(
            (self._bind_host, self._port),
            self._make_handler(),
        )
        self._server_thread = threading.Thread(
            target=self._server.serve_forever,
            daemon=True,
        )
        self._server_thread.start()
        self.create_timer(1.0 / self._publish_hz, self._tick)
        self._publish_enabled()
        self._publish_status()
        self.get_logger().info(
            f"phone_remote_node started on {self._bind_host}:{self._port}"
        )

    def destroy_node(self) -> bool:
        self._server.shutdown()
        self._server.server_close()
        if self._server_thread.is_alive():
            self._server_thread.join(timeout=1.0)
        return super().destroy_node()

    def _make_handler(self):
        node = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/" or self.path.startswith("/index.html"):
                    self._send_text(_REMOTE_HTML, "text/html; charset=utf-8")
                    return
                if self.path.startswith("/api/status"):
                    self._send_json(node._status_dict())
                    return
                self.send_error(HTTPStatus.NOT_FOUND)

            def do_POST(self) -> None:
                if self.path.startswith("/api/cmd"):
                    payload = self._read_json()
                    node._set_command(
                        linear_x=float(payload.get("linear_x", 0.0) or 0.0),
                        angular_z=float(payload.get("angular_z", 0.0) or 0.0),
                        active=bool(payload.get("active", False)),
                    )
                    self._send_json(node._status_dict())
                    return
                if self.path.startswith("/api/stop"):
                    node._set_command(linear_x=0.0, angular_z=0.0, active=False)
                    self._send_json(node._status_dict())
                    return
                self.send_error(HTTPStatus.NOT_FOUND)

            def log_message(self, _format: str, *_args) -> None:
                return

            def _read_json(self) -> dict:
                length = int(self.headers.get("content-length", "0") or "0")
                if length <= 0:
                    return {}
                raw = self.rfile.read(min(length, 4096))
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return {}
                return data if isinstance(data, dict) else {}

            def _send_json(self, payload: dict) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("content-type", "application/json; charset=utf-8")
                self.send_header("content-length", str(len(body)))
                self.send_header("cache-control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _send_text(self, text: str, content_type: str) -> None:
                body = text.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("content-type", content_type)
                self.send_header("content-length", str(len(body)))
                self.send_header("cache-control", "no-store")
                self.end_headers()
                self.wfile.write(body)

        return Handler

    def _on_set_enabled(self, request: SetBool.Request, response: SetBool.Response) -> SetBool.Response:
        with self._lock:
            self._enabled = bool(request.data)
            self._command = PhoneRemoteCommand()
            self._last_command_s = None
            self._last_state = "stale" if self._enabled else "disabled"
        self._publish_zero()
        self._publish_enabled()
        self._publish_status()
        response.success = True
        response.message = (
            f"phone remote enabled on port {self._port}"
            if self._enabled
            else "phone remote disabled"
        )
        return response

    def _set_command(self, *, linear_x: float, angular_z: float, active: bool) -> None:
        with self._lock:
            self._command = PhoneRemoteCommand(
                linear_x=linear_x,
                angular_z=angular_z,
                active=active,
            )
            self._last_command_s = self._now_s()

    def _tick(self) -> None:
        with self._lock:
            enabled = self._enabled
            command = self._command
            last_command_s = self._last_command_s
        if not enabled:
            self._last_state = "disabled"
            return
        decision = evaluate_phone_remote(
            command,
            enabled=enabled,
            last_command_s=last_command_s,
            now_s=self._now_s(),
            config=self._cfg,
        )
        self._last_state = decision.state
        self._publish_twist(decision.linear_x, decision.angular_z)
        self._publish_status()

    def _publish_zero(self) -> None:
        self._publish_twist(0.0, 0.0)

    def _publish_twist(self, linear_x: float, angular_z: float) -> None:
        msg = Twist()
        msg.linear.x = float(linear_x)
        msg.angular.z = float(angular_z)
        self._cmd_pub.publish(msg)

    def _publish_enabled(self) -> None:
        msg = Bool()
        msg.data = bool(self._enabled)
        self._enabled_pub.publish(msg)

    def _publish_status(self) -> None:
        msg = String()
        msg.data = json.dumps(self._status_dict(), ensure_ascii=False)
        self._status_pub.publish(msg)

    def _status_dict(self) -> dict[str, object]:
        with self._lock:
            return {
                "enabled": bool(self._enabled),
                "state": self._last_state,
                "port": self._port,
                "max_linear_mps": self._cfg.max_linear_mps,
                "max_angular_rps": self._cfg.max_angular_rps,
                "command_timeout_s": self._cfg.command_timeout_s,
            }

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds / 1_000_000_000.0


_REMOTE_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>AGV 手机遥控</title>
<style>
body{margin:0;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#0f172a;color:#f8fafc;touch-action:none}
main{max-width:520px;margin:0 auto;padding:18px}
h1{font-size:24px;margin:8px 0 4px}
.status{color:#cbd5e1;margin-bottom:18px}
.pad{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;align-items:center}
button{height:96px;border:0;border-radius:14px;background:#1d4ed8;color:white;font-size:22px;font-weight:700;touch-action:none}
button.stop{background:#dc2626}
button.side{background:#334155}
button:active{filter:brightness(1.22)}
.hint{margin-top:18px;color:#cbd5e1;line-height:1.5}
</style>
</head>
<body>
<main>
<h1>AGV 手机遥控</h1>
<div class="status" id="status">连接中...</div>
<div class="pad">
  <div></div><button data-v="0.10" data-w="0">前进</button><div></div>
  <button class="side" data-v="0" data-w="0.32">左转</button>
  <button class="stop" id="stop">停止</button>
  <button class="side" data-v="0" data-w="-0.32">右转</button>
  <div></div><button data-v="-0.08" data-w="0">后退</button><div></div>
</div>
<div class="hint">请先在 AGV 设置页开启“手机 WiFi 遥控”。按钮按住才运动，松开或断网会自动停车。</div>
</main>
<script>
let timer = null;
const statusEl = document.getElementById('status');
async function send(v, w, active) {
  await fetch('/api/cmd', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({linear_x:v, angular_z:w, active:active})
  }).catch(()=>{});
}
function hold(v, w) {
  release();
  send(v, w, true);
  timer = setInterval(()=>send(v, w, true), 100);
}
function release() {
  if (timer) clearInterval(timer);
  timer = null;
  fetch('/api/stop', {method:'POST'}).catch(()=>{});
}
for (const btn of document.querySelectorAll('button[data-v]')) {
  const v = Number(btn.dataset.v);
  const w = Number(btn.dataset.w);
  btn.addEventListener('pointerdown', e => { e.preventDefault(); hold(v, w); });
  btn.addEventListener('pointerup', release);
  btn.addEventListener('pointercancel', release);
  btn.addEventListener('pointerleave', release);
}
document.getElementById('stop').addEventListener('click', release);
window.addEventListener('blur', release);
async function refresh() {
  try {
    const r = await fetch('/api/status', {cache:'no-store'});
    const s = await r.json();
    statusEl.textContent = s.enabled ? `已开启 · ${s.state}` : '设置页未开启';
  } catch (e) {
    statusEl.textContent = '连接中断';
  }
}
setInterval(refresh, 500);
refresh();
</script>
</body>
</html>
"""


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = PhoneRemoteNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
