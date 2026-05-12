"""ROS 2 node wrapping the WIT-Motion IMU.

Supports two protocols on the same serial port (selected by the
`protocol` parameter):

  - "wit_05x"  : Streaming mode where the IMU pushes 0x55-prefixed
                 11-byte frames continuously.  Default of new WIT IMUs.
  - "modbus"   : Modbus RTU mode where this node polls slave 0x50 and
                 reads 13 holding registers starting at 0x34
                 (accel x/y/z, gyro x/y/z, mag x/y/z, roll/pitch/yaw,
                 temperature).

The robot's IMU on this rig is in Modbus mode (factory-locked at
slave 0x50, ±4g accel range, ±2000 deg/s gyro range), so that's the
default. Switch back to "wit_05x" via parameter override if you swap
in a streaming-mode IMU.
"""
from __future__ import annotations

import math
import os
import struct
import threading
import time

import rclpy
from rclpy.exceptions import ParameterUninitializedException
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu

from .wit_protocol import (
    WitImuState,
    quaternion_from_rpy,
    update_state_from_frame,
)


def _crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def _modbus_read_request(slave: int, reg: int, count: int) -> bytes:
    body = bytes([slave, 0x03, reg >> 8, reg & 0xFF, count >> 8, count & 0xFF])
    crc = _crc16_modbus(body)
    return body + bytes([crc & 0xFF, crc >> 8])


def _modbus_response_payload(resp: bytes, slave: int, count: int) -> bytes | None:
    expected_len = 5 + 2 * count  # slave + fn + bytecnt + data + crc(2)
    if len(resp) < expected_len:
        return None
    if resp[0] != slave or resp[1] != 0x03 or resp[2] != 2 * count:
        return None
    payload = resp[3:3 + 2 * count]
    crc_recv = int.from_bytes(resp[3 + 2 * count:5 + 2 * count], "little")
    if _crc16_modbus(resp[:3 + 2 * count]) != crc_recv:
        return None
    return payload


class WitImuNode(Node):
    def __init__(self) -> None:
        super().__init__("wit_imu")
        self.declare_parameter("port", "/dev/agv_imu")
        self.declare_parameter(
            "fallback_ports",
            ["/dev/ttyWIT_IMU", "/dev/wheeltec_FDI_IMU_GNSS", "/dev/ttyUSB0"],
        )
        self.declare_parameter("baudrate", 115200)
        self.declare_parameter("frame_id", "imu_link")
        self.declare_parameter("topic", "/imu/data")
        self.declare_parameter("publish_rate_hz", 50.0)

        # Protocol selection
        self.declare_parameter("protocol", "modbus")  # "modbus" | "wit_05x"

        # Modbus-mode parameters (ignored if protocol != "modbus")
        self.declare_parameter("modbus_slave_id", 0x50)
        self.declare_parameter("modbus_base_register", 0x34)
        # 13 regs = accel(3) + gyro(3) + mag(3) + euler(3) + temp(1)
        self.declare_parameter("modbus_register_count", 13)
        # Hardware scale factors (WIT-Modbus default: ±4g, ±2000 dps, ±180°)
        self.declare_parameter("accel_g_full_scale", 4.0)
        self.declare_parameter("gyro_dps_full_scale", 2000.0)
        self.declare_parameter("euler_deg_full_scale", 180.0)

        self.port = str(self.get_parameter("port").value)
        try:
            self.fallback_ports = list(self.get_parameter("fallback_ports").value)
        except ParameterUninitializedException:
            self.fallback_ports = []
        self.baudrate = int(self.get_parameter("baudrate").value)
        self.frame_id = str(self.get_parameter("frame_id").value)
        self.publish_period = 1.0 / max(
            1.0, float(self.get_parameter("publish_rate_hz").value)
        )
        self.protocol = str(self.get_parameter("protocol").value).lower()
        self.modbus_slave = int(self.get_parameter("modbus_slave_id").value)
        self.modbus_base = int(self.get_parameter("modbus_base_register").value)
        self.modbus_count = int(self.get_parameter("modbus_register_count").value)
        accel_g = float(self.get_parameter("accel_g_full_scale").value)
        gyro_dps = float(self.get_parameter("gyro_dps_full_scale").value)
        euler_deg = float(self.get_parameter("euler_deg_full_scale").value)

        # LSB → physical-unit scale factors
        self.k_accel_mps2 = (accel_g * 9.80665) / 32768.0
        self.k_gyro_rad = math.radians(gyro_dps) / 32768.0
        self.k_euler_rad = math.radians(euler_deg) / 32768.0

        topic = str(self.get_parameter("topic").value)
        self._state = WitImuState()
        self._publisher = self.create_publisher(Imu, topic, 10)
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        self.get_logger().info(
            f"WIT IMU starting; protocol={self.protocol}, will publish on "
            f"{topic} (frame_id={self.frame_id})"
        )

    def destroy_node(self) -> bool:
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.5)
        return super().destroy_node()

    def _candidate_ports(self) -> list[str]:
        return [
            port
            for port in [self.port, *self.fallback_ports]
            if port and os.path.exists(port)
        ]

    def _read_loop(self) -> None:
        while self._running:
            ports = self._candidate_ports()
            if not ports:
                self.get_logger().warning(
                    "WIT IMU offline; waiting for serial port."
                )
                time.sleep(2.0)
                continue
            try:
                import serial

                with serial.Serial(ports[0], self.baudrate, timeout=0.2) as sp:
                    self.port = ports[0]
                    self.get_logger().info(
                        f"WIT IMU connected on {self.port} "
                        f"(protocol={self.protocol})"
                    )
                    if self.protocol == "modbus":
                        self._modbus_poll_loop(sp)
                    else:
                        self._streaming_loop(sp)
            except Exception as exc:
                if self._running:
                    self.get_logger().warning(f"WIT IMU serial error: {exc}")
                    time.sleep(1.0)

    # ---- Modbus polling mode ----------------------------------------------

    def _modbus_poll_loop(self, sp) -> None:
        # The IMU on this rig auto-emits a 5-byte heartbeat (slave 0x03 0x00
        # + CRC, count=0) every 100 ms regardless of polling. So we cannot
        # just reset_input_buffer + read frame_len bytes — we have to grab a
        # window large enough to contain at least one real response amid the
        # heartbeat noise, then scan it for our frame.
        request = _modbus_read_request(
            self.modbus_slave, self.modbus_base, self.modbus_count
        )
        frame_len = 5 + 2 * self.modbus_count
        # Tight per-read timeout so we don't sit on the bus longer than a
        # single heartbeat cycle (~100 ms).
        sp.timeout = 0.060
        # Frame-start marker for the real reply: slave, fn=03, byte_count.
        frame_marker = bytes([self.modbus_slave, 0x03, 2 * self.modbus_count])
        last_log = 0.0
        while self._running:
            t0 = time.monotonic()
            sp.reset_input_buffer()
            sp.write(request)
            sp.flush()
            # Read in chunks until we have either a valid full frame or the
            # timeout elapses. Don't preallocate a fixed window — that
            # blocks read() until that many bytes arrive even though the
            # frame may already be present after a few ms.
            buffer = bytearray()
            deadline = time.monotonic() + 0.060
            payload = None
            while time.monotonic() < deadline:
                chunk = sp.read(frame_len)  # short blocking up to timeout
                if chunk:
                    buffer.extend(chunk)
                # Search what we have for a valid frame
                search_from = 0
                while True:
                    idx = buffer.find(frame_marker, search_from)
                    if idx < 0 or len(buffer) - idx < frame_len:
                        break
                    candidate = _modbus_response_payload(
                        bytes(buffer[idx:idx + frame_len]),
                        self.modbus_slave,
                        self.modbus_count,
                    )
                    if candidate is not None:
                        payload = candidate
                        break
                    search_from = idx + 1
                if payload is not None:
                    break
            if payload is not None:
                self._update_state_from_modbus(payload)
                self._publish_state()
            else:
                now = time.monotonic()
                if now - last_log > 5.0:
                    last_log = now
                    self.get_logger().warning(
                        f"WIT IMU Modbus response invalid "
                        f"(slave 0x{self.modbus_slave:02x} "
                        f"reg 0x{self.modbus_base:04x}): "
                        f"got {buffer.hex() if buffer else '(silent)'}"
                    )
            elapsed = time.monotonic() - t0
            if elapsed < self.publish_period:
                time.sleep(self.publish_period - elapsed)

    def _update_state_from_modbus(self, payload: bytes) -> None:
        # 13 regs: accel(3) gyro(3) mag(3) euler(3) temp(1)
        # All 16-bit signed big-endian per Modbus convention.
        words = struct.unpack(">" + "h" * self.modbus_count, payload)
        if len(words) >= 3:
            self._state.linear_acceleration = (
                words[0] * self.k_accel_mps2,
                words[1] * self.k_accel_mps2,
                words[2] * self.k_accel_mps2,
            )
        if len(words) >= 6:
            self._state.angular_velocity = (
                words[3] * self.k_gyro_rad,
                words[4] * self.k_gyro_rad,
                words[5] * self.k_gyro_rad,
            )
        # Skip mag (words 6-8) — sensor_msgs/Imu has no magnetic field field
        if len(words) >= 12:
            self._state.euler_rpy = (
                words[9] * self.k_euler_rad,
                words[10] * self.k_euler_rad,
                words[11] * self.k_euler_rad,
            )

    # ---- Legacy 0x55 streaming mode ---------------------------------------

    def _streaming_loop(self, sp) -> None:
        buffer = bytearray()
        last_publish = 0.0
        while self._running:
            data = sp.read(64)
            if data:
                buffer.extend(data)
                self._parse_streaming_buffer(buffer)
            now = time.monotonic()
            if now - last_publish >= self.publish_period:
                last_publish = now
                self._publish_state()

    def _parse_streaming_buffer(self, buffer: bytearray) -> None:
        while len(buffer) >= 11:
            if buffer[0] != 0x55:
                del buffer[0]
                continue
            frame = bytes(buffer[:11])
            del buffer[:11]
            update_state_from_frame(self._state, frame)

    # ---- Common publish ---------------------------------------------------

    def _publish_state(self) -> None:
        message = Imu()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = self.frame_id
        qx, qy, qz, qw = quaternion_from_rpy(*self._state.euler_rpy)
        message.orientation.x = qx
        message.orientation.y = qy
        message.orientation.z = qz
        message.orientation.w = qw
        message.angular_velocity.x = self._state.angular_velocity[0]
        message.angular_velocity.y = self._state.angular_velocity[1]
        message.angular_velocity.z = self._state.angular_velocity[2]
        message.linear_acceleration.x = self._state.linear_acceleration[0]
        message.linear_acceleration.y = self._state.linear_acceleration[1]
        message.linear_acceleration.z = self._state.linear_acceleration[2]
        # Without these, robot_localization sees zero-covariance and the
        # filter goes numerically singular (pose drifts/flickers). 0.25
        # rad^2 (~30° sigma) is loose enough that EKF smooths over the
        # occasional Modbus mis-read or push-induced gyro spike instead
        # of accepting it as truth and snapping yaw by 20°+.
        message.orientation_covariance = [
            0.25, 0.0,  0.0,
            0.0,  0.25, 0.0,
            0.0,  0.0,  0.25,
        ]
        message.angular_velocity_covariance = [
            0.005, 0.0,   0.0,
            0.0,   0.005, 0.0,
            0.0,   0.0,   0.005,
        ]
        message.linear_acceleration_covariance = [
            0.05, 0.0,  0.0,
            0.0,  0.05, 0.0,
            0.0,  0.0,  0.05,
        ]
        self._publisher.publish(message)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = WitImuNode()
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
