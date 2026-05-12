"""WIT-Motion IMU 11-byte serial frame parser.

Frame layout: 0x55 | type | 8 bytes payload | checksum (low 8 bits of sum
of bytes [0:10]).

Type codes:
  0x51 -> accelerometer  (3 x int16 LE, scale 16g/32768)
  0x52 -> gyroscope      (3 x int16 LE, scale 2000 deg/s/32768, then -> rad/s)
  0x53 -> euler angles   (3 x int16 LE, scale 180 deg/32768, then -> rad)
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct


G = 9.80665


@dataclass
class WitImuState:
    linear_acceleration: tuple[float, float, float] = (0.0, 0.0, 0.0)
    angular_velocity: tuple[float, float, float] = (0.0, 0.0, 0.0)
    euler_rpy: tuple[float, float, float] = (0.0, 0.0, 0.0)


def checksum(frame: bytes) -> int:
    if len(frame) < 10:
        raise ValueError("WIT frame must contain at least 10 bytes")
    return sum(frame[:10]) & 0xFF


def build_frame(frame_type: int, payload: bytes) -> bytes:
    payload = payload[:8].ljust(8, b"\x00")
    frame = bytes((0x55, frame_type & 0xFF)) + payload
    return frame + bytes((checksum(frame),))


def frame_is_valid(frame: bytes) -> bool:
    return len(frame) == 11 and frame[0] == 0x55 and checksum(frame) == frame[10]


def update_state_from_frame(state: WitImuState, frame: bytes) -> bool:
    if not frame_is_valid(frame):
        return False
    values = struct.unpack_from("<hhh", frame, 2)
    frame_type = frame[1]
    if frame_type == 0x51:
        state.linear_acceleration = tuple(value / 32768.0 * 16.0 * G for value in values)
        return True
    if frame_type == 0x52:
        state.angular_velocity = tuple(
            math.radians(value / 32768.0 * 2000.0) for value in values
        )
        return True
    if frame_type == 0x53:
        state.euler_rpy = tuple(
            math.radians(value / 32768.0 * 180.0) for value in values
        )
        return True
    return False


def quaternion_from_rpy(
    roll: float, pitch: float, yaw: float
) -> tuple[float, float, float, float]:
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)
    return (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )
