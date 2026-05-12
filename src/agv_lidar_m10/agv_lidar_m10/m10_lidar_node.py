"""ROS 2 node wrapping the M10 serial protocol.

Publishes sensor_msgs/LaserScan on the configured topic. Auto-detects the
M10's USB-serial adapter (CH343 by VID:PID 1a86:55d4) when no port symlink
is found.

Accumulates points over a full revolution and publishes one LaserScan per
revolution (~10 Hz). Earlier per-packet publishing made the UI flicker
because each LaserScan only contained ~42 of 720 bins, with the rest inf.
"""
from __future__ import annotations

import glob
import math
import os
import threading
import time

import rclpy
from rclpy.exceptions import ParameterUninitializedException
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import LaserScan

from .m10_protocol import (
    M10_HEADER,
    M10_PAYLOAD_SIZE,
    parse_m10_payload,
    update_scan_ranges,
)


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read().strip()


def _tty_usb_vid_pid(tty_name: str) -> tuple[str | None, str | None]:
    link = f"/sys/class/tty/{tty_name}/device"
    if not os.path.exists(link):
        return None, None
    directory = os.path.realpath(link)
    for _ in range(12):
        vendor = os.path.join(directory, "idVendor")
        product = os.path.join(directory, "idProduct")
        if os.path.isfile(vendor) and os.path.isfile(product):
            try:
                return _read_text(vendor), _read_text(product)
            except OSError:
                return None, None
        parent = os.path.realpath(os.path.join(directory, ".."))
        if parent == directory:
            break
        directory = parent
    return None, None


def find_m10_port(
    configured: str,
    fallback_ports: list[str],
    *,
    auto_detect: bool = True,
) -> str | None:
    for port in [configured, *fallback_ports]:
        if port and os.path.exists(port):
            return port
    if not auto_detect:
        return None
    candidates = sorted(
        glob.glob("/dev/ttyCH343USB*")
        + glob.glob("/dev/ttyACM*")
        + glob.glob("/dev/ttyUSB*")
    )
    for candidate in candidates:
        vid, pid = _tty_usb_vid_pid(os.path.basename(candidate))
        if vid == "1a86" and pid == "55d4":
            return candidate
    return None


class M10LidarNode(Node):
    def __init__(self) -> None:
        super().__init__("m10_lidar")
        self.declare_parameter("port", "/dev/agv_lidar")
        self.declare_parameter(
            "fallback_ports",
            ["/dev/wheeltec_lidar", "/dev/ttyCH343USB1", "/dev/ttyUSB1"],
        )
        self.declare_parameter("baudrate", 460800)
        self.declare_parameter("frame_id", "laser_link")
        self.declare_parameter("scan_topic", "/scan")
        self.declare_parameter("range_min", 0.05)
        self.declare_parameter("range_max", 12.0)
        self.declare_parameter("scan_bins", 720)
        # M10 raw packet angles increase clockwise on the tested unit, while
        # ROS LaserScan uses counter-clockwise angles in the laser frame.
        self.declare_parameter("angle_mirror", True)
        self.declare_parameter("angle_offset_deg", 0.0)
        self.declare_parameter("auto_detect", True)
        # If a packet's start angle drops by at least this much (deg) below
        # the previous packet, treat it as a full-revolution wrap-around.
        self.declare_parameter("revolution_wrap_drop_deg", 90.0)

        self.port = str(self.get_parameter("port").value)
        try:
            self.fallback_ports = list(self.get_parameter("fallback_ports").value)
        except ParameterUninitializedException:
            self.fallback_ports = []
        self.baudrate = int(self.get_parameter("baudrate").value)
        self.frame_id = str(self.get_parameter("frame_id").value)
        self.range_min = float(self.get_parameter("range_min").value)
        self.range_max = float(self.get_parameter("range_max").value)
        self.scan_bins = int(self.get_parameter("scan_bins").value)
        self.angle_mirror = bool(self.get_parameter("angle_mirror").value)
        self.angle_offset_rad = math.radians(
            float(self.get_parameter("angle_offset_deg").value)
        )
        self.auto_detect = bool(self.get_parameter("auto_detect").value)
        self.wrap_drop = float(
            self.get_parameter("revolution_wrap_drop_deg").value
        )
        scan_topic = str(self.get_parameter("scan_topic").value)

        self._angle_min = -math.pi
        self._angle_max = math.pi
        self._angle_increment = (self._angle_max - self._angle_min) / float(
            self.scan_bins
        )

        self._publisher = self.create_publisher(LaserScan, scan_topic, 10)
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        self.get_logger().info(
            f"M10 lidar starting; will publish on {scan_topic} "
            f"(frame_id={self.frame_id}, bins={self.scan_bins}, "
            f"angle_mirror={self.angle_mirror}, "
            f"angle_offset_deg={math.degrees(self.angle_offset_rad):.2f}, "
            f"one full-revolution scan per publish)"
        )

    def destroy_node(self) -> bool:
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.5)
        return super().destroy_node()

    def _read_loop(self) -> None:
        previous_angle: float | None = None
        accumulated: list[float] = [math.inf] * self.scan_bins
        last_publish = time.monotonic()

        while self._running:
            port = find_m10_port(
                self.port, self.fallback_ports, auto_detect=self.auto_detect
            )
            if port is None:
                self.get_logger().warning(
                    "M10 lidar offline; waiting for serial port."
                )
                time.sleep(2.0)
                continue
            try:
                import serial

                with serial.Serial(port, self.baudrate, timeout=0.5) as serial_port:
                    self.port = port
                    self.get_logger().info(f"M10 lidar connected on {port}")
                    while self._running:
                        first = serial_port.read(1)
                        if not first or first[0] != M10_HEADER[0]:
                            continue
                        second = serial_port.read(1)
                        if not second or second[0] != M10_HEADER[1]:
                            continue
                        payload = serial_port.read(M10_PAYLOAD_SIZE)
                        if len(payload) != M10_PAYLOAD_SIZE:
                            continue
                        try:
                            packet = parse_m10_payload(
                                payload, previous_angle_deg=previous_angle
                            )
                        except ValueError:
                            continue

                        # Wrap-around (revolution boundary) -> publish + reset
                        if (
                            previous_angle is not None
                            and packet.start_angle_deg
                            < previous_angle - self.wrap_drop
                        ):
                            self._publish_ranges(accumulated)
                            accumulated = [math.inf] * self.scan_bins
                            last_publish = time.monotonic()

                        update_scan_ranges(
                            accumulated,
                            packet.points,
                            angle_min=self._angle_min,
                            angle_increment=self._angle_increment,
                            range_min=self.range_min,
                            range_max=self.range_max,
                            mirror_angles=self.angle_mirror,
                            angle_offset_rad=self.angle_offset_rad,
                        )
                        previous_angle = packet.start_angle_deg

                        # Watchdog: if we've been accumulating for >0.5s
                        # without a wrap (e.g. lidar stalled at one angle),
                        # publish what we have so the UI doesn't freeze.
                        if time.monotonic() - last_publish > 0.5:
                            self._publish_ranges(accumulated)
                            accumulated = [math.inf] * self.scan_bins
                            last_publish = time.monotonic()
            except Exception as exc:
                if self._running:
                    self.get_logger().warning(f"M10 lidar serial error: {exc}")
                    time.sleep(1.0)

    def _publish_ranges(self, ranges: list[float]) -> None:
        scan = LaserScan()
        scan.header.stamp = self.get_clock().now().to_msg()
        scan.header.frame_id = self.frame_id
        scan.angle_min = self._angle_min
        scan.angle_max = self._angle_max
        scan.angle_increment = self._angle_increment
        scan.time_increment = 0.0
        scan.scan_time = 0.1
        scan.range_min = self.range_min
        scan.range_max = self.range_max
        scan.ranges = list(ranges)
        self._publisher.publish(scan)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = M10LidarNode()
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
