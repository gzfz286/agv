from __future__ import annotations

import json
from typing import Optional

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Bool, String

from agv_msgs.msg import BatteryState, SafetyState, TofSafetyState

from .hardware_health_core import (
    BatterySnapshot,
    ComponentSnapshot,
    HardwareHealth,
    SafetySnapshot,
    evaluate_hardware_health,
    normalize_uint8_level,
    should_update_last_seen,
)


DIAG_OK = normalize_uint8_level(DiagnosticStatus.OK)
DIAG_WARN = normalize_uint8_level(DiagnosticStatus.WARN)
DIAG_ERROR = normalize_uint8_level(DiagnosticStatus.ERROR)


class HardwareHealthNode(Node):
    def __init__(self) -> None:
        super().__init__("hardware_health")
        self._enabled = bool(self.declare_parameter("enabled", True).value)
        self._update_hz = max(0.2, float(self.declare_parameter("update_hz", 2.0).value))
        self._last_seen_min_interval_s = max(
            0.0,
            float(self.declare_parameter("last_seen_min_interval_s", 0.10).value),
        )
        self._tof_stale_io_mask = int(
            self.declare_parameter("tof_stale_io_mask", 0x40).value
        )

        self._timeouts = {
            "wheel": float(self.declare_parameter("wheel_timeout_s", 0.70).value),
            "imu": float(self.declare_parameter("imu_timeout_s", 0.70).value),
            "lidar": float(self.declare_parameter("lidar_timeout_s", 1.00).value),
            "mcu": float(self.declare_parameter("mcu_timeout_s", 0.70).value),
            "tof": float(self.declare_parameter("tof_timeout_s", 0.50).value),
            "battery": float(self.declare_parameter("battery_timeout_s", 3.00).value),
        }
        self._required = {
            "wheel": bool(self.declare_parameter("wheel_required", True).value),
            "imu": bool(self.declare_parameter("imu_required", True).value),
            "lidar": bool(self.declare_parameter("lidar_required", True).value),
            "mcu": bool(self.declare_parameter("mcu_required", True).value),
            "tof": bool(self.declare_parameter("tof_required", False).value),
            "battery": bool(self.declare_parameter("battery_required", False).value),
        }
        self._battery_warning_voltage = float(
            self.declare_parameter("battery_warning_voltage", 23.0).value
        )
        self._battery_stop_voltage = float(
            self.declare_parameter("battery_stop_voltage", 21.5).value
        )

        self._last_seen: dict[str, float] = {}
        self._wheel_diag_level = DIAG_OK
        self._wheel_diag_detail = ""
        self._emergency_stop = False
        self._bumper = False
        self._tof_stale_safety_bit = False
        self._tof_reported_stale = False
        self._battery_voltage: Optional[float] = None

        sensor_qos = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=5)
        sensor_qos.reliability = ReliabilityPolicy.BEST_EFFORT

        self.create_subscription(DiagnosticArray, "diagnostics_zlac", self._on_wheel_diag, 10)
        self.create_subscription(Odometry, "odom/wheel", self._on_odom_wheel, 10)
        self.create_subscription(Odometry, "odom", self._on_odom, 10)
        self.create_subscription(Imu, "imu/data", self._on_imu, sensor_qos)
        self.create_subscription(LaserScan, "scan", self._on_scan, sensor_qos)
        self.create_subscription(SafetyState, "safety_state", self._on_safety, 10)
        self.create_subscription(TofSafetyState, "tof_safety_state", self._on_tof, 10)
        self.create_subscription(BatteryState, "battery_state", self._on_battery, 10)

        self._status_pub = self.create_publisher(String, "hardware_health/status", 10)
        self._stop_pub = self.create_publisher(Bool, "hardware_health/stop_required", 10)
        self._diag_pub = self.create_publisher(DiagnosticArray, "diagnostics_hardware", 10)

        self.create_timer(1.0 / self._update_hz, self._tick)
        self.get_logger().info("hardware_health node started")

    def _on_wheel_diag(self, msg: DiagnosticArray) -> None:
        self._mark("wheel_diag")
        level = DIAG_OK
        details: list[str] = []
        for status in msg.status:
            status_level = normalize_uint8_level(status.level)
            level = max(level, status_level)
            if status_level != DIAG_OK and status.message:
                details.append(f"{status.name}: {status.message}")
            for value in status.values:
                if self._is_fault_value(value):
                    level = max(level, DIAG_ERROR)
                    details.append(f"{value.key}={value.value}")
        self._wheel_diag_level = level
        self._wheel_diag_detail = "; ".join(details[:4])

    def _on_odom_wheel(self, _msg: Odometry) -> None:
        self._mark("odom_wheel")

    def _on_odom(self, _msg: Odometry) -> None:
        self._mark("odom")

    def _on_imu(self, _msg: Imu) -> None:
        self._mark("imu")

    def _on_scan(self, _msg: LaserScan) -> None:
        self._mark("lidar")

    def _on_safety(self, msg: SafetyState) -> None:
        self._mark("mcu")
        self._emergency_stop = bool(msg.emergency_stop)
        self._bumper = bool(msg.bumper)
        self._tof_stale_safety_bit = bool(msg.io_bitmap & self._tof_stale_io_mask)

    def _on_tof(self, msg: TofSafetyState) -> None:
        self._mark("tof")
        self._tof_reported_stale = bool(msg.stale) and bool(msg.enabled)

    def _on_battery(self, msg: BatteryState) -> None:
        self._mark("battery")
        self._battery_voltage = float(msg.voltage)

    def _tick(self) -> None:
        now_s = self._now_s()
        if not self._enabled:
            health = HardwareHealth(
                state="ok",
                stop_required=False,
                reasons=[],
                components={},
            )
        else:
            health = evaluate_hardware_health(
                now_s=now_s,
                components=self._component_snapshots(now_s),
                safety=SafetySnapshot(
                    emergency_stop=self._emergency_stop,
                    bumper=self._bumper,
                    tof_stale=self._tof_stale_safety_bit,
                ),
                battery=BatterySnapshot(
                    voltage=self._battery_voltage,
                    warning_voltage=self._battery_warning_voltage,
                    stop_voltage=self._battery_stop_voltage,
                ),
            )
        self._publish_status(health)
        self._publish_diagnostics(health)

    def _component_snapshots(self, now_s: float) -> list[ComponentSnapshot]:
        wheel_last = self._freshest_seen("odom_wheel", "odom")
        return [
            ComponentSnapshot(
                "wheel",
                last_seen_s=wheel_last,
                timeout_s=self._timeouts["wheel"],
                required=self._required["wheel"],
                warning=self._wheel_diag_level == DIAG_WARN,
                fault=self._wheel_diag_level >= DIAG_ERROR,
                detail=self._wheel_diag_detail,
            ),
            ComponentSnapshot(
                "imu",
                last_seen_s=self._last_seen.get("imu"),
                timeout_s=self._timeouts["imu"],
                required=self._required["imu"],
            ),
            ComponentSnapshot(
                "lidar",
                last_seen_s=self._last_seen.get("lidar"),
                timeout_s=self._timeouts["lidar"],
                required=self._required["lidar"],
            ),
            ComponentSnapshot(
                "mcu",
                last_seen_s=self._last_seen.get("mcu"),
                timeout_s=self._timeouts["mcu"],
                required=self._required["mcu"],
            ),
            ComponentSnapshot(
                "tof",
                last_seen_s=self._last_seen.get("tof"),
                timeout_s=self._timeouts["tof"],
                required=self._required["tof"],
                warning=(
                    self._tof_reported_stale
                    and "tof" in self._last_seen
                    and not self._required["tof"]
                ),
                fault=(
                    self._tof_reported_stale
                    and "tof" in self._last_seen
                    and self._required["tof"]
                ),
                detail="sensor reported stale" if self._tof_reported_stale else "",
            ),
            ComponentSnapshot(
                "battery",
                last_seen_s=self._last_seen.get("battery"),
                timeout_s=self._timeouts["battery"],
                required=self._required["battery"],
            ),
        ]

    def _publish_status(self, health: HardwareHealth) -> None:
        status = String()
        status.data = json.dumps(health.as_dict(), ensure_ascii=False)
        self._status_pub.publish(status)

        stop = Bool()
        stop.data = bool(health.stop_required)
        self._stop_pub.publish(stop)

    def _publish_diagnostics(self, health: HardwareHealth) -> None:
        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.status.append(self._diagnostic_status("hardware/overall", health.state, "; ".join(health.reasons)))
        for component in health.components.values():
            msg.status.append(
                self._diagnostic_status(
                    f"hardware/{component.name}",
                    component.level,
                    component.detail or component.state,
                    values=[
                        KeyValue(key="state", value=component.state),
                        KeyValue(key="required", value=str(component.required).lower()),
                        KeyValue(key="age_s", value="" if component.age_s is None else f"{component.age_s:.3f}"),
                    ],
                )
            )
        self._diag_pub.publish(msg)

    def _diagnostic_status(
        self,
        name: str,
        level: str,
        message: str,
        values: list[KeyValue] | None = None,
    ) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = name
        status.level = self._diagnostic_level(level)
        status.message = message or level
        status.values = values or []
        return status

    def _diagnostic_level(self, level: str) -> int:
        if level in ("fault_latched", "stop_required"):
            return DiagnosticStatus.ERROR
        if level == "degraded":
            return DiagnosticStatus.WARN
        return DiagnosticStatus.OK

    def _mark(self, name: str) -> None:
        now_s = self._now_s()
        if should_update_last_seen(
            self._last_seen.get(name),
            now_s=now_s,
            min_interval_s=self._last_seen_min_interval_s,
        ):
            self._last_seen[name] = now_s

    def _freshest_seen(self, *names: str) -> float | None:
        values = [self._last_seen[name] for name in names if name in self._last_seen]
        if not values:
            return None
        return max(values)

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds / 1_000_000_000.0

    def _is_fault_value(self, value: KeyValue) -> bool:
        key = value.key.lower()
        if "fault" not in key and "error" not in key:
            return False
        text = value.value.strip().lower()
        return text not in ("", "0", "0x0", "false", "none", "ok")


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = HardwareHealthNode()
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
