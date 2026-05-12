"""Merge two LaserScans (front + rear) into a single base_link LaserScan.

Subscribes to N input topics, looks up each scan frame's static TF to a
common target frame (base_link by default), projects every valid point
into the target frame, then bins them into one output LaserScan covering
the full [-pi, pi] range. Per-bin we keep the minimum range so closer
obstacles always win.

Output LaserScan's header.frame_id is the target frame, so slam_toolbox /
Nav2 treat the merged scan as originating at base_link. The static TF
base_link -> laser_link in slam.launch.py becomes vestigial when this
merger is in use; harmless to leave in place.
"""
from __future__ import annotations

import math
import threading

import rclpy
from rclpy.exceptions import ParameterUninitializedException
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener


def _yaw_from_quaternion(qx: float, qy: float, qz: float, qw: float) -> float:
    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    return math.atan2(siny_cosp, cosy_cosp)


class ScanMergerNode(Node):
    def __init__(self) -> None:
        super().__init__("scan_merger")

        self.declare_parameter("input_topics", ["/scan_front", "/scan_rear"])
        self.declare_parameter("target_frame", "base_link")
        self.declare_parameter("output_topic", "/scan")
        self.declare_parameter("output_bins", 720)
        self.declare_parameter("output_range_min", 0.10)
        self.declare_parameter("output_range_max", 30.0)
        self.declare_parameter("output_rate_hz", 10.0)
        self.declare_parameter("scan_stale_sec", 0.5)
        # Self-occlusion rectangle in base_link frame (axis-aligned).
        # Returns whose projected (x, y) fall inside [min_x, max_x] x [min_y, max_y]
        # are dropped before binning. Used to filter the AGV's own chassis
        # silhouette that the two lidars stare at across the body.
        # Setting any min >= max disables the filter.
        self.declare_parameter("self_filter_min_x", 0.0)
        self.declare_parameter("self_filter_max_x", 0.0)
        self.declare_parameter("self_filter_min_y", 0.0)
        self.declare_parameter("self_filter_max_y", 0.0)

        try:
            self.input_topics = list(self.get_parameter("input_topics").value)
        except ParameterUninitializedException:
            self.input_topics = ["/scan_front", "/scan_rear"]
        self.target_frame = str(self.get_parameter("target_frame").value)
        self.output_topic = str(self.get_parameter("output_topic").value)
        self.output_bins = int(self.get_parameter("output_bins").value)
        self.range_min = float(self.get_parameter("output_range_min").value)
        self.range_max = float(self.get_parameter("output_range_max").value)
        self.rate_hz = max(float(self.get_parameter("output_rate_hz").value), 0.1)
        self.stale_sec = float(self.get_parameter("scan_stale_sec").value)
        self.sf_min_x = float(self.get_parameter("self_filter_min_x").value)
        self.sf_max_x = float(self.get_parameter("self_filter_max_x").value)
        self.sf_min_y = float(self.get_parameter("self_filter_min_y").value)
        self.sf_max_y = float(self.get_parameter("self_filter_max_y").value)
        self._self_filter_active = (
            self.sf_max_x > self.sf_min_x and self.sf_max_y > self.sf_min_y
        )

        self._tf_buffer = Buffer()
        self._tf_listener = TransformListener(self._tf_buffer, self)
        self._tf_cache: dict[str, tuple[float, float, float, float]] = {}

        self._lock = threading.Lock()
        self._latest: dict[str, LaserScan] = {}

        for topic in self.input_topics:
            self.create_subscription(
                LaserScan,
                topic,
                lambda msg, t=topic: self._on_scan(t, msg),
                10,
            )

        self._pub = self.create_publisher(LaserScan, self.output_topic, 10)

        self._angle_min = -math.pi
        self._angle_max = math.pi
        self._angle_increment = (self._angle_max - self._angle_min) / float(
            self.output_bins
        )
        self._scan_time = 1.0 / self.rate_hz

        self._timer = self.create_timer(self._scan_time, self._tick)

        self.get_logger().info(
            f"scan_merger: inputs={self.input_topics} -> {self.output_topic} "
            f"(frame={self.target_frame}, bins={self.output_bins}, "
            f"rate={self.rate_hz:.1f} Hz, range=[{self.range_min:.2f}, "
            f"{self.range_max:.2f}] m, "
            f"self_filter={'on' if self._self_filter_active else 'off'}"
            + (
                f" x=[{self.sf_min_x:.2f},{self.sf_max_x:.2f}] "
                f"y=[{self.sf_min_y:.2f},{self.sf_max_y:.2f}]"
                if self._self_filter_active
                else ""
            )
            + ")"
        )

    def _on_scan(self, topic: str, msg: LaserScan) -> None:
        with self._lock:
            self._latest[topic] = msg

    def _lookup_transform(
        self, source_frame: str
    ) -> tuple[float, float, float, float] | None:
        cached = self._tf_cache.get(source_frame)
        if cached is not None:
            return cached
        try:
            tf = self._tf_buffer.lookup_transform(
                self.target_frame, source_frame, Time()
            )
        except TransformException:
            return None
        rot = tf.transform.rotation
        yaw = _yaw_from_quaternion(rot.x, rot.y, rot.z, rot.w)
        tx = tf.transform.translation.x
        ty = tf.transform.translation.y
        result = (math.cos(yaw), math.sin(yaw), tx, ty)
        self._tf_cache[source_frame] = result
        return result

    def _tick(self) -> None:
        now = self.get_clock().now()

        with self._lock:
            snapshot = list(self._latest.items())
        if not snapshot:
            return

        ranges = [math.inf] * self.output_bins
        any_fresh = False

        for _topic, scan in snapshot:
            scan_time = Time.from_msg(scan.header.stamp)
            age = (now - scan_time).nanoseconds * 1e-9
            if age > self.stale_sec:
                continue

            tf = self._lookup_transform(scan.header.frame_id)
            if tf is None:
                continue
            cos_yaw, sin_yaw, tx, ty = tf

            any_fresh = True
            in_range_min = max(scan.range_min, self.range_min)
            in_range_max = min(scan.range_max, self.range_max) if scan.range_max > 0 else self.range_max
            angle = scan.angle_min
            inc = scan.angle_increment
            for r in scan.ranges:
                if math.isfinite(r) and in_range_min <= r <= in_range_max:
                    x_l = r * math.cos(angle)
                    y_l = r * math.sin(angle)
                    x_b = cos_yaw * x_l - sin_yaw * y_l + tx
                    y_b = sin_yaw * x_l + cos_yaw * y_l + ty
                    if (
                        self._self_filter_active
                        and self.sf_min_x <= x_b <= self.sf_max_x
                        and self.sf_min_y <= y_b <= self.sf_max_y
                    ):
                        angle += inc
                        continue
                    rho = math.hypot(x_b, y_b)
                    if self.range_min <= rho <= self.range_max:
                        phi = math.atan2(y_b, x_b)
                        bin_idx = int((phi - self._angle_min) / self._angle_increment)
                        if 0 <= bin_idx < self.output_bins and rho < ranges[bin_idx]:
                            ranges[bin_idx] = rho
                angle += inc

        if not any_fresh:
            return

        out = LaserScan()
        out.header.stamp = now.to_msg()
        out.header.frame_id = self.target_frame
        out.angle_min = self._angle_min
        out.angle_max = self._angle_max
        out.angle_increment = self._angle_increment
        out.time_increment = 0.0
        out.scan_time = self._scan_time
        out.range_min = self.range_min
        out.range_max = self.range_max
        out.ranges = ranges
        self._pub.publish(out)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = ScanMergerNode()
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
