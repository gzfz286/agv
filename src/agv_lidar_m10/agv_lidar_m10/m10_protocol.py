"""LSLIDAR M10 raw serial protocol.

Frame: 0xA5 0x5A | 90-byte payload
  payload[0:2]  big-endian start angle * 100 (deg)
  payload[2:4]  big-endian motor RPM
  payload[4:88] 42 distance samples (big-endian uint16, mm)
  payload[88:90] reserved/checksum (ignored — receiver tolerates)
"""
from __future__ import annotations

from dataclasses import dataclass
import math


M10_HEADER = bytes((0xA5, 0x5A))
M10_PAYLOAD_SIZE = 90
M10_POINTS_PER_PACKET = 42


@dataclass(frozen=True)
class M10Point:
    angle_rad: float
    range_m: float


@dataclass(frozen=True)
class M10Packet:
    start_angle_deg: float
    motor_rpm: int
    points: tuple[M10Point, ...]


def parse_m10_payload(
    payload: bytes,
    *,
    previous_angle_deg: float | None = None,
) -> M10Packet:
    if len(payload) != M10_PAYLOAD_SIZE:
        raise ValueError(f"M10 payload must be {M10_PAYLOAD_SIZE} bytes")

    start_angle_deg = int.from_bytes(payload[0:2], "big") / 100.0
    motor_rpm = int.from_bytes(payload[2:4], "big")
    if previous_angle_deg is not None and start_angle_deg > previous_angle_deg:
        angle_step_deg = (start_angle_deg - previous_angle_deg) / M10_POINTS_PER_PACKET
    else:
        angle_step_deg = 360.0 / (M10_POINTS_PER_PACKET * 24.0)

    points: list[M10Point] = []
    for index in range(M10_POINTS_PER_PACKET):
        offset = 4 + index * 2
        distance_mm = int.from_bytes(payload[offset:offset + 2], "big")
        if distance_mm <= 0:
            continue
        angle_deg = (start_angle_deg + index * angle_step_deg) % 360.0
        points.append(
            M10Point(
                angle_rad=math.radians(angle_deg),
                range_m=distance_mm / 1000.0,
            )
        )
    return M10Packet(
        start_angle_deg=start_angle_deg,
        motor_rpm=motor_rpm,
        points=tuple(points),
    )


def update_scan_ranges(
    ranges: list[float],
    points: tuple[M10Point, ...],
    *,
    angle_min: float,
    angle_increment: float,
    range_min: float,
    range_max: float,
    mirror_angles: bool = False,
    angle_offset_rad: float = 0.0,
) -> None:
    """Drop the closest valid range from each point into its angle bin.

    angle_rad on M10Point is in [0, 2pi). LaserScan asks for [angle_min,
    angle_min+2pi). We map modularly so points in the [pi, 2pi) half don't
    fall outside the [-pi, pi) bin range and get silently dropped.

    Some M10/LSLIDAR firmware reports angles increasing clockwise. ROS
    LaserScan angles are counter-clockwise in frame coordinates, so
    mirror_angles converts raw M10 angles with the same convention as the
    vendor ROS driver: 360 - degree.
    """
    if angle_increment <= 0.0:
        raise ValueError("angle_increment must be positive")
    span = 2.0 * math.pi
    n = len(ranges)
    for point in points:
        if point.range_m < range_min or point.range_m > range_max:
            continue
        angle = -point.angle_rad if mirror_angles else point.angle_rad
        angle += angle_offset_rad
        delta = (angle - angle_min) % span
        index = int(round(delta / angle_increment)) % n
        previous = ranges[index]
        if math.isinf(previous) or point.range_m < previous:
            ranges[index] = point.range_m
