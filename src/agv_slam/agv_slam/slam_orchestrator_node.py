"""Service-driven SLAM orchestrator.

Exposes four services that the UI binds to (see agv_ui RosBridge):

  start_mapping  std_srvs/Trigger     - launch slam_toolbox in mapping mode
  stop_mapping   std_srvs/Trigger     - kill the running slam process
  save_map       agv_msgs/SaveMap     - save current map to ~/agv_ws/maps/<name>
  load_map       agv_msgs/LoadMap     - kill any running slam, restart in
                                         localization mode pointing at the
                                         given .posegraph

Implemented as a thin supervisor that subprocess-launches the appropriate
slam_toolbox executable so we can hot-swap mapping <-> localization modes
without taking down the main bringup launch.
"""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import threading
from pathlib import Path

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener

from agv_msgs.msg import TaskStatus
from agv_msgs.srv import LoadMap, SaveMap


_MAPPING_PKG = "slam_toolbox"
_MAPPING_EXEC = "async_slam_toolbox_node"
_LOCALIZATION_EXEC = "localization_slam_toolbox_node"


def _slam_toolbox_argv(
    executable: str,
    config_file: str,
    *,
    extra_args: list[str] | None = None,
    ros_prefix: Path | str | None = None,
) -> list[str]:
    prefix = Path(
        ros_prefix
        if ros_prefix is not None
        else os.environ.get("ROS_PREFIX", "/opt/ros/humble")
    )
    direct = prefix / "lib" / _MAPPING_PKG / executable
    base = [str(direct)] if direct.exists() else ["ros2", "run", _MAPPING_PKG, executable]
    return base + ["--ros-args", "--params-file", config_file] + list(extra_args or [])


def _zero_pose_payload() -> str:
    covariance = [0.0] * 36
    covariance[0] = 1e-6   # x
    covariance[7] = 1e-6   # y
    covariance[14] = 1e6   # z unused in two_d_mode
    covariance[21] = 1e6   # roll unused in two_d_mode
    covariance[28] = 1e6   # pitch unused in two_d_mode
    covariance[35] = 1e-6  # yaw
    cov = ", ".join(str(v) for v in covariance)
    return (
        "{pose: {"
        "header: {frame_id: 'odom'}, "
        "pose: {"
        "pose: {"
        "position: {x: 0.0, y: 0.0, z: 0.0}, "
        "orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}"
        f"}}, covariance: [{cov}]"
        "}}}"
    )


def _map_base_path(path: Path) -> Path:
    if path.suffix.lower() in (".posegraph", ".data", ".yaml", ".pgm"):
        return path.with_suffix("")
    return path


class SlamOrchestratorNode(Node):
    def __init__(self) -> None:
        super().__init__("slam_orchestrator")
        default_share = Path("/home/ok/agv_ws/install/agv_slam/share/agv_slam")
        self.declare_parameter("maps_dir", str(Path.home() / "agv_ws" / "maps"))
        self.declare_parameter(
            "mapping_config_file",
            str(default_share / "config" / "slam_toolbox_async.yaml"),
        )
        self.declare_parameter(
            "localization_config_file",
            str(default_share / "config" / "slam_toolbox_localization.yaml"),
        )

        self.maps_dir = Path(self.get_parameter("maps_dir").value).expanduser()
        self.maps_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir = Path.home() / "agv_ws" / "log"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.mapping_config = str(
            Path(self.get_parameter("mapping_config_file").value).expanduser()
        )
        self.localization_config = str(
            Path(self.get_parameter("localization_config_file").value).expanduser()
        )

        self._proc: subprocess.Popen | None = None
        self._proc_log = None
        self._mode: str | None = None  # "mapping" | "localization" | None
        self._loaded_map_base: Path | None = None
        self._stopping_pids: set[int] = set()
        self._lock = threading.Lock()
        self._task_state = TaskStatus.STATE_IDLE
        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)

        self.create_service(Trigger, "start_mapping", self._on_start_mapping)
        self.create_service(Trigger, "stop_mapping", self._on_stop_mapping)
        self.create_service(SaveMap, "save_map", self._on_save_map)
        self.create_service(LoadMap, "load_map", self._on_load_map)
        self.create_subscription(TaskStatus, "task_status", self._on_task_status, 10)

        self.get_logger().info(
            f"SLAM orchestrator ready. maps_dir={self.maps_dir}"
        )

    def destroy_node(self) -> bool:
        self._kill_running(timeout=2.0)
        return super().destroy_node()

    # ---------- Service handlers -----------------------------------------

    def _on_start_mapping(self, _request, response):
        with self._lock:
            if self._is_running() and self._mode == "mapping":
                response.success = False
                response.message = (
                    "SLAM already running in mapping mode; "
                    "call stop_mapping first."
                )
                return response
            # Mapping is a manual-push workflow. Stop Nav2 first so its wheel
            # keepalive cannot re-enable the servo after we release it below.
            nav_stop_ok = self._call_trigger("/stop_navigation")

            # A loaded navigation map leaves slam_toolbox running in
            # localization mode. Starting a new map must replace that process
            # with async mapping, otherwise the UI reports "start mapping" but
            # /map keeps coming from the old localization session.
            if self._is_running():
                self._kill_running(timeout=4.0)

            # Zero both wheel odom and the EKF state before spawning
            # slam_toolbox. The UI now reads map -> base_link from TF, so
            # clearing only the wheel driver would leave the EKF's
            # odom -> base_link transform at the previous session pose.
            wheel_reset_ok = self._call_trigger("/wheel_reset_odom")
            ekf_reset_ok = self._reset_ekf_pose()
            try:
                self._spawn(
                    _slam_toolbox_argv(_MAPPING_EXEC, self.mapping_config),
                    mode="mapping",
                )
            except Exception as exc:
                response.success = False
                response.message = f"failed to spawn slam_toolbox: {exc}"
                return response
        # Disable the wheel servo so the operator can push the cart freely
        # while mapping. Best-effort — if the wheel node isn't running yet
        # we just log and move on.
        wheel_ok = self._set_wheel_enable(False)
        response.success = True
        warnings = []
        if not nav_stop_ok:
            warnings.append("nav_stop=False")
        if not wheel_reset_ok or not ekf_reset_ok:
            warnings.append(f"reset wheel={wheel_reset_ok} ekf={ekf_reset_ok}")
        reset_suffix = "" if not warnings else "; warning " + " ".join(warnings)
        response.message = (
            "mapping started; wheels released for manual push"
            if wheel_ok
            else "mapping started; wheel release failed (wheel node offline?)"
        ) + reset_suffix
        self.get_logger().info(response.message)
        return response

    def _on_stop_mapping(self, _request, response):
        with self._lock:
            was_running = self._is_running()
            if was_running:
                self._kill_running(timeout=4.0)
        # Keep the wheel servo released — the AGV's default state is
        # push-able. ManualPage / nav_orchestrator engage it when the
        # operator actually wants to drive.
        self._set_wheel_enable(False)
        response.success = True
        response.message = (
            "mapping stopped; wheels still released for push"
            if was_running
            else "no slam process to stop; wheels released"
        )
        self.get_logger().info(response.message)
        return response

    def _on_save_map(self, request, response):
        if not self._is_running() or self._mode != "mapping":
            response.success = False
            response.saved_path = ""
            self.get_logger().warning(
                "save_map called but mapping is not active"
            )
            return response

        name = (request.name or "map").strip().replace("/", "_") or "map"
        target_dir = (
            Path(request.path).expanduser() if request.path else self.maps_dir
        )
        target_dir.mkdir(parents=True, exist_ok=True)
        target_base = target_dir / name

        ok_pgm = self._call_service_subprocess(
            "/slam_toolbox/save_map",
            "slam_toolbox/srv/SaveMap",
            f"{{name: {{data: '{target_base}'}}}}",
        )
        ok_pgm = ok_pgm and self._static_map_files_exist(target_base)
        if not ok_pgm:
            self.get_logger().warning(
                "slam_toolbox static map save incomplete; "
                "trying nav2 map_saver_cli fallback"
            )
            ok_pgm = self._save_static_map_via_cli(target_base)
            ok_pgm = ok_pgm and self._static_map_files_exist(target_base)
        ok_pose = self._call_service_subprocess(
            "/slam_toolbox/serialize_map",
            "slam_toolbox/srv/SerializePoseGraph",
            f"{{filename: '{target_base}'}}",
        )
        ok_pose = ok_pose and self._posegraph_files_exist(target_base)

        success = ok_pgm and ok_pose
        response.success = success
        response.saved_path = str(target_base) if success else ""
        if success:
            self.get_logger().info(f"Map saved -> {target_base}{{.pgm/.yaml/.posegraph/.data}}")
        else:
            self.get_logger().warning(
                f"save_map partially failed: pgm_ok={ok_pgm} posegraph_ok={ok_pose}"
            )
        return response

    def _on_load_map(self, request, response):
        path = Path(request.path).expanduser() if request.path else None
        force_reload = bool(getattr(request, "force_reload", False))
        if path is None:
            response.success = False
            response.detail = "empty path"
            return response

        # slam_toolbox expects the base path WITHOUT file suffix. The UI lets
        # the operator pick any saved-map companion file.
        path = _map_base_path(path).resolve(strict=False)
        # Verify the .posegraph + .data pair exists.
        pose_file = path.with_suffix(".posegraph")
        data_file = path.with_suffix(".data")
        if not pose_file.exists() or not data_file.exists():
            response.success = False
            response.detail = (
                f"missing .posegraph or .data next to {path} "
                f"(expected {pose_file.name} + {data_file.name})"
            )
            return response

        with self._lock:
            if not force_reload and self._is_current_localization_map(path):
                response.success = True
                response.detail = f"already loaded {path}"
                self.get_logger().info(response.detail)
                return response
            if self._task_is_active():
                response.success = False
                response.detail = "navigation task active; skip load_map"
                self.get_logger().warning(response.detail)
                return response
            self._kill_running(timeout=4.0)
            wheel_reset_ok = self._call_trigger("/wheel_reset_odom")
            ekf_reset_ok = self._reset_ekf_pose()
            try:
                self._spawn(
                    _slam_toolbox_argv(
                        _LOCALIZATION_EXEC,
                        self.localization_config,
                        extra_args=["-p", f"map_file_name:={path}"],
                    ),
                    mode="localization",
                )
                self._loaded_map_base = path
            except Exception as exc:
                response.success = False
                response.detail = f"failed to spawn localization node: {exc}"
                return response

        response.success = True
        reset_suffix = (
            ""
            if wheel_reset_ok and ekf_reset_ok
            else f" (reset warning wheel={wheel_reset_ok} ekf={ekf_reset_ok})"
        )
        response.detail = f"loaded {path}{reset_suffix}"
        self.get_logger().info(f"Localization mode loaded {path}{reset_suffix}")
        return response

    def _on_task_status(self, msg: TaskStatus) -> None:
        self._task_state = msg.state

    def _task_is_active(self) -> bool:
        return self._task_state in (
            TaskStatus.STATE_RUNNING,
            TaskStatus.STATE_PAUSED,
        )

    def _is_current_localization_map(self, path: Path) -> bool:
        return (
            self._is_running()
            and self._mode == "localization"
            and self._loaded_map_base == path
            and self._localization_tf_available()
        )

    def _localization_tf_available(self) -> bool:
        try:
            self._tf_buffer.lookup_transform("map", "base_link", rclpy.time.Time())
        except TransformException:
            return False
        return True

    def _static_map_files_exist(self, base_path: Path) -> bool:
        return self._companion_file_exists(base_path.with_suffix(".yaml")) and (
            self._companion_file_exists(base_path.with_suffix(".pgm"))
        )

    def _posegraph_files_exist(self, base_path: Path) -> bool:
        return self._companion_file_exists(base_path.with_suffix(".posegraph")) and (
            self._companion_file_exists(base_path.with_suffix(".data"))
        )

    def _companion_file_exists(self, path: Path) -> bool:
        try:
            return path.is_file() and path.stat().st_size > 0
        except OSError:
            return False

    def _save_static_map_via_cli(self, target_base: Path) -> bool:
        try:
            result = subprocess.run(
                [
                    "ros2",
                    "run",
                    "nav2_map_server",
                    "map_saver_cli",
                    "-f",
                    str(target_base),
                    "--ros-args",
                    "-p",
                    "map_subscribe_transient_local:=true",
                    "-p",
                    "save_map_timeout:=10.0",
                ],
                capture_output=True,
                text=True,
                timeout=15.0,
            )
        except subprocess.TimeoutExpired:
            self.get_logger().warning("map_saver_cli fallback timed out")
            return False
        if result.returncode != 0:
            self.get_logger().warning(
                "map_saver_cli fallback failed: "
                f"rc={result.returncode} stderr={result.stderr.strip()[:200]}"
            )
            return False
        self.get_logger().info("map_saver_cli fallback saved static map")
        return True

    # ---------- Process management ---------------------------------------

    def _is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _spawn(self, argv: list[str], mode: str) -> None:
        env = dict(os.environ)
        log_path = self.log_dir / f"slam_toolbox_{mode}.log"
        log_fh = log_path.open("ab", buffering=0)
        log_fh.write(
            (
                "\n==== spawn "
                + " ".join(shlex.quote(a) for a in argv)
                + " ====\n"
            ).encode("utf-8")
        )
        # Use a new process group so stop_mapping can SIGTERM the whole tree.
        self._proc = subprocess.Popen(
            argv,
            env=env,
            preexec_fn=os.setsid,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        self._proc_log = log_fh
        self._mode = mode
        self.get_logger().info(
            f"spawned {mode}: {' '.join(shlex.quote(a) for a in argv)} "
            f"(pid={self._proc.pid}, log={log_path})"
        )
        threading.Thread(
            target=self._watch_process,
            args=(self._proc, mode, log_path, log_fh),
            daemon=True,
        ).start()

    def _watch_process(self, proc: subprocess.Popen, mode: str, log_path: Path, log_fh) -> None:
        rc = proc.wait()
        expected_stop = False
        with self._lock:
            expected_stop = proc.pid in self._stopping_pids
            self._stopping_pids.discard(proc.pid)
            if self._proc is proc:
                self._proc = None
                self._proc_log = None
                self._mode = None
                self._loaded_map_base = None
        try:
            log_fh.write(f"==== exit rc={rc} expected_stop={expected_stop} ====\n".encode("utf-8"))
            log_fh.close()
        except Exception:
            pass
        if expected_stop:
            self.get_logger().info(f"slam_toolbox {mode} stopped rc={rc}")
        elif rc == 0:
            self.get_logger().warning(
                f"slam_toolbox {mode} exited unexpectedly rc=0; log={log_path}"
            )
        else:
            self.get_logger().error(
                f"slam_toolbox {mode} exited unexpectedly rc={rc}; log={log_path}"
            )

    def _kill_running(self, *, timeout: float) -> None:
        if not self._is_running():
            self._proc = None
            self._mode = None
            return
        proc = self._proc
        self._stopping_pids.add(proc.pid)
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
                self.get_logger().error("slam process refused to die")
        self._proc = None
        self._mode = None
        self._loaded_map_base = None

    def _call_trigger(self, service: str, *, timeout: float = 4.0) -> bool:
        """Best-effort std_srvs/Trigger call. Returns True if acknowledged."""
        try:
            result = subprocess.run(
                ["ros2", "service", "call", service,
                 "std_srvs/srv/Trigger", "{}"],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            self.get_logger().warning(f"{service} call timed out")
            return False
        if result.returncode != 0 or "success=True" not in result.stdout:
            self.get_logger().warning(
                f"{service} not acknowledged: rc={result.returncode} "
                f"stdout={result.stdout.strip()[:120]}"
            )
            return False
        return True

    def _set_wheel_enable(self, enabled: bool) -> bool:
        """Best-effort SetBool call to /wheel_set_enable.

        Used to release / re-engage the ZLAC wheel servo so the operator
        can push the AGV around during SLAM mapping. Returns True if the
        service responded; False on timeout / error / 'success: false'.
        """
        payload = "{data: true}" if enabled else "{data: false}"
        try:
            result = subprocess.run(
                ["ros2", "service", "call", "/wheel_set_enable",
                 "std_srvs/srv/SetBool", payload],
                capture_output=True,
                text=True,
                timeout=4.0,
            )
        except subprocess.TimeoutExpired:
            self.get_logger().warning("/wheel_set_enable timed out")
            return False
        if result.returncode != 0 or "success=True" not in result.stdout:
            self.get_logger().warning(
                f"/wheel_set_enable {enabled} not acknowledged: "
                f"rc={result.returncode} stdout={result.stdout.strip()[:120]}"
            )
            return False
        return True

    def _reset_ekf_pose(self) -> bool:
        """Best-effort reset of robot_localization's odom-frame state."""
        return self._call_service_subprocess(
            "/set_pose",
            "robot_localization/srv/SetPose",
            _zero_pose_payload(),
            timeout=4.0,
        )

    def _call_service_subprocess(
        self, service: str, srv_type: str, payload_yaml: str, *, timeout: float = 8.0
    ) -> bool:
        try:
            result = subprocess.run(
                ["ros2", "service", "call", service, srv_type, payload_yaml],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            self.get_logger().warning(f"{service} call timed out")
            return False
        if result.returncode != 0:
            self.get_logger().warning(
                f"{service} call failed: rc={result.returncode} "
                f"stderr={result.stderr.strip()[:200]}"
            )
            return False
        # slam_toolbox SaveMap returns result=0 on success; SerializePoseGraph
        # returns nothing meaningful — both print 'response: ...' on stdout
        # when the call goes through.
        return "response:" in result.stdout


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = SlamOrchestratorNode()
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
