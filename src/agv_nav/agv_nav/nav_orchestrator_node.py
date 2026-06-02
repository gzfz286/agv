"""Service-driven Nav2 orchestrator.

Two services bound to the UI:
  start_navigation  std_srvs/Trigger
      Spawns the Nav2 stack (planner + controller + bt_navigator + costmaps
      + behaviors + waypoint_follower + velocity_smoother) via agv_nav's
      navigation_with_depth_avoidance.launch.py with our params file.
  stop_navigation   std_srvs/Trigger
      SIGTERMs the whole subprocess tree.

Goals are accepted via the standard /goal_pose topic published by the UI
(see RosBridge::publishNavGoal). bt_navigator subscribes to that and runs
NavigateToPose. We do NOT need to start a map_server here because
slam_toolbox in localization mode (loaded via the slam orchestrator's
/load_map service) is the /map source.
"""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import threading
import time
from pathlib import Path

import rclpy
import yaml
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import SetBool, Trigger

from .semantic_filter_masks import MaskBuildConfig, build_semantic_filter_masks


_BRINGUP_PKG = "agv_nav"
_BRINGUP_LAUNCH = "navigation_with_depth_avoidance.launch.py"
_NAV2_ORPHAN_PATTERNS = (
    "agv_nav navigation_with_depth_avoidance.launch.py",
    "nav2_bringup navigation_launch.py",
    "depth_nav_avoidance_node",
    "nav2_controller/controller_server",
    "nav2_planner/planner_server",
    "nav2_behaviors/behavior_server",
    "nav2_bt_navigator/bt_navigator",
    "nav2_waypoint_follower/waypoint_follower",
    "nav2_velocity_smoother/velocity_smoother",
    "nav2_lifecycle_manager/lifecycle_manager",
)


class NavOrchestratorNode(Node):
    def __init__(self) -> None:
        super().__init__("nav_orchestrator")
        default_params = Path(
            "/home/ok/agv_ws/install/agv_nav/share/agv_nav/config/nav2_params.yaml"
        )
        self.declare_parameter("nav2_params_file", str(default_params))
        self.declare_parameter("semantic_map_file", "")
        self.declare_parameter(
            "active_semantic_map_marker",
            str(Path.home() / "agv_ws" / "maps" / ".active_semantic_map"),
        )
        self.declare_parameter("static_map_file", "")
        self.declare_parameter(
            "active_static_map_marker",
            str(Path.home() / "agv_ws" / "maps" / ".active_static_map"),
        )
        self.declare_parameter(
            "semantic_filter_output_dir",
            str(Path.home() / "agv_ws" / "maps" / "generated_filters"),
        )
        self.declare_parameter("semantic_route_corridor_width_m", 0.60)
        self.nav2_params_file = str(
            Path(self.get_parameter("nav2_params_file").value).expanduser()
        )
        self.semantic_map_file = str(self.get_parameter("semantic_map_file").value)
        self.active_semantic_map_marker = str(
            self.get_parameter("active_semantic_map_marker").value
        )
        self.static_map_file = str(self.get_parameter("static_map_file").value)
        self.active_static_map_marker = str(
            self.get_parameter("active_static_map_marker").value
        )
        self.semantic_filter_output_dir = str(
            self.get_parameter("semantic_filter_output_dir").value
        )
        self.semantic_route_corridor_width_m = float(
            self.get_parameter("semantic_route_corridor_width_m").value
        )

        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

        self.create_service(Trigger, "start_navigation", self._on_start)
        self.create_service(Trigger, "stop_navigation", self._on_stop)
        self._navigate_action = ActionClient(self, NavigateToPose, "navigate_to_pose")

        # Keep-alive client + 1 Hz timer: while nav2 is running, ping
        # wheel_set_enable(true) every second so a stray UI page change
        # can't release the servo mid-drive. Calls are idempotent in the
        # wheel node (zero work if already enabled).
        self._wheel_enable_cli = self.create_client(SetBool, "wheel_set_enable")
        self._wheel_keepalive_timer = self.create_timer(
            1.0, self._wheel_keepalive_tick
        )

        self.get_logger().info(
            f"Nav orchestrator ready. params={self.nav2_params_file}"
        )

    def destroy_node(self) -> bool:
        self._kill_running(timeout=2.0)
        return super().destroy_node()

    # ---------- Services -------------------------------------------------

    def _on_start(self, _request, response):
        with self._lock:
            if self._is_running():
                ready = self._wait_for_navigate_to_pose_action_server(timeout_sec=3.0)
                response.success = ready
                response.message = (
                    "navigation stack ready"
                    if ready
                    else "Nav2 already running but NavigateToPose action server not ready"
                )
                return response
            # Engage the wheel servo before nav2 starts driving. The 1 Hz
            # keep-alive timer will then maintain it for the duration.
            self._set_wheel_enable(True)
            self._kill_orphan_nav2_processes()
            try:
                masks = self._prepare_semantic_filter_masks()
            except Exception as exc:
                self._set_wheel_enable(False)
                response.success = False
                response.message = f"failed to prepare semantic navigation filters: {exc}"
                self.get_logger().error(response.message)
                return response
            try:
                self._spawn(
                    [
                        "ros2", "launch", _BRINGUP_PKG, _BRINGUP_LAUNCH,
                        f"params_file:={self.nav2_params_file}",
                        f"keepout_mask_yaml:={masks.keepout_yaml}",
                        f"speed_mask_yaml:={masks.speed_yaml}",
                        "use_sim_time:=false",
                        "autostart:=true",
                    ],
                )
            except Exception as exc:
                # Roll back the enable since nav2 didn't actually start.
                self._set_wheel_enable(False)
                response.success = False
                response.message = f"failed to spawn nav2 stack: {exc}"
                return response

            if not self._wait_for_navigate_to_pose_action_server(timeout_sec=20.0):
                self._kill_running(timeout=4.0)
                self._set_wheel_enable(False)
                response.success = False
                response.message = "Nav2 started but NavigateToPose action server not ready"
                self.get_logger().error(response.message)
                return response

        response.success = True
        response.message = "navigation stack ready"
        self.get_logger().info(response.message)
        return response

    def _prepare_semantic_filter_masks(self):
        semantic_map_file = self._resolve_semantic_map_file()
        static_map_file = self._resolve_static_map_file(semantic_map_file)
        with Path(semantic_map_file).expanduser().open("r", encoding="utf-8") as handle:
            semantic_data = yaml.safe_load(handle) or {}
        result = build_semantic_filter_masks(
            semantic_data,
            static_map_file,
            Path(self.semantic_filter_output_dir).expanduser(),
            MaskBuildConfig(route_corridor_width_m=self.semantic_route_corridor_width_m),
        )
        self.get_logger().info(
            "prepared semantic navigation filters: "
            f"keepout={result.keepout_yaml}, speed={result.speed_yaml}"
        )
        return result

    def _resolve_semantic_map_file(self) -> str:
        configured = str(self.semantic_map_file or "").strip()
        if configured:
            return str(Path(configured).expanduser())
        marker_path = Path(self.active_semantic_map_marker).expanduser()
        marker_value = self._read_marker(marker_path)
        if marker_value:
            return marker_value
        raise FileNotFoundError(
            f"semantic map marker not found or empty: {marker_path}"
        )

    def _resolve_static_map_file(self, semantic_map_file: str) -> str:
        configured = str(self.static_map_file or "").strip()
        if configured:
            return str(Path(configured).expanduser())
        marker_path = Path(self.active_static_map_marker).expanduser()
        marker_value = self._read_marker(marker_path)
        if marker_value:
            return marker_value

        semantic_path = Path(semantic_map_file).expanduser()
        name = semantic_path.name
        if name.endswith(".semantic.yaml"):
            candidate = semantic_path.with_name(name.replace(".semantic.yaml", ".yaml"))
            if candidate.exists():
                return str(candidate)
        raise FileNotFoundError(
            "static map yaml unavailable; expected active_static_map_marker "
            f"or sibling map yaml for {semantic_path}"
        )

    def _read_marker(self, path: Path) -> str:
        try:
            if path.exists():
                return path.read_text(encoding="utf-8").strip()
        except Exception as exc:
            self.get_logger().warning(f"failed to read marker {path}: {exc}")
        return ""

    def _on_stop(self, _request, response):
        with self._lock:
            was_running = self._is_running()
            if was_running:
                self._kill_running(timeout=4.0)
            else:
                self._kill_orphan_nav2_processes()
        # Always release the servo on stop so the cart returns to the
        # default push-able state.
        self._set_wheel_enable(False)
        response.success = True
        response.message = (
            "navigation stack stopped" if was_running else "no nav stack to stop"
        )
        self.get_logger().info(response.message)
        return response

    # ---------- Wheel servo control --------------------------------------

    def _set_wheel_enable(self, enable: bool) -> None:
        """Fire a non-blocking wheel_set_enable(data=enable) request."""
        if not self._wheel_enable_cli.service_is_ready():
            return
        req = SetBool.Request()
        req.data = bool(enable)
        self._wheel_enable_cli.call_async(req)

    def _wheel_keepalive_tick(self) -> None:
        """While nav2 runs, ping wheel_set_enable(true) once per second.

        Idempotent on the wheel side: returns 'already enabled' fast when
        nothing has touched the servo. Catches the case where the operator
        briefly visits ManualPage (which fires disable on hideEvent) while
        a navigation is in progress.
        """
        if self._is_running():
            self._set_wheel_enable(True)

    # ---------- Process management --------------------------------------

    def _is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _spawn(self, argv: list[str]) -> None:
        env = dict(os.environ)
        self._proc = subprocess.Popen(
            argv,
            env=env,
            preexec_fn=os.setsid,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.get_logger().info(
            f"spawned nav2: {' '.join(shlex.quote(a) for a in argv)} "
            f"(pid={self._proc.pid})"
        )

    def _wait_for_navigate_to_pose_action_server(self, *, timeout_sec: float) -> bool:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if not self._is_running():
                return False
            if self._navigate_action.wait_for_server(timeout_sec=0.1):
                return True
        return self._is_running() and self._navigate_action.wait_for_server(timeout_sec=0.0)

    def _kill_orphan_nav2_processes(self) -> None:
        for sig in ("-TERM", "-KILL"):
            for pattern in _NAV2_ORPHAN_PATTERNS:
                subprocess.run(
                    ["pkill", sig, "-f", pattern],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            if sig == "-TERM":
                time.sleep(0.5)

    def _kill_running(self, *, timeout: float) -> None:
        if not self._is_running():
            self._proc = None
            self._kill_orphan_nav2_processes()
            return
        proc = self._proc
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                self.get_logger().error("nav2 stack refused to die")
        self._proc = None
        self._kill_orphan_nav2_processes()


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = NavOrchestratorNode()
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
