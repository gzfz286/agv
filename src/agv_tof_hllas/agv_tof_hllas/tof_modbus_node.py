from __future__ import annotations

import json
import time
from typing import Dict

import rclpy
from agv_msgs.msg import TofSafetyState
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String
from std_srvs.srv import SetBool

from .hllas_modbus import (
    DEFAULT_SENSOR_IDS,
    SENSOR_ORDER,
    SensorReading,
    build_read_distance_request,
    compute_pair_alignment,
    parse_distance_response,
    summarize_readings,
)


class HllasTofModbusNode(Node):
    def __init__(self) -> None:
        super().__init__("hllas_tof_modbus_node")
        self._port = str(self.declare_parameter("port", "/dev/agv_tof").value)
        self._baudrate = int(self.declare_parameter("baudrate", 9600).value)
        self._serial_timeout_s = float(
            self.declare_parameter("serial_timeout_s", 0.05).value
        )
        self._inter_request_delay_s = float(
            self.declare_parameter("inter_request_delay_s", 0.01).value
        )
        self._poll_period_s = float(self.declare_parameter("poll_period_s", 0.10).value)
        self._stop_distance_m = float(
            self.declare_parameter("stop_distance_m", 0.45).value
        )
        self._warning_distance_m = float(
            self.declare_parameter("warning_distance_m", 0.80).value
        )
        self._max_distance_m = float(self.declare_parameter("max_distance_m", 4.0).value)
        self._baseline_m = float(self.declare_parameter("baseline_m", 0.29).value)
        self._tof_collision_enabled = bool(
            self.declare_parameter("tof_collision_enabled", True).value
        )
        self._sensor_ids = {
            "front_left": int(
                self.declare_parameter("front_left_id", DEFAULT_SENSOR_IDS["front_left"]).value
            ),
            "front_right": int(
                self.declare_parameter("front_right_id", DEFAULT_SENSOR_IDS["front_right"]).value
            ),
            "rear_left": int(
                self.declare_parameter("rear_left_id", DEFAULT_SENSOR_IDS["rear_left"]).value
            ),
            "rear_right": int(
                self.declare_parameter("rear_right_id", DEFAULT_SENSOR_IDS["rear_right"]).value
            ),
        }
        self._serial = None
        self._last_open_warning_s = 0.0

        latched_qos = QoSProfile(depth=1)
        latched_qos.reliability = ReliabilityPolicy.RELIABLE
        latched_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self._tof_pub = self.create_publisher(TofSafetyState, "tof_safety_state", 10)
        self._enabled_pub = self.create_publisher(Bool, "tof_collision_enabled", latched_qos)
        self._status_pub = self.create_publisher(String, "tof_modbus/status", 10)
        self._alignment_pub = self.create_publisher(String, "tof_alignment/status", 10)
        self._set_enabled_srv = self.create_service(SetBool, "set_tof_collision_enabled", self._on_set_tof_collision_enabled)
        self._publish_enabled()
        self.create_timer(max(0.02, self._poll_period_s), self._poll_once)
        self.get_logger().info(
            f"HL-LAS1-4M TOF node polling {self._port} @ {self._baudrate}, "
            f"ids={self._sensor_ids}, baseline={self._baseline_m:.3f}m"
        )

    def _poll_once(self) -> None:
        readings = self._poll_readings()
        summary = summarize_readings(
            readings,
            enabled=self._tof_collision_enabled,
            stop_distance_m=self._stop_distance_m,
            warning_distance_m=self._warning_distance_m,
            max_distance_m=self._max_distance_m,
        )
        self._publish_tof_summary(summary)
        self._publish_status(summary, readings)
        self._publish_alignment(summary)

    def _poll_readings(self) -> Dict[str, SensorReading]:
        readings: Dict[str, SensorReading] = {}
        if not self._ensure_serial_open():
            for name in SENSOR_ORDER:
                readings[name] = SensorReading(
                    sensor_id=self._sensor_ids[name],
                    distance_mm=None,
                    ok=False,
                )
            return readings

        for name in SENSOR_ORDER:
            sensor_id = self._sensor_ids[name]
            readings[name] = self._read_distance(name, sensor_id)
            if self._inter_request_delay_s > 0.0:
                time.sleep(self._inter_request_delay_s)
        return readings

    def _ensure_serial_open(self) -> bool:
        if self._serial is not None and getattr(self._serial, "is_open", False):
            return True
        try:
            import serial

            self._serial = serial.Serial(
                self._port,
                self._baudrate,
                bytesize=8,
                parity="N",
                stopbits=1,
                timeout=max(0.01, self._serial_timeout_s),
            )
            self.get_logger().info(f"opened TOF Modbus port {self._port}")
            return True
        except Exception as exc:
            self._serial = None
            now_s = self.get_clock().now().nanoseconds / 1_000_000_000.0
            if now_s - self._last_open_warning_s > 2.0:
                self._last_open_warning_s = now_s
                self.get_logger().warning(f"cannot open TOF port {self._port}: {exc}")
            return False

    def _read_distance(self, name: str, sensor_id: int) -> SensorReading:
        try:
            self._serial.reset_input_buffer()
            self._serial.write(build_read_distance_request(sensor_id))
            self._serial.flush()
            response = self._serial.read(7)
            distance_mm = parse_distance_response(sensor_id, response)
            return SensorReading(
                sensor_id=sensor_id,
                distance_mm=distance_mm,
                ok=distance_mm is not None,
            )
        except Exception as exc:
            self.get_logger().warning(f"TOF {name} id={sensor_id} read failed: {exc}")
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None
            return SensorReading(sensor_id=sensor_id, distance_mm=None, ok=False)

    def _publish_tof_summary(self, summary) -> None:
        msg = TofSafetyState()
        msg.stamp = self.get_clock().now().to_msg()
        msg.enabled = bool(summary.enabled)
        msg.front_stop = bool(summary.front_stop)
        msg.rear_stop = bool(summary.rear_stop)
        msg.stale = bool(summary.stale)
        msg.stale_mask = int(summary.stale_mask)
        msg.front_min_m = float(summary.front_min_m)
        msg.rear_min_m = float(summary.rear_min_m)
        msg.front_left_m = float(summary.front_left_m)
        msg.front_right_m = float(summary.front_right_m)
        msg.rear_left_m = float(summary.rear_left_m)
        msg.rear_right_m = float(summary.rear_right_m)
        msg.level = str(summary.level)
        msg.blocked_direction = str(summary.blocked_direction)
        self._tof_pub.publish(msg)

    def _publish_status(self, summary, readings: Dict[str, SensorReading]) -> None:
        msg = String()
        msg.data = json.dumps(
            {
                "enabled": bool(summary.enabled),
                "level": summary.level,
                "blocked_direction": summary.blocked_direction,
                "stale": bool(summary.stale),
                "stale_mask": int(summary.stale_mask),
                "distances_m": {
                    "front_left": summary.front_left_m,
                    "front_right": summary.front_right_m,
                    "rear_left": summary.rear_left_m,
                    "rear_right": summary.rear_right_m,
                },
                "sensor_ids": self._sensor_ids,
                "ok": {name: bool(reading.ok) for name, reading in readings.items()},
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        self._status_pub.publish(msg)

    def _publish_alignment(self, summary) -> None:
        front = compute_pair_alignment(
            summary.front_left_m,
            summary.front_right_m,
            baseline_m=self._baseline_m,
        )
        rear = compute_pair_alignment(
            summary.rear_left_m,
            summary.rear_right_m,
            baseline_m=self._baseline_m,
        )
        msg = String()
        msg.data = json.dumps(
            {
                "baseline_m": self._baseline_m,
                "front": _alignment_dict(front),
                "rear": _alignment_dict(rear),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        self._alignment_pub.publish(msg)

    def _on_set_tof_collision_enabled(self, request, response):
        self._tof_collision_enabled = bool(request.data)
        self._publish_enabled()
        response.success = True
        response.message = (
            "TOF collision guard enabled"
            if self._tof_collision_enabled
            else "TOF collision guard disabled"
        )
        return response

    def _publish_enabled(self) -> None:
        msg = Bool()
        msg.data = bool(self._tof_collision_enabled)
        self._enabled_pub.publish(msg)


def _alignment_dict(alignment) -> dict | None:
    if alignment is None:
        return None
    return {
        "center_m": alignment.center_m,
        "right_minus_left_m": alignment.right_minus_left_m,
        "angle_rad": alignment.angle_rad,
        "angle_deg": alignment.angle_deg,
    }


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = HllasTofModbusNode()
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
