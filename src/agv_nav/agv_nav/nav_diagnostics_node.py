from __future__ import annotations

import json
import math
import shutil
import time
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import rclpy
from action_msgs.msg import GoalStatusArray
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import PoseStamped, TransformStamped, Twist
from nav2_msgs.msg import Costmap
from nav_msgs.msg import Odometry, Path as NavPath
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Imu
from std_msgs.msg import String
from std_srvs.srv import SetBool
from tf2_ros import Buffer, TransformException, TransformListener


@dataclass
class Timed:
    msg: Any
    t: float


WHEEL_DIAGNOSTIC_KEYS = (
    "cmd_v_mps",
    "cmd_omega_rps",
    "target_left_mps",
    "target_right_mps",
    "target_left_rpm",
    "target_right_rpm",
    "unclamped_left_rpm",
    "unclamped_right_rpm",
    "clamped_left",
    "clamped_right",
    "max_rpm",
)


def yaw_from_quat(q: Any) -> float:
    siny = 2.0 * (q.w * q.z + q.x * q.y)
    cosy = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny, cosy)


def wrap_angle(value: float) -> float:
    while value > math.pi:
        value -= 2.0 * math.pi
    while value < -math.pi:
        value += 2.0 * math.pi
    return value


def path_length(path: NavPath) -> float:
    total = 0.0
    for a, b in zip(path.poses, path.poses[1:]):
        dx = b.pose.position.x - a.pose.position.x
        dy = b.pose.position.y - a.pose.position.y
        total += math.hypot(dx, dy)
    return total


class NavDiagnosticsNode(Node):
    def __init__(self) -> None:
        super().__init__("nav_diagnostics")
        self._declare_params()
        self._load_params()

        self.tf_buffer: Buffer | None = None
        self.tf_listener: TransformListener | None = None
        self.debug_subscriptions: list[Any] = []
        self.timer: Any | None = None
        self.log_fh: Any | None = None
        self.debug_active = False

        self._reset_state()

        mode_qos = QoSProfile(depth=1)
        mode_qos.reliability = ReliabilityPolicy.RELIABLE
        mode_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self.mode_pub = self.create_publisher(String, "nav_diagnostics/mode", mode_qos)
        self.mode_service = self.create_service(SetBool, "set_diagnostics_debug", self._on_set_diagnostics_debug)
        self.mode_timer = self.create_timer(1.0, self._publish_mode)

        self.debug_enabled = self._load_persisted_mode(bool(self.debug_enabled))
        if self.debug_enabled:
            self._start_debug_diagnostics()
        else:
            self.get_logger().info("nav diagnostics production mode: debug collection disabled")
        self._publish_mode()

    def _reset_state(self) -> None:
        self.goal: Timed | None = None
        self.goal_id = 0
        self.goal_key: tuple[float, float, float] | None = None
        self.goal_started_t: float | None = None
        self.goal_start_distance_m: float | None = None
        self.goal_min_distance_m: float | None = None
        self.goal_flag_counts: Counter[str] = Counter()
        self.plan: Timed | None = None
        self.cmd_vel_nav: Timed | None = None
        self.cmd_vel_depth_avoid: Timed | None = None
        self.cmd_vel_motion_policy: Timed | None = None
        self.cmd_vel_tof_guard: Timed | None = None
        self.cmd_vel_safe: Timed | None = None
        self.cmd_vel: Timed | None = None
        self.depth_nav_status: Timed | None = None
        self.motion_policy_status: Timed | None = None
        self.tof_safety_status: Timed | None = None
        self.safety_arbiter_status: Timed | None = None
        self.odom: Timed | None = None
        self.odom_wheel: Timed | None = None
        self.imu: Timed | None = None
        self.nav_status: Timed | None = None
        self.diag_zlac: Timed | None = None
        self.local_costmap: Timed | None = None
        self.global_costmap: Timed | None = None

        self.flags: dict[str, dict[str, Any]] = {}
        self.flag_counts: Counter[str] = Counter()
        self.recent_events: deque[dict[str, Any]] = deque(maxlen=20)
        self.plan_updates: deque[float] = deque(maxlen=50)
        self.rotate_start: float | None = None
        self.cmd_mismatch_start: float | None = None
        self.yaw_mismatch_start: float | None = None
        self.max_localization_jump = 0.0
        self.longest_rotate_loop = 0.0
        self.mismatch_samples: list[float] = []
        self.prev_pose_map: dict[str, float] | None = None
        self.prev_pose_odom: dict[str, float] | None = None
        self.graph_snapshot: dict[str, Any] = {}
        self.last_summary_t = 0.0
        self.last_graph_t = 0.0
        self._last_sample_t = 0.0
        self._reset_angular_state()

    def _reset_angular_state(self) -> None:
        self.angular_sign_state: dict[str, dict[str, Any]] = {}
        self.angular_flip_times: dict[str, deque[float]] = {
            "cmd_vel_nav": deque(maxlen=200),
            "cmd_vel": deque(maxlen=200),
        }
        self.angular_sign_mismatch_start: dict[str, float | None] = {
            "cmd_odom": None,
            "cmd_imu": None,
        }
        self.angular_sign_mismatch_samples: Counter[str] = Counter()
        self.angular_chain_sign_change_samples = 0

    def _declare_params(self) -> None:
        defaults: dict[str, Any] = {
            "debug_enabled": False,
            "mode_file": "/home/ok/agv_ws/config/diagnostics_mode.json",
            "baseline_hz": 1.0,
            "navigation_hz": 10.0,
            "summary_period_s": 2.0,
            "graph_check_period_s": 5.0,
            "output_dir": "/home/ok/agv_ws/log/nav_diagnostics",
            "max_sessions": 20,
            "max_total_mb": 200,
            "rotate_loop_angular_z_min": 0.35,
            "rotate_loop_linear_x_max": 0.03,
            "rotate_loop_min_duration_s": 5.0,
            "rotate_loop_goal_progress_min_m": 0.03,
            "cmd_odom_linear_min": 0.08,
            "cmd_odom_angular_min": 0.25,
            "cmd_odom_actual_linear_max": 0.03,
            "cmd_odom_actual_angular_max": 0.08,
            "cmd_odom_mismatch_duration_s": 2.0,
            "odom_imu_yaw_mismatch_rad_s": 0.25,
            "odom_imu_yaw_mismatch_duration_s": 2.0,
            "localization_jump_translation_m": 0.20,
            "localization_jump_yaw_deg": 8.0,
            "localization_jump_odom_motion_max_m": 0.05,
            "localization_jump_odom_yaw_max_deg": 2.0,
            "tf_dropout_s": 0.5,
            "replan_storm_count": 5,
            "replan_storm_window_s": 10.0,
            "replan_storm_min_hz": 3.0,
            "expected_tf_static_publishers": 4,
            "costmap_blocked_cost_min": 253,
            "angular_sign_epsilon_rad_s": 0.04,
            "angular_actual_epsilon_rad_s": 0.08,
            "angular_flip_storm_count": 6,
            "angular_flip_storm_window_s": 20.0,
            "angular_sign_mismatch_duration_s": 0.8,
        }
        for name, value in defaults.items():
            self.declare_parameter(name, value)

    def _load_params(self) -> None:
        for name in self._parameters:
            setattr(self, name, self.get_parameter(name).value)
        self.output_dir = str(Path(str(self.output_dir)).expanduser())
        self.mode_file = str(Path(str(self.mode_file)).expanduser())
        self.localization_jump_yaw_rad = math.radians(float(self.localization_jump_yaw_deg))
        self.localization_jump_odom_yaw_max_rad = math.radians(float(self.localization_jump_odom_yaw_max_deg))

    def _load_persisted_mode(self, default_debug: bool) -> bool:
        path = Path(str(self.mode_file))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default_debug
        if isinstance(data, dict):
            if "debug_enabled" in data:
                return bool(data["debug_enabled"])
            return str(data.get("mode", "")).strip().lower() == "debug"
        return default_debug

    def _persist_mode(self) -> None:
        path = Path(str(self.mode_file))
        body = {
            "mode": "debug" if self.debug_enabled else "production",
            "debug_enabled": bool(self.debug_enabled),
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(body, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
            shutil.move(str(tmp), str(path))
        except OSError as exc:
            self.get_logger().warning(f"failed to persist diagnostics mode: {exc}")

    def _on_set_diagnostics_debug(self, request: SetBool.Request, response: SetBool.Response) -> SetBool.Response:
        try:
            self._set_debug_enabled(bool(request.data), persist=True)
        except Exception as exc:
            response.success = False
            response.message = f"failed to switch diagnostics mode: {exc}"
            return response
        response.success = True
        response.message = f"diagnostics mode: {'debug' if self.debug_enabled else 'production'}"
        return response

    def _set_debug_enabled(self, enabled: bool, persist: bool) -> None:
        if bool(enabled) == bool(self.debug_enabled):
            if persist:
                self._persist_mode()
            self._publish_mode()
            return
        self.debug_enabled = bool(enabled)
        if self.debug_enabled:
            self._start_debug_diagnostics()
        else:
            self._stop_debug_diagnostics()
        if persist:
            self._persist_mode()
        self._publish_mode()

    def _publish_mode(self) -> None:
        msg = String()
        msg.data = "debug" if self.debug_enabled else "production"
        self.mode_pub.publish(msg)

    def _start_debug_diagnostics(self) -> None:
        if self.debug_active:
            return
        self._reset_state()
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self._open_logs()
        self._subscribe()
        self.timer = self.create_timer(1.0 / max(float(self.navigation_hz), 1.0), self._tick)
        self.debug_active = True
        self.get_logger().info(f"nav diagnostics debug logging to {self.session_jsonl}")

    def _stop_debug_diagnostics(self) -> None:
        if not self.debug_active:
            return
        if self.timer is not None:
            self.destroy_timer(self.timer)
            self.timer = None
        for sub in self.debug_subscriptions:
            try:
                self.destroy_subscription(sub)
            except Exception:
                pass
        self.debug_subscriptions.clear()
        if self.tf_listener is not None:
            unregister = getattr(self.tf_listener, "unregister", None)
            if callable(unregister):
                unregister()
        self.tf_listener = None
        self.tf_buffer = None
        try:
            self.write_summary({"t": self._now(), "mode": "production", "graph": self.graph_snapshot})
        except Exception:
            pass
        if self.log_fh is not None:
            try:
                self.log_fh.close()
            except OSError:
                pass
        self.log_fh = None
        self.debug_active = False
        self.get_logger().info("nav diagnostics production mode: debug collection disabled")

    def _open_logs(self) -> None:
        out = Path(str(self.output_dir))
        out.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.session_jsonl = out / f"nav_diag_{stamp}.jsonl"
        self.session_summary = out / f"nav_diag_{stamp}_summary.txt"
        self.latest_summary = out / "latest_nav_summary.txt"
        self.log_fh = self.session_jsonl.open("a", encoding="utf-8", buffering=1)
        self._rotate_logs(out)

    def _rotate_logs(self, out: Path) -> None:
        files = sorted(out.glob("nav_diag_*"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[int(self.max_sessions) * 2:]:
            old.unlink(missing_ok=True)
        total = sum(p.stat().st_size for p in out.glob("nav_diag_*"))
        max_bytes = int(self.max_total_mb) * 1024 * 1024
        for old in sorted(out.glob("nav_diag_*"), key=lambda p: p.stat().st_mtime):
            if total <= max_bytes:
                break
            size = old.stat().st_size
            old.unlink(missing_ok=True)
            total -= size

    def _subscribe(self) -> None:
        latched = QoSProfile(depth=1)
        latched.reliability = ReliabilityPolicy.RELIABLE
        latched.durability = DurabilityPolicy.TRANSIENT_LOCAL
        sensor = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=5)
        sensor.reliability = ReliabilityPolicy.BEST_EFFORT

        self.debug_subscriptions = [
            self.create_subscription(PoseStamped, "/goal_pose", self._on_goal, latched),
            self.create_subscription(NavPath, "/plan", self._on_plan, 10),
            self.create_subscription(Twist, "/cmd_vel_nav", self._cb("cmd_vel_nav"), 10),
            self.create_subscription(Twist, "/cmd_vel_depth_avoid", self._cb("cmd_vel_depth_avoid"), 10),
            self.create_subscription(Twist, "/cmd_vel_motion_policy", self._cb("cmd_vel_motion_policy"), 10),
            self.create_subscription(Twist, "/cmd_vel_tof_guard", self._cb("cmd_vel_tof_guard"), 10),
            self.create_subscription(Twist, "/cmd_vel_safe", self._cb("cmd_vel_safe"), 10),
            self.create_subscription(Twist, "/cmd_vel", self._cb("cmd_vel"), 10),
            self.create_subscription(String, "/depth_nav_avoidance/status", self._cb("depth_nav_status"), 10),
            self.create_subscription(String, "/motion_policy/status", self._cb("motion_policy_status"), 10),
            self.create_subscription(String, "/tof_safety_guard/status", self._cb("tof_safety_status"), 10),
            self.create_subscription(String, "/safety_velocity_arbiter/status", self._cb("safety_arbiter_status"), 10),
            self.create_subscription(Odometry, "/odom", self._cb("odom"), 20),
            self.create_subscription(Odometry, "/odom/wheel", self._cb("odom_wheel"), 20),
            self.create_subscription(Imu, "/imu/data", self._cb("imu"), sensor),
            self.create_subscription(GoalStatusArray, "/navigate_to_pose/_action/status", self._cb("nav_status"), 10),
            self.create_subscription(DiagnosticArray, "/diagnostics_zlac", self._cb("diag_zlac"), 10),
            self.create_subscription(Costmap, "/local_costmap/costmap_raw", self._cb("local_costmap"), sensor),
            self.create_subscription(Costmap, "/global_costmap/costmap_raw", self._cb("global_costmap"), sensor),
        ]

    def _cb(self, name: str) -> Callable[[Any], None]:
        def inner(msg: Any) -> None:
            setattr(self, name, Timed(msg, self._now()))
        return inner

    def _on_goal(self, msg: PoseStamped) -> None:
        now = self._now()
        goal_key = self._goal_key(msg)
        if goal_key != self.goal_key:
            self.goal_id += 1
            self.goal_key = goal_key
            self.goal_started_t = now
            self.goal_start_distance_m = None
            self.goal_min_distance_m = None
            self.goal_flag_counts = Counter()
            self.plan_updates.clear()
            self.rotate_start = None
            self.cmd_mismatch_start = None
            self.yaw_mismatch_start = None
            self._reset_angular_state()
            for flag in (
                "ROTATE_LOOP",
                "REPLAN_STORM",
                "CMD_ODOM_MISMATCH",
                "ODOM_IMU_YAW_MISMATCH",
                "COSTMAP_BLOCKED",
                "ANGULAR_SIGN_FLIP_STORM",
                "CMD_ODOM_ANGULAR_SIGN_MISMATCH",
                "CMD_IMU_ANGULAR_SIGN_MISMATCH",
            ):
                self._clear_flag(flag)
        self.goal = Timed(msg, now)

    def _on_plan(self, msg: NavPath) -> None:
        now = self._now()
        self.plan = Timed(msg, now)
        self.plan_updates.append(now)

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9

    def _tick(self) -> None:
        now = self._now()
        navigating = self._is_navigating(now)
        sample_hz = float(self.navigation_hz if navigating else self.baseline_hz)
        period = 1.0 / max(sample_hz, 0.1)
        if now - self._last_sample_t < period * 0.9:
            return
        self._last_sample_t = now
        if now - self.last_graph_t >= float(self.graph_check_period_s):
            self.graph_snapshot = self._inspect_graph()
            self.last_graph_t = now
        sample = self._build_sample(now, navigating)
        self._detect_flags(now, sample)
        sample["flags"] = sorted(self.flags)
        self._write_event(sample)
        if now - self.last_summary_t >= float(self.summary_period_s):
            self.write_summary(sample)
            self.last_summary_t = now

    def _is_navigating(self, now: float) -> bool:
        if self.nav_status and now - self.nav_status.t < 2.0:
            for status in self.nav_status.msg.status_list:
                if int(status.status) in (1, 2):
                    return True
        if self.cmd_vel_nav and now - self.cmd_vel_nav.t < 1.0:
            msg = self.cmd_vel_nav.msg
            return abs(msg.linear.x) > 0.01 or abs(msg.angular.z) > 0.01
        return False

    def _lookup_pose(self, target: str, source: str) -> dict[str, Any]:
        if self.tf_buffer is None:
            return {"ok": False, "error": "debug diagnostics disabled"}
        try:
            tfm = self.tf_buffer.lookup_transform(target, source, rclpy.time.Time())
            return self._tf_to_pose(tfm, True)
        except TransformException as exc:
            return {"ok": False, "error": str(exc)}

    def _tf_to_pose(self, tfm: TransformStamped, ok: bool) -> dict[str, Any]:
        return {
            "ok": ok,
            "x": tfm.transform.translation.x,
            "y": tfm.transform.translation.y,
            "yaw": yaw_from_quat(tfm.transform.rotation),
        }

    def _build_sample(self, now: float, navigating: bool) -> dict[str, Any]:
        pose_map = self._lookup_pose("map", "base_link")
        pose_odom = self._lookup_pose("odom", "base_link")
        map_to_odom = self._lookup_pose("map", "odom")
        sample: dict[str, Any] = {
            "t": now,
            "event": "sample",
            "mode": "navigating" if navigating else "idle",
            "pose_map": pose_map,
            "pose_odom": pose_odom,
            "map_to_odom": map_to_odom,
            "graph": self.graph_snapshot,
        }
        sample["goal_id"] = self.goal_id
        if self.goal_started_t is not None:
            sample["goal_elapsed_s"] = max(0.0, now - self.goal_started_t)
        self._add_cached(sample, "goal", self.goal, self._goal_dict, now)
        self._add_cached(sample, "cmd_vel_nav", self.cmd_vel_nav, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel_depth_avoid", self.cmd_vel_depth_avoid, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel_motion_policy", self.cmd_vel_motion_policy, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel_tof_guard", self.cmd_vel_tof_guard, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel_safe", self.cmd_vel_safe, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel", self.cmd_vel, self._twist_dict, now)
        self._add_cached(sample, "depth_nav_status", self.depth_nav_status, self._json_status_dict, now)
        self._add_cached(sample, "motion_policy_status", self.motion_policy_status, self._json_status_dict, now)
        self._add_cached(sample, "tof_safety_status", self.tof_safety_status, self._json_status_dict, now)
        self._add_cached(sample, "safety_arbiter_status", self.safety_arbiter_status, self._json_status_dict, now)
        self._add_cached(sample, "odom", self.odom, self._odom_dict, now)
        self._add_cached(sample, "odom_wheel", self.odom_wheel, self._odom_dict, now)
        self._add_cached(sample, "imu", self.imu, self._imu_dict, now)
        self._add_cached(sample, "plan", self.plan, self._plan_dict, now)
        self._add_cached(sample, "nav_status", self.nav_status, self._status_dict, now)
        self._add_cached(sample, "diag_zlac", self.diag_zlac, self._diagnostic_array_dict, now)
        sample["velocity_chain"] = self._velocity_chain_dict(sample)
        sample["angular_diagnostics"] = self._angular_diagnostics(now, sample)
        sample["costmap"] = {
            "local_robot_cost": self._robot_cost(self.local_costmap, pose_odom),
            "global_robot_cost": self._robot_cost(self.global_costmap, pose_map),
        }
        if self.goal and pose_map.get("ok"):
            sample["goal_error"] = self._goal_error(self.goal.msg, pose_map)
            self._update_goal_progress(sample)
        return sample

    def _add_cached(self, sample: dict[str, Any], key: str, value: Timed | None, conv: Callable[[Any], Any], now: float) -> None:
        if value is None:
            return
        item = conv(value.msg)
        if isinstance(item, dict):
            item["age_s"] = max(0.0, now - value.t)
        sample[key] = item

    def _goal_dict(self, msg: PoseStamped) -> dict[str, float]:
        return {"x": msg.pose.position.x, "y": msg.pose.position.y, "yaw": yaw_from_quat(msg.pose.orientation)}

    def _goal_key(self, msg: PoseStamped) -> tuple[float, float, float]:
        goal = self._goal_dict(msg)
        return (round(goal["x"], 3), round(goal["y"], 3), round(goal["yaw"], 3))

    def _update_goal_progress(self, sample: dict[str, Any]) -> None:
        err = sample.get("goal_error", {})
        distance = err.get("distance_m")
        if not isinstance(distance, (int, float)) or not math.isfinite(distance):
            return
        if self.goal_start_distance_m is None:
            self.goal_start_distance_m = float(distance)
        if self.goal_min_distance_m is None:
            self.goal_min_distance_m = float(distance)
        else:
            self.goal_min_distance_m = min(self.goal_min_distance_m, float(distance))
        sample["goal_start_distance_m"] = self.goal_start_distance_m
        sample["goal_min_distance_m"] = self.goal_min_distance_m
        sample["goal_progress_m"] = self.goal_start_distance_m - float(distance)

    def _twist_dict(self, msg: Twist) -> dict[str, float]:
        return {"vx": msg.linear.x, "wz": msg.angular.z}

    def _odom_dict(self, msg: Odometry) -> dict[str, float]:
        return {
            "x": msg.pose.pose.position.x,
            "y": msg.pose.pose.position.y,
            "yaw": yaw_from_quat(msg.pose.pose.orientation),
            "vx": msg.twist.twist.linear.x,
            "wz": msg.twist.twist.angular.z,
        }

    def _imu_dict(self, msg: Imu) -> dict[str, float]:
        return {"wz": msg.angular_velocity.z}

    def _plan_dict(self, msg: NavPath) -> dict[str, float | int]:
        return {"poses": len(msg.poses), "length_m": path_length(msg)}

    def _status_dict(self, msg: GoalStatusArray) -> dict[str, list[int]]:
        return {"statuses": [int(s.status) for s in msg.status_list]}

    def _json_status_dict(self, msg: String) -> dict[str, Any]:
        raw = msg.data.strip()
        if not raw:
            return {"raw": ""}
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}
        if isinstance(parsed, dict):
            return {"raw": raw, "data": parsed}
        return {"raw": raw, "value": parsed}

    def _diagnostic_array_dict(self, msg: DiagnosticArray) -> dict[str, Any]:
        statuses = []
        merged_values: dict[str, Any] = {}
        for status in msg.status:
            values = {kv.key: self._coerce_diag_value(kv.value) for kv in status.values}
            statuses.append(
                {
                    "name": status.name,
                    "level": self._ros_int(status.level),
                    "message": status.message,
                    "hardware_id": status.hardware_id,
                    "values": values,
                }
            )
            if status.name == "zlac8015" or not merged_values:
                merged_values.update(values)
        wheel_targets = {key: merged_values[key] for key in WHEEL_DIAGNOSTIC_KEYS if key in merged_values}
        return {
            "status_count": len(statuses),
            "statuses": statuses,
            "values": merged_values,
            "wheel_targets": wheel_targets,
        }

    def _ros_int(self, value: Any) -> int:
        if isinstance(value, (bytes, bytearray)):
            return int.from_bytes(value, byteorder="little", signed=False)
        return int(value)

    def _coerce_diag_value(self, value: str) -> Any:
        text = value.strip()
        lower = text.lower()
        if lower == "true":
            return True
        if lower == "false":
            return False
        try:
            if all(ch not in text for ch in (".", "e", "E")):
                return int(text)
            return float(text)
        except ValueError:
            return text

    def _velocity_chain_dict(self, sample: dict[str, Any]) -> dict[str, Any]:
        names = [
            "cmd_vel_nav",
            "cmd_vel_depth_avoid",
            "cmd_vel_motion_policy",
            "cmd_vel_tof_guard",
            "cmd_vel_safe",
            "cmd_vel",
        ]
        stages = []
        previous: dict[str, Any] | None = None
        for name in names:
            cmd = sample.get(name)
            if not isinstance(cmd, dict):
                continue
            stage = {
                "name": name,
                "vx": cmd.get("vx", 0.0),
                "wz": cmd.get("wz", 0.0),
                "angular_sign": self._angular_sign(cmd.get("wz", 0.0), float(self.angular_sign_epsilon_rad_s)),
            }
            if previous is not None:
                stage["dvx_from_prev"] = stage["vx"] - previous["vx"]
                stage["dwz_from_prev"] = stage["wz"] - previous["wz"]
                stage["sign_changed_from_prev"] = (
                    stage["angular_sign"] != 0
                    and previous["angular_sign"] != 0
                    and stage["angular_sign"] != previous["angular_sign"]
                )
            stages.append(stage)
            previous = stage
        nav_sign = self._cmd_sign(sample.get("cmd_vel_nav"))
        final_sign = self._cmd_sign(sample.get("cmd_vel"))
        changed = nav_sign != 0 and final_sign != 0 and nav_sign != final_sign
        if changed:
            self.angular_chain_sign_change_samples += 1
        nav_wz = sample.get("cmd_vel_nav", {}).get("wz", 0.0) if isinstance(sample.get("cmd_vel_nav"), dict) else 0.0
        final_wz = sample.get("cmd_vel", {}).get("wz", 0.0) if isinstance(sample.get("cmd_vel"), dict) else 0.0
        return {
            "stages": stages,
            "cmd_nav_to_cmd_sign_changed": changed,
            "cmd_nav_to_cmd_dwz": final_wz - nav_wz,
            "cmd_nav_to_cmd_sign_changed_samples": self.angular_chain_sign_change_samples,
        }

    def _angular_diagnostics(self, now: float, sample: dict[str, Any]) -> dict[str, Any]:
        cmd_nav_sign = self._cmd_sign(sample.get("cmd_vel_nav"))
        cmd_sign = self._cmd_sign(sample.get("cmd_vel"))
        odom_sign = self._actual_sign(sample.get("odom"))
        imu_sign = self._actual_sign(sample.get("imu"))
        nav_track = self._track_angular_sign("cmd_vel_nav", cmd_nav_sign, now)
        cmd_track = self._track_angular_sign("cmd_vel", cmd_sign, now)
        cmd_nav_to_cmd_changed = cmd_nav_sign != 0 and cmd_sign != 0 and cmd_nav_sign != cmd_sign
        cmd_to_odom_mismatch = cmd_sign != 0 and odom_sign != 0 and cmd_sign != odom_sign
        cmd_to_imu_mismatch = cmd_sign != 0 and imu_sign != 0 and cmd_sign != imu_sign
        if cmd_to_odom_mismatch:
            self.angular_sign_mismatch_samples["cmd_odom"] += 1
        if cmd_to_imu_mismatch:
            self.angular_sign_mismatch_samples["cmd_imu"] += 1
        return {
            "cmd_vel_nav_sign": cmd_nav_sign,
            "cmd_vel_sign": cmd_sign,
            "odom_sign": odom_sign,
            "imu_sign": imu_sign,
            "cmd_vel_nav_flip_count": nav_track["flip_count"],
            "cmd_vel_flip_count": cmd_track["flip_count"],
            "cmd_vel_nav_sign_dwell_s": nav_track["dwell_s"],
            "cmd_vel_sign_dwell_s": cmd_track["dwell_s"],
            "cmd_vel_nav_last_dwell_s": nav_track["last_dwell_s"],
            "cmd_vel_last_dwell_s": cmd_track["last_dwell_s"],
            "cmd_nav_to_cmd_sign_changed": cmd_nav_to_cmd_changed,
            "cmd_to_odom_sign_mismatch": cmd_to_odom_mismatch,
            "cmd_to_imu_sign_mismatch": cmd_to_imu_mismatch,
            "cmd_to_odom_sign_mismatch_samples": self.angular_sign_mismatch_samples["cmd_odom"],
            "cmd_to_imu_sign_mismatch_samples": self.angular_sign_mismatch_samples["cmd_imu"],
        }

    def _cmd_sign(self, cmd: Any) -> int:
        if not isinstance(cmd, dict):
            return 0
        return self._angular_sign(cmd.get("wz", 0.0), float(self.angular_sign_epsilon_rad_s))

    def _actual_sign(self, data: Any) -> int:
        if not isinstance(data, dict):
            return 0
        return self._angular_sign(data.get("wz", 0.0), float(self.angular_actual_epsilon_rad_s))

    def _angular_sign(self, value: Any, epsilon: float) -> int:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return 0
        if abs(numeric) < epsilon:
            return 0
        return 1 if numeric > 0.0 else -1

    def _track_angular_sign(self, name: str, sign: int, now: float) -> dict[str, float | int]:
        state = self.angular_sign_state.setdefault(
            name,
            {"last_nonzero_sign": 0, "last_nonzero_since": now, "flip_count": 0, "last_dwell_s": 0.0},
        )
        previous = int(state["last_nonzero_sign"])
        if sign != 0:
            if previous == 0:
                state["last_nonzero_sign"] = sign
                state["last_nonzero_since"] = now
            elif sign != previous:
                state["last_dwell_s"] = max(0.0, now - float(state["last_nonzero_since"]))
                state["last_nonzero_sign"] = sign
                state["last_nonzero_since"] = now
                state["flip_count"] = int(state["flip_count"]) + 1
                if name in self.angular_flip_times:
                    self.angular_flip_times[name].append(now)
        dwell = max(0.0, now - float(state["last_nonzero_since"])) if sign != 0 else 0.0
        return {
            "flip_count": int(state["flip_count"]),
            "dwell_s": dwell,
            "last_dwell_s": float(state["last_dwell_s"]),
        }

    def _goal_error(self, goal: PoseStamped, pose: dict[str, Any]) -> dict[str, float]:
        dx = goal.pose.position.x - float(pose["x"])
        dy = goal.pose.position.y - float(pose["y"])
        heading = math.atan2(dy, dx)
        return {"distance_m": math.hypot(dx, dy), "heading_error_rad": wrap_angle(heading - float(pose["yaw"]))}

    def _robot_cost(self, timed: Timed | None, pose: dict[str, Any]) -> int | None:
        if timed is None or not pose.get("ok"):
            return None
        cm: Costmap = timed.msg
        res = cm.metadata.resolution
        if res <= 0:
            return None
        ix = int((float(pose["x"]) - cm.metadata.origin.position.x) / res)
        iy = int((float(pose["y"]) - cm.metadata.origin.position.y) / res)
        if ix < 0 or iy < 0 or ix >= cm.metadata.size_x or iy >= cm.metadata.size_y:
            return None
        return int(cm.data[iy * cm.metadata.size_x + ix])

    def _inspect_graph(self) -> dict[str, Any]:
        counts = Counter(name for name, _ns in self.get_node_names_and_namespaces())
        duplicates = {
            name: count
            for name, count in counts.items()
            if count > 1 and not name.startswith("transform_listener_impl_")
        }
        return {
            "duplicate_nodes": duplicates,
            "tf_publishers": self.count_publishers("/tf"),
            "tf_static_publishers": self.count_publishers("/tf_static"),
            "cmd_vel_publishers": self.count_publishers("/cmd_vel"),
            "odom_publishers": self.count_publishers("/odom"),
            "map_publishers": self.count_publishers("/map"),
        }

    def _detect_flags(self, now: float, sample: dict[str, Any]) -> None:
        self._flag_rotate_loop(now, sample)
        self._flag_cmd_odom_mismatch(now, sample)
        self._flag_odom_imu_mismatch(now, sample)
        self._flag_localization_jump(now, sample)
        self._flag_tf_dropout(now, sample)
        self._flag_replan_storm(now)
        self._flag_angular_signs(now, sample)
        self._flag_graph(now, sample)
        self._flag_costmap(now, sample)

    def _set_flag(self, name: str, now: float, detail: dict[str, Any]) -> None:
        if name not in self.flags:
            self.flags[name] = {"first_t": now, "last_t": now, "detail": detail}
            self.flag_counts[name] += 1
            self.goal_flag_counts[name] += 1
            self._write_event({"t": now, "event": "flag", "goal_id": self.goal_id, "flag": name, "detail": detail})
        else:
            self.flags[name]["last_t"] = now
            self.flags[name]["detail"] = detail

    def _clear_flag(self, name: str) -> None:
        self.flags.pop(name, None)

    def _flag_rotate_loop(self, now: float, sample: dict[str, Any]) -> None:
        cmd = sample.get("cmd_vel_nav")
        err = sample.get("goal_error")
        if not cmd or not err:
            self.rotate_start = None
            self._clear_flag("ROTATE_LOOP")
            return
        rotating = abs(cmd.get("wz", 0.0)) >= self.rotate_loop_angular_z_min and abs(cmd.get("vx", 0.0)) <= self.rotate_loop_linear_x_max
        if rotating:
            self.rotate_start = self.rotate_start or now
            duration = now - self.rotate_start
            self.longest_rotate_loop = max(self.longest_rotate_loop, duration)
            if duration >= self.rotate_loop_min_duration_s:
                self._set_flag("ROTATE_LOOP", now, {"duration_s": duration, "goal_error": err})
        else:
            self.rotate_start = None
            self._clear_flag("ROTATE_LOOP")

    def _flag_cmd_odom_mismatch(self, now: float, sample: dict[str, Any]) -> None:
        cmd = sample.get("cmd_vel")
        odom = sample.get("odom")
        if not cmd or not odom:
            return
        commanded = abs(cmd.get("vx", 0.0)) >= self.cmd_odom_linear_min or abs(cmd.get("wz", 0.0)) >= self.cmd_odom_angular_min
        still = abs(odom.get("vx", 0.0)) <= self.cmd_odom_actual_linear_max and abs(odom.get("wz", 0.0)) <= self.cmd_odom_actual_angular_max
        mismatch = abs(cmd.get("vx", 0.0) - odom.get("vx", 0.0)) + abs(cmd.get("wz", 0.0) - odom.get("wz", 0.0))
        self.mismatch_samples.append(mismatch)
        if commanded and still:
            self.cmd_mismatch_start = self.cmd_mismatch_start or now
            if now - self.cmd_mismatch_start >= self.cmd_odom_mismatch_duration_s:
                self._set_flag("CMD_ODOM_MISMATCH", now, {"duration_s": now - self.cmd_mismatch_start, "cmd": cmd, "odom": odom})
        else:
            self.cmd_mismatch_start = None
            self._clear_flag("CMD_ODOM_MISMATCH")

    def _flag_odom_imu_mismatch(self, now: float, sample: dict[str, Any]) -> None:
        odom = sample.get("odom")
        imu = sample.get("imu")
        if not odom or not imu:
            return
        diff = abs(odom.get("wz", 0.0) - imu.get("wz", 0.0))
        if diff >= self.odom_imu_yaw_mismatch_rad_s:
            self.yaw_mismatch_start = self.yaw_mismatch_start or now
            if now - self.yaw_mismatch_start >= self.odom_imu_yaw_mismatch_duration_s:
                self._set_flag("ODOM_IMU_YAW_MISMATCH", now, {"duration_s": now - self.yaw_mismatch_start, "diff_rad_s": diff})
        else:
            self.yaw_mismatch_start = None
            self._clear_flag("ODOM_IMU_YAW_MISMATCH")

    def _flag_localization_jump(self, now: float, sample: dict[str, Any]) -> None:
        pose = sample.get("pose_map")
        odom = sample.get("pose_odom")
        if not pose or not odom or not pose.get("ok") or not odom.get("ok"):
            return
        if self.prev_pose_map and self.prev_pose_odom:
            map_jump = math.hypot(pose["x"] - self.prev_pose_map["x"], pose["y"] - self.prev_pose_map["y"])
            map_yaw = abs(wrap_angle(pose["yaw"] - self.prev_pose_map["yaw"]))
            odom_move = math.hypot(odom["x"] - self.prev_pose_odom["x"], odom["y"] - self.prev_pose_odom["y"])
            odom_yaw = abs(wrap_angle(odom["yaw"] - self.prev_pose_odom["yaw"]))
            self.max_localization_jump = max(self.max_localization_jump, map_jump)
            jumped = (
                (map_jump >= self.localization_jump_translation_m or map_yaw >= self.localization_jump_yaw_rad)
                and odom_move <= self.localization_jump_odom_motion_max_m
                and odom_yaw <= self.localization_jump_odom_yaw_max_rad
            )
            if (
                jumped
            ):
                self._set_flag("LOCALIZATION_JUMP", now, {"map_jump_m": map_jump, "map_yaw_rad": map_yaw, "odom_move_m": odom_move, "odom_yaw_rad": odom_yaw})
            else:
                self._clear_flag("LOCALIZATION_JUMP")
        self.prev_pose_map = {"x": pose["x"], "y": pose["y"], "yaw": pose["yaw"]}
        self.prev_pose_odom = {"x": odom["x"], "y": odom["y"], "yaw": odom["yaw"]}

    def _flag_tf_dropout(self, now: float, sample: dict[str, Any]) -> None:
        missing = [name for name in ("pose_map", "pose_odom", "map_to_odom") if not sample.get(name, {}).get("ok")]
        if missing:
            self._set_flag("TF_DROPOUT", now, {"missing": missing})
        else:
            self._clear_flag("TF_DROPOUT")

    def _flag_replan_storm(self, now: float) -> None:
        while self.plan_updates and now - self.plan_updates[0] > self.replan_storm_window_s:
            self.plan_updates.popleft()
        if self.plan_updates:
            observed_s = max(now - self.plan_updates[0], 1.0)
            replan_rate_hz = len(self.plan_updates) / observed_s
        else:
            replan_rate_hz = 0.0
        if len(self.plan_updates) >= self.replan_storm_count and replan_rate_hz >= float(self.replan_storm_min_hz):
            self._set_flag("REPLAN_STORM", now, {"count": len(self.plan_updates), "window_s": self.replan_storm_window_s, "rate_hz": replan_rate_hz})
        else:
            self._clear_flag("REPLAN_STORM")

    def _flag_angular_signs(self, now: float, sample: dict[str, Any]) -> None:
        diag = sample.get("angular_diagnostics", {})
        window_s = float(self.angular_flip_storm_window_s)
        for times in self.angular_flip_times.values():
            while times and now - times[0] > window_s:
                times.popleft()
        cmd_nav_flips = len(self.angular_flip_times.get("cmd_vel_nav", ()))
        cmd_flips = len(self.angular_flip_times.get("cmd_vel", ()))
        threshold = int(self.angular_flip_storm_count)
        if max(cmd_nav_flips, cmd_flips) >= threshold:
            self._set_flag(
                "ANGULAR_SIGN_FLIP_STORM",
                now,
                {
                    "window_s": window_s,
                    "threshold": threshold,
                    "cmd_vel_nav_flips": cmd_nav_flips,
                    "cmd_vel_flips": cmd_flips,
                    "angular_diagnostics": diag,
                },
            )
        else:
            self._clear_flag("ANGULAR_SIGN_FLIP_STORM")

        self._flag_angular_sign_mismatch(
            now,
            "cmd_odom",
            bool(diag.get("cmd_to_odom_sign_mismatch")),
            "CMD_ODOM_ANGULAR_SIGN_MISMATCH",
            sample,
        )
        self._flag_angular_sign_mismatch(
            now,
            "cmd_imu",
            bool(diag.get("cmd_to_imu_sign_mismatch")),
            "CMD_IMU_ANGULAR_SIGN_MISMATCH",
            sample,
        )

    def _flag_angular_sign_mismatch(
        self,
        now: float,
        key: str,
        mismatched: bool,
        flag: str,
        sample: dict[str, Any],
    ) -> None:
        if mismatched:
            self.angular_sign_mismatch_start[key] = self.angular_sign_mismatch_start[key] or now
            duration = now - float(self.angular_sign_mismatch_start[key])
            if duration >= float(self.angular_sign_mismatch_duration_s):
                self._set_flag(
                    flag,
                    now,
                    {
                        "duration_s": duration,
                        "cmd_vel": sample.get("cmd_vel", {}),
                        "odom": sample.get("odom", {}),
                        "imu": sample.get("imu", {}),
                        "angular_diagnostics": sample.get("angular_diagnostics", {}),
                    },
                )
        else:
            self.angular_sign_mismatch_start[key] = None
            self._clear_flag(flag)

    def _flag_graph(self, now: float, sample: dict[str, Any]) -> None:
        graph = sample.get("graph", {})
        if graph.get("duplicate_nodes"):
            self._set_flag("DUPLICATE_NODE", now, graph["duplicate_nodes"])
        else:
            self._clear_flag("DUPLICATE_NODE")
        if graph.get("tf_static_publishers", 0) > self.expected_tf_static_publishers:
            self._set_flag("DUPLICATE_TF_STATIC", now, {"publishers": graph["tf_static_publishers"]})
        else:
            self._clear_flag("DUPLICATE_TF_STATIC")

    def _flag_costmap(self, now: float, sample: dict[str, Any]) -> None:
        costs = sample.get("costmap", {})
        blocked = {k: v for k, v in costs.items() if v is not None and v >= self.costmap_blocked_cost_min}
        if blocked:
            self._set_flag("COSTMAP_BLOCKED", now, blocked)
        else:
            self._clear_flag("COSTMAP_BLOCKED")

    def _write_event(self, event: dict[str, Any]) -> None:
        self.recent_events.append(event)
        if self.log_fh is None:
            return
        try:
            self.log_fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        except OSError as exc:
            self.get_logger().warning(f"failed to write nav diagnostics log: {exc}")

    def write_summary(self, latest: dict[str, Any]) -> None:
        if not hasattr(self, "session_summary") or not hasattr(self, "latest_summary"):
            return
        avg_mismatch = sum(self.mismatch_samples) / max(1, len(self.mismatch_samples))
        max_mismatch = max(self.mismatch_samples) if self.mismatch_samples else 0.0
        lines = [
            "AGV navigation diagnostics summary",
            f"time: {latest.get('t', 0.0):.3f}",
            f"mode: {latest.get('mode')}",
            f"goal_id: {latest.get('goal_id', 0)}",
            f"goal_elapsed_s: {latest.get('goal_elapsed_s', 0.0):.3f}",
            f"active_flags: {', '.join(sorted(self.flags)) or 'none'}",
            f"flag_counts: {dict(self.flag_counts)}",
            f"goal_flag_counts: {dict(self.goal_flag_counts)}",
            f"max_localization_jump_m: {self.max_localization_jump:.3f}",
            f"longest_rotate_loop_s: {self.longest_rotate_loop:.3f}",
            f"avg_cmd_odom_mismatch: {avg_mismatch:.3f}",
            f"max_cmd_odom_mismatch: {max_mismatch:.3f}",
            f"angular_diagnostics: {latest.get('angular_diagnostics', {})}",
            f"velocity_chain: {latest.get('velocity_chain', {})}",
            f"diag_zlac: {latest.get('diag_zlac', {})}",
            f"graph: {latest.get('graph', {})}",
            f"goal: {latest.get('goal', {})}",
            f"goal_error: {latest.get('goal_error', {})}",
            f"goal_start_distance_m: {latest.get('goal_start_distance_m', 0.0):.3f}",
            f"goal_min_distance_m: {latest.get('goal_min_distance_m', 0.0):.3f}",
            f"goal_progress_m: {latest.get('goal_progress_m', 0.0):.3f}",
            "recent_events:",
        ]
        for event in list(self.recent_events)[-20:]:
            lines.append(json.dumps(event, ensure_ascii=False, sort_keys=True))
        text = "\n".join(lines) + "\n"
        try:
            self.session_summary.write_text(text, encoding="utf-8")
            tmp = self.latest_summary.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            shutil.move(str(tmp), str(self.latest_summary))
        except OSError as exc:
            self.get_logger().warning(f"failed to write nav diagnostics summary: {exc}")

    def destroy_node(self) -> bool:
        if self.debug_active:
            try:
                self.write_summary({"t": self._now(), "mode": "shutdown", "graph": self.graph_snapshot})
            except Exception:
                pass
            self._stop_debug_diagnostics()
        return super().destroy_node()


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = NavDiagnosticsNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
