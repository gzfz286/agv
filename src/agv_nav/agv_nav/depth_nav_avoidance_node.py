from __future__ import annotations

import json

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String

from .depth_avoidance_core import (
    DepthAvoidanceConfig,
    DepthCommand,
    compute_nav_avoidance,
    extract_sector_distances,
    is_depth_observation_fresh,
)


class DepthNavAvoidanceNode(Node):
    def __init__(self) -> None:
        super().__init__("depth_nav_avoidance_node")
        self._cfg = self._read_config()
        self._depth_timeout_s = float(
            self.declare_parameter("depth_timeout_s", 1.0).value
        )
        self._latest_distances = (float("inf"), float("inf"), float("inf"))
        self._last_depth_time_s: float | None = None

        self.create_subscription(
            Image,
            "/camera/depth/image_raw",
            self._on_depth_image,
            qos_profile_sensor_data,
        )
        self.create_subscription(Twist, "/cmd_vel_nav", self._on_cmd_vel, 10)
        self._cmd_pub = self.create_publisher(Twist, "/cmd_vel_depth_avoid", 10)
        self._status_pub = self.create_publisher(
            String,
            "/depth_nav_avoidance/status",
            10,
        )
        self.get_logger().info("depth_nav_avoidance_node started")

    def _read_config(self) -> DepthAvoidanceConfig:
        return DepthAvoidanceConfig(
            enabled=bool(self.declare_parameter("enabled", True).value),
            slow_distance=float(self.declare_parameter("slow_distance", 0.9).value),
            avoid_distance=float(self.declare_parameter("avoid_distance", 0.6).value),
            stop_distance=float(self.declare_parameter("stop_distance", 0.35).value),
            side_clearance=float(self.declare_parameter("side_clearance", 0.20).value),
            max_avoid_angular_z=float(
                self.declare_parameter("max_avoid_angular_z", 0.25).value
            ),
            min_depth=float(self.declare_parameter("min_depth", 0.2).value),
            max_depth=float(self.declare_parameter("max_depth", 1.5).value),
            trigger_frames=int(self.declare_parameter("trigger_frames", 2).value),
        )

    def _on_depth_image(self, msg: Image) -> None:
        frame = self._decode_depth_image(msg)
        if frame is None or frame.size == 0:
            return
        self._latest_distances = extract_sector_distances(frame, self._cfg)
        self._last_depth_time_s = self._now_s()

    def _on_cmd_vel(self, msg: Twist) -> None:
        linear_x = float(msg.linear.x)
        angular_z = float(msg.angular.z)

        if not self._cfg.enabled:
            self._publish_twist(linear_x, angular_z)
            self._publish_status("disabled", linear_x, angular_z, depth_fresh=False)
            return

        if not self._depth_is_fresh():
            self._publish_twist(linear_x, angular_z)
            self._publish_status("depth_stale", linear_x, angular_z, depth_fresh=False)
            return

        left_distance, center_distance, right_distance = self._latest_distances
        decision = compute_nav_avoidance(
            command=DepthCommand(linear_x=linear_x, angular_z=angular_z),
            left_distance=float(left_distance),
            center_distance=float(center_distance),
            right_distance=float(right_distance),
            config=self._cfg,
        )
        self._publish_twist(decision.linear_x, decision.angular_z)
        self._publish_status(decision.state, decision.linear_x, decision.angular_z)

    def _publish_twist(self, linear_x: float, angular_z: float) -> None:
        out = Twist()
        out.linear.x = float(linear_x)
        out.angular.z = float(angular_z)
        self._cmd_pub.publish(out)

    def _publish_status(
        self,
        state: str,
        linear_x: float,
        angular_z: float,
        depth_fresh: bool | None = None,
    ) -> None:
        now_s = self._now_s()
        if depth_fresh is None:
            depth_fresh = is_depth_observation_fresh(
                self._last_depth_time_s,
                now_s,
                self._depth_timeout_s,
            )
        left_distance, center_distance, right_distance = self._latest_distances
        depth_age_s = (
            None
            if self._last_depth_time_s is None
            else max(0.0, now_s - self._last_depth_time_s)
        )
        msg = String()
        msg.data = json.dumps(
            {
                "state": state,
                "linear_x": float(linear_x),
                "angular_z": float(angular_z),
                "left_distance": self._finite_distance(left_distance, depth_fresh),
                "center_distance": self._finite_distance(center_distance, depth_fresh),
                "right_distance": self._finite_distance(right_distance, depth_fresh),
                "depth_fresh": bool(depth_fresh),
                "depth_age_s": depth_age_s,
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(msg)

    def _finite_distance(self, value: float, depth_fresh: bool) -> float | None:
        if not depth_fresh or not np.isfinite(value):
            return None
        return float(value)

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds / 1_000_000_000.0

    def _depth_is_fresh(self) -> bool:
        return is_depth_observation_fresh(
            self._last_depth_time_s,
            self._now_s(),
            self._depth_timeout_s,
        )

    def _decode_depth_image(self, msg: Image) -> np.ndarray | None:
        if not msg.data or msg.width <= 0 or msg.height <= 0:
            return None
        encoding = (msg.encoding or "").lower()
        try:
            if encoding in ("16uc1", "mono16"):
                frame = np.frombuffer(msg.data, dtype=np.uint16)
                return frame.reshape(msg.height, msg.width).astype(np.float32)
            if encoding == "32fc1":
                frame = np.frombuffer(msg.data, dtype=np.float32)
                return frame.reshape(msg.height, msg.width)
        except ValueError:
            return None
        return None


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = DepthNavAvoidanceNode()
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
