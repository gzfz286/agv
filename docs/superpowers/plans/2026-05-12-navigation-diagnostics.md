# Navigation Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a read-only navigation diagnostics black box that records why the AGV rotates, drifts, loses TF, or diverges between command, odom, IMU, localization, plan, and costmap.

**Architecture:** Implement one always-on Python node in `agv_nav` named `nav_diagnostics_node`. The node subscribes to navigation, odometry, IMU, action status, diagnostic, and costmap topics; samples TF; emits JSONL events and rolling summary text under `~/agv_ws/log/nav_diagnostics`. It is launched next to `nav_orchestrator` and never publishes control commands.

**Tech Stack:** ROS 2 Humble, `rclpy`, `tf2_ros`, standard ROS messages, `nav2_msgs`, pytest source tests.

---

## File Structure

- Create `src/agv_nav/agv_nav/nav_diagnostics_node.py`
  - Main diagnostic node, data cache, sampling loop, flag detectors, JSONL writer, summary writer, log rotation.
- Create `src/agv_nav/config/nav_diagnostics.yaml`
  - Thresholds, logging rates, output directory, retention limits.
- Modify `src/agv_nav/setup.py`
  - Install config and add `nav_diagnostics_node` console script.
- Modify `src/agv_nav/package.xml`
  - Add runtime dependencies: `action_msgs`, `sensor_msgs`, `diagnostic_msgs`, `tf2_ros`.
- Modify `src/agv_nav/launch/nav.launch.py`
  - Launch `nav_diagnostics` alongside `nav_orchestrator`.
- Create `src/agv_nav/test/test_nav_diagnostics_source.py`
  - Source-level tests for installation, launch integration, config thresholds, detector names, summary writing, and read-only behavior.

## Task 1: Add Source Tests For Diagnostic Integration

**Files:**
- Create: `src/agv_nav/test/test_nav_diagnostics_source.py`

- [ ] **Step 1: Write failing source tests**

Create `src/agv_nav/test/test_nav_diagnostics_source.py` with:

```python
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "src" / "agv_nav"
SOURCE = PKG / "agv_nav" / "nav_diagnostics_node.py"
SETUP = PKG / "setup.py"
LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "nav_diagnostics.yaml"
PACKAGE = PKG / "package.xml"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_diagnostics_node_is_installed_and_launched():
    setup = _text(SETUP)
    launch = _text(LAUNCH)

    assert "nav_diagnostics_node = agv_nav.nav_diagnostics_node:main" in setup
    assert "executable='nav_diagnostics_node'" in launch
    assert "name='nav_diagnostics'" in launch
    assert "nav_diagnostics.yaml" in launch


def test_diagnostics_config_contains_industrial_thresholds():
    config = _text(CONFIG)

    required = [
        "baseline_hz: 1.0",
        "navigation_hz: 10.0",
        "rotate_loop_min_duration_s: 5.0",
        "cmd_odom_mismatch_duration_s: 2.0",
        "localization_jump_translation_m: 0.20",
        "localization_jump_yaw_deg: 8.0",
        "tf_dropout_s: 0.5",
        "replan_storm_count: 5",
        "max_sessions: 20",
        "max_total_mb: 200",
    ]
    for item in required:
        assert item in config


def test_diagnostics_source_records_required_topics_and_flags():
    source = _text(SOURCE)

    topics = [
        "/goal_pose",
        "/plan",
        "/cmd_vel_nav",
        "/cmd_vel",
        "/odom",
        "/odom/wheel",
        "/imu/data",
        "/navigate_to_pose/_action/status",
        "/diagnostics_zlac",
        "/local_costmap/costmap_raw",
        "/global_costmap/costmap_raw",
    ]
    for topic in topics:
        assert topic in source

    flags = [
        "ROTATE_LOOP",
        "CMD_ODOM_MISMATCH",
        "ODOM_IMU_YAW_MISMATCH",
        "LOCALIZATION_JUMP",
        "TF_DROPOUT",
        "REPLAN_STORM",
        "DUPLICATE_NODE",
        "DUPLICATE_TF_STATIC",
        "COSTMAP_BLOCKED",
    ]
    for flag in flags:
        assert flag in source


def test_diagnostics_source_writes_jsonl_and_latest_summary():
    source = _text(SOURCE)

    assert "nav_diag_" in source
    assert ".jsonl" in source
    assert "latest_nav_summary.txt" in source
    assert "json.dumps" in source
    assert "write_summary" in source


def test_diagnostics_node_is_read_only():
    source = _text(SOURCE)
    forbidden = [
        "create_publisher",
        "create_client",
        "call_async",
        "send_goal",
        "publish(",
        "/cmd_vel:",
    ]
    for token in forbidden:
        assert token not in source


def test_package_declares_runtime_dependencies():
    package = _text(PACKAGE)
    for dep in ["action_msgs", "sensor_msgs", "diagnostic_msgs", "tf2_ros"]:
        assert f"<exec_depend>{dep}</exec_depend>" in package
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
python -m pytest src\agv_nav\test\test_nav_diagnostics_source.py -q
```

Expected: fail because `nav_diagnostics_node.py` and `nav_diagnostics.yaml` do not exist and setup/launch are not wired.

## Task 2: Add Diagnostic Configuration

**Files:**
- Create: `src/agv_nav/config/nav_diagnostics.yaml`

- [ ] **Step 1: Create config file**

Create `src/agv_nav/config/nav_diagnostics.yaml`:

```yaml
nav_diagnostics:
  ros__parameters:
    baseline_hz: 1.0
    navigation_hz: 10.0
    summary_period_s: 2.0
    graph_check_period_s: 5.0
    output_dir: "/home/ok/agv_ws/log/nav_diagnostics"
    max_sessions: 20
    max_total_mb: 200

    rotate_loop_angular_z_min: 0.35
    rotate_loop_linear_x_max: 0.03
    rotate_loop_min_duration_s: 5.0
    rotate_loop_goal_progress_min_m: 0.03

    cmd_odom_linear_min: 0.08
    cmd_odom_angular_min: 0.25
    cmd_odom_actual_linear_max: 0.03
    cmd_odom_actual_angular_max: 0.08
    cmd_odom_mismatch_duration_s: 2.0

    odom_imu_yaw_mismatch_rad_s: 0.25
    odom_imu_yaw_mismatch_duration_s: 2.0

    localization_jump_translation_m: 0.20
    localization_jump_yaw_deg: 8.0
    localization_jump_odom_motion_max_m: 0.05
    localization_jump_odom_yaw_max_deg: 2.0

    tf_dropout_s: 0.5
    replan_storm_count: 5
    replan_storm_window_s: 10.0

    expected_tf_static_publishers: 4
    costmap_blocked_cost_min: 253
```

- [ ] **Step 2: Run config test**

Run:

```powershell
python -m pytest src\agv_nav\test\test_nav_diagnostics_source.py::test_diagnostics_config_contains_industrial_thresholds -q
```

Expected: pass once config exists.

## Task 3: Implement The Diagnostic Node

**Files:**
- Create: `src/agv_nav/agv_nav/nav_diagnostics_node.py`

- [ ] **Step 1: Create read-only node implementation**

Create `src/agv_nav/agv_nav/nav_diagnostics_node.py` with these components:

```python
from __future__ import annotations

import json
import math
import os
import shutil
import time
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import rclpy
from action_msgs.msg import GoalStatusArray
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import PoseStamped, TransformStamped, Twist
from nav2_msgs.msg import Costmap
from nav_msgs.msg import Odometry, Path as NavPath
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Imu
from tf2_ros import Buffer, TransformException, TransformListener


@dataclass
class Timed:
    msg: Any
    t: float


def yaw_from_quat(q: Any) -> float:
    siny = 2.0 * (q.w * q.z + q.x * q.y)
    cosy = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny, cosy)


def wrap_angle(v: float) -> float:
    while v > math.pi:
        v -= 2.0 * math.pi
    while v < -math.pi:
        v += 2.0 * math.pi
    return v


def path_length(path: NavPath) -> float:
    total = 0.0
    poses = path.poses
    for a, b in zip(poses, poses[1:]):
        dx = b.pose.position.x - a.pose.position.x
        dy = b.pose.position.y - a.pose.position.y
        total += math.hypot(dx, dy)
    return total


class NavDiagnosticsNode(Node):
    def __init__(self) -> None:
        super().__init__("nav_diagnostics")
        self._declare_params()
        self._load_params()

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        self.goal: Timed | None = None
        self.plan: Timed | None = None
        self.cmd_vel_nav: Timed | None = None
        self.cmd_vel: Timed | None = None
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

        self._open_logs()
        self._subscribe()

        self.timer = self.create_timer(1.0 / max(self.navigation_hz, 1.0), self._tick)
        self.get_logger().info(f"nav diagnostics logging to {self.session_jsonl}")

    def _declare_params(self) -> None:
        defaults = {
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
            "expected_tf_static_publishers": 4,
            "costmap_blocked_cost_min": 253,
        }
        for key, value in defaults.items():
            self.declare_parameter(key, value)

    def _load_params(self) -> None:
        for p in self._parameters:
            setattr(self, p, self.get_parameter(p).value)
        self.output_dir = str(Path(str(self.output_dir)).expanduser())
        self.localization_jump_yaw_rad = math.radians(float(self.localization_jump_yaw_deg))
        self.localization_jump_odom_yaw_max_rad = math.radians(float(self.localization_jump_odom_yaw_max_deg))

    def _open_logs(self) -> None:
        out = Path(self.output_dir)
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

        self.create_subscription(PoseStamped, "/goal_pose", self._cb("goal"), latched)
        self.create_subscription(NavPath, "/plan", self._on_plan, 10)
        self.create_subscription(Twist, "/cmd_vel_nav", self._cb("cmd_vel_nav"), 10)
        self.create_subscription(Twist, "/cmd_vel", self._cb("cmd_vel"), 10)
        self.create_subscription(Odometry, "/odom", self._cb("odom"), 20)
        self.create_subscription(Odometry, "/odom/wheel", self._cb("odom_wheel"), 20)
        self.create_subscription(Imu, "/imu/data", self._cb("imu"), sensor)
        self.create_subscription(GoalStatusArray, "/navigate_to_pose/_action/status", self._cb("nav_status"), 10)
        self.create_subscription(DiagnosticArray, "/diagnostics_zlac", self._cb("diag_zlac"), 10)
        self.create_subscription(Costmap, "/local_costmap/costmap_raw", self._cb("local_costmap"), sensor)
        self.create_subscription(Costmap, "/global_costmap/costmap_raw", self._cb("global_costmap"), sensor)

    def _cb(self, name: str):
        def inner(msg: Any) -> None:
            setattr(self, name, Timed(msg, self._now()))
        return inner

    def _on_plan(self, msg: NavPath) -> None:
        self.plan = Timed(msg, self._now())
        self.plan_updates.append(self._now())

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9

    def _tick(self) -> None:
        now = self._now()
        navigating = self._is_navigating(now)
        period = 1.0 / (self.navigation_hz if navigating else self.baseline_hz)
        if hasattr(self, "_last_sample_t") and now - self._last_sample_t < period * 0.9:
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
        try:
            tfm = self.tf_buffer.lookup_transform(target, source, rclpy.time.Time())
            return self._tf_to_pose(tfm, True)
        except TransformException as exc:
            return {"ok": False, "error": str(exc)}

    def _tf_to_pose(self, tfm: TransformStamped, ok: bool) -> dict[str, Any]:
        yaw = yaw_from_quat(tfm.transform.rotation)
        return {
            "ok": ok,
            "x": tfm.transform.translation.x,
            "y": tfm.transform.translation.y,
            "yaw": yaw,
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
        self._add_cached(sample, "goal", self.goal, self._goal_dict, now)
        self._add_cached(sample, "cmd_vel_nav", self.cmd_vel_nav, self._twist_dict, now)
        self._add_cached(sample, "cmd_vel", self.cmd_vel, self._twist_dict, now)
        self._add_cached(sample, "odom", self.odom, self._odom_dict, now)
        self._add_cached(sample, "odom_wheel", self.odom_wheel, self._odom_dict, now)
        self._add_cached(sample, "imu", self.imu, self._imu_dict, now)
        self._add_cached(sample, "plan", self.plan, self._plan_dict, now)
        self._add_cached(sample, "nav_status", self.nav_status, self._status_dict, now)
        sample["costmap"] = {
            "local_robot_cost": self._robot_cost(self.local_costmap, pose_map),
            "global_robot_cost": self._robot_cost(self.global_costmap, pose_map),
        }
        if self.goal and pose_map.get("ok"):
            sample["goal_error"] = self._goal_error(self.goal.msg, pose_map)
        return sample

    def _add_cached(self, sample: dict[str, Any], key: str, value: Timed | None, conv, now: float) -> None:
        if value is None:
            return
        item = conv(value.msg)
        if isinstance(item, dict):
            item["age_s"] = max(0.0, now - value.t)
        sample[key] = item

    def _goal_dict(self, msg: PoseStamped) -> dict[str, float]:
        return {
            "x": msg.pose.position.x,
            "y": msg.pose.position.y,
            "yaw": yaw_from_quat(msg.pose.orientation),
        }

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

    def _goal_error(self, goal: PoseStamped, pose: dict[str, Any]) -> dict[str, float]:
        dx = goal.pose.position.x - float(pose["x"])
        dy = goal.pose.position.y - float(pose["y"])
        heading = math.atan2(dy, dx)
        return {
            "distance_m": math.hypot(dx, dy),
            "heading_error_rad": wrap_angle(heading - float(pose["yaw"])),
        }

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
        self._flag_graph(sample)
        self._flag_costmap(sample)

    def _set_flag(self, name: str, now: float, detail: dict[str, Any]) -> None:
        if name not in self.flags:
            self.flags[name] = {"first_t": now, "last_t": now, "detail": detail}
            self.flag_counts[name] += 1
            self._write_event({"t": now, "event": "flag", "flag": name, "detail": detail})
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
            if (map_jump >= self.localization_jump_translation_m or map_yaw >= self.localization_jump_yaw_rad) and odom_move <= self.localization_jump_odom_motion_max_m and odom_yaw <= self.localization_jump_odom_yaw_max_rad:
                self._set_flag("LOCALIZATION_JUMP", now, {"map_jump_m": map_jump, "map_yaw_rad": map_yaw, "odom_move_m": odom_move, "odom_yaw_rad": odom_yaw})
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
        if len(self.plan_updates) >= self.replan_storm_count:
            self._set_flag("REPLAN_STORM", now, {"count": len(self.plan_updates), "window_s": self.replan_storm_window_s})
        else:
            self._clear_flag("REPLAN_STORM")

    def _flag_graph(self, sample: dict[str, Any]) -> None:
        now = sample["t"]
        graph = sample.get("graph", {})
        if graph.get("duplicate_nodes"):
            self._set_flag("DUPLICATE_NODE", now, graph["duplicate_nodes"])
        else:
            self._clear_flag("DUPLICATE_NODE")
        if graph.get("tf_static_publishers", 0) > self.expected_tf_static_publishers:
            self._set_flag("DUPLICATE_TF_STATIC", now, {"publishers": graph["tf_static_publishers"]})
        else:
            self._clear_flag("DUPLICATE_TF_STATIC")

    def _flag_costmap(self, sample: dict[str, Any]) -> None:
        now = sample["t"]
        costs = sample.get("costmap", {})
        blocked = {k: v for k, v in costs.items() if v is not None and v >= self.costmap_blocked_cost_min}
        if blocked:
            self._set_flag("COSTMAP_BLOCKED", now, blocked)
        else:
            self._clear_flag("COSTMAP_BLOCKED")

    def _write_event(self, event: dict[str, Any]) -> None:
        self.recent_events.append(event)
        try:
            self.log_fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
        except OSError as exc:
            self.get_logger().warning(f"failed to write nav diagnostics log: {exc}")

    def write_summary(self, latest: dict[str, Any]) -> None:
        lines = [
            "AGV navigation diagnostics summary",
            f"time: {latest.get('t'):.3f}",
            f"mode: {latest.get('mode')}",
            f"active_flags: {', '.join(sorted(self.flags)) or 'none'}",
            f"flag_counts: {dict(self.flag_counts)}",
            f"max_localization_jump_m: {self.max_localization_jump:.3f}",
            f"longest_rotate_loop_s: {self.longest_rotate_loop:.3f}",
            f"avg_cmd_odom_mismatch: {sum(self.mismatch_samples) / max(1, len(self.mismatch_samples)):.3f}",
            f"max_cmd_odom_mismatch: {max(self.mismatch_samples) if self.mismatch_samples else 0.0:.3f}",
            f"graph: {latest.get('graph', {})}",
            f"goal_error: {latest.get('goal_error', {})}",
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
        try:
            self.write_summary({"t": self._now(), "mode": "shutdown", "graph": self.graph_snapshot})
            self.log_fh.close()
        except Exception:
            pass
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
```

- [ ] **Step 2: Run source tests**

Run:

```powershell
python -m pytest src\agv_nav\test\test_nav_diagnostics_source.py -q
```

Expected: tests still fail only for setup, launch, and package wiring.

## Task 4: Wire Package, Launch, And Dependencies

**Files:**
- Modify: `src/agv_nav/setup.py`
- Modify: `src/agv_nav/package.xml`
- Modify: `src/agv_nav/launch/nav.launch.py`

- [ ] **Step 1: Add console script in setup.py**

Change `entry_points` to include:

```python
entry_points={
    'console_scripts': [
        'nav_orchestrator_node = agv_nav.nav_orchestrator_node:main',
        'nav_diagnostics_node = agv_nav.nav_diagnostics_node:main',
    ],
},
```

- [ ] **Step 2: Add package dependencies**

In `src/agv_nav/package.xml`, add:

```xml
  <exec_depend>action_msgs</exec_depend>
  <exec_depend>sensor_msgs</exec_depend>
  <exec_depend>diagnostic_msgs</exec_depend>
  <exec_depend>tf2_ros</exec_depend>
```

- [ ] **Step 3: Launch diagnostics node with config**

Change `src/agv_nav/launch/nav.launch.py` imports:

```python
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
```

Change launch body to:

```python
def generate_launch_description():
    diagnostics_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'), 'config', 'nav_diagnostics.yaml'
    ])
    return LaunchDescription([
        Node(
            package='agv_nav',
            executable='nav_orchestrator_node',
            name='nav_orchestrator',
            output='screen',
        ),
        Node(
            package='agv_nav',
            executable='nav_diagnostics_node',
            name='nav_diagnostics',
            output='screen',
            parameters=[diagnostics_params],
        ),
    ])
```

- [ ] **Step 4: Run source tests**

Run:

```powershell
python -m pytest src\agv_nav\test\test_nav_diagnostics_source.py -q
```

Expected: all tests in this file pass.

## Task 5: Run Local Regression Tests

**Files:**
- No code changes.

- [ ] **Step 1: Run nav tests**

Run:

```powershell
python -m pytest src\agv_nav\test -q
```

Expected: all `agv_nav` tests pass.

- [ ] **Step 2: Run related stack source tests**

Run:

```powershell
python -m pytest src\agv_lidar_s3\test src\agv_nav\test src\agv_slam\test src\agv_ui\test\test_maps_workflow_source.py -q
```

Expected: all selected tests pass.

## Task 6: Deploy To Target And Validate

**Files:**
- Remote paths under `/home/ok/agv_ws/src/agv_nav/`.

- [ ] **Step 1: Stop target navigation safely**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; . /opt/ros/humble/setup.bash; . install/setup.bash; ros2 service call /stop_navigation std_srvs/srv/Trigger '{}' || true; ros2 service call /wheel_set_enable std_srvs/srv/SetBool '{data: false}' || true"
```

Expected: navigation stops or reports no stack; wheel disabled or already disabled.

- [ ] **Step 2: Copy changed files**

Run:

```powershell
scp src\agv_nav\agv_nav\nav_diagnostics_node.py ok@192.168.4.26:~/agv_ws/src/agv_nav/agv_nav/nav_diagnostics_node.py
scp src\agv_nav\config\nav_diagnostics.yaml ok@192.168.4.26:~/agv_ws/src/agv_nav/config/nav_diagnostics.yaml
scp src\agv_nav\setup.py ok@192.168.4.26:~/agv_ws/src/agv_nav/setup.py
scp src\agv_nav\package.xml ok@192.168.4.26:~/agv_ws/src/agv_nav/package.xml
scp src\agv_nav\launch\nav.launch.py ok@192.168.4.26:~/agv_ws/src/agv_nav/launch/nav.launch.py
scp src\agv_nav\test\test_nav_diagnostics_source.py ok@192.168.4.26:~/agv_ws/src/agv_nav/test/test_nav_diagnostics_source.py
```

Expected: all copies complete without errors.

- [ ] **Step 3: Build agv_nav on target**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; . /opt/ros/humble/setup.bash; colcon build --packages-select agv_nav --symlink-install"
```

Expected: build summary reports `1 package finished`.

- [ ] **Step 4: Run target tests**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; . /opt/ros/humble/setup.bash; . install/setup.bash; PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest src/agv_nav/test src/agv_lidar_s3/test src/agv_slam/test src/agv_ui/test/test_maps_workflow_source.py -q"
```

Expected: all selected tests pass.

- [ ] **Step 5: Restart full stack with display**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; export DISPLAY=:0; export XAUTHORITY=/home/ok/.Xauthority; . /opt/ros/humble/setup.bash; . install/setup.bash; nohup ros2 launch agv_bringup agv_full.launch.py use_real_hw:=true use_real_camera:=false > log/agv_full_20260512_nav_diagnostics.log 2>&1 < /dev/null & echo FULL_PID:$!"
```

Expected: full stack starts.

- [ ] **Step 6: Confirm diagnostics node and files**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; . /opt/ros/humble/setup.bash; . install/setup.bash; sleep 6; ros2 node list | grep nav_diagnostics; ls -l log/nav_diagnostics/latest_nav_summary.txt; tail -n 40 log/nav_diagnostics/latest_nav_summary.txt"
```

Expected:

- `/nav_diagnostics` appears in node list.
- `latest_nav_summary.txt` exists.
- Summary contains mode, flags, graph counts, recent events.

## Task 7: Collect One Navigation Diagnostic Snapshot

**Files:**
- No code changes.

- [ ] **Step 1: Ask operator to run one short navigation**

Instruction to operator:

```text
请加载 map_001，点启动导航，点一个 1 米以内目标，让车跑 10-20 秒。如果出现转圈，先停止导航。
```

- [ ] **Step 2: Pull latest summary**

Run:

```powershell
ssh ok@192.168.4.26 "cd ~/agv_ws; tail -n 120 log/nav_diagnostics/latest_nav_summary.txt; ls -lt log/nav_diagnostics | head"
```

Expected: summary includes any active flags such as `ROTATE_LOOP`, `ODOM_IMU_YAW_MISMATCH`, `LOCALIZATION_JUMP`, or `COSTMAP_BLOCKED`.

- [ ] **Step 3: Report next tuning target**

Use summary evidence:

- If `ROTATE_LOOP` only: tune Nav2 rotate-to-heading behavior.
- If `CMD_ODOM_MISMATCH`: inspect wheel enable, wheel response, velocity smoother, or motor controller.
- If `ODOM_IMU_YAW_MISMATCH`: tune EKF IMU/wheel yaw fusion.
- If `LOCALIZATION_JUMP`: tune slam_toolbox localization or lidar TF/extrinsics.
- If `COSTMAP_BLOCKED`: tune costmap obstacle/inflation/self-filter.

## Self-Review Checklist

- Spec coverage: every design requirement maps to tasks 1-7.
- Marker scan: no unfinished markers remain.
- Type consistency: node name, file names, config path, console script, and launch executable all use `nav_diagnostics_node` / `nav_diagnostics`.
- Scope control: plan only adds read-only diagnostics and does not tune navigation behavior.
