from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping


SENSOR_ORDER = ("front_left", "front_right", "rear_left", "rear_right")
DEFAULT_SENSOR_IDS = {
    "front_left": 1,
    "front_right": 2,
    "rear_left": 3,
    "rear_right": 4,
}


@dataclass(frozen=True)
class SensorReading:
    sensor_id: int
    distance_mm: int | None
    ok: bool


@dataclass(frozen=True)
class TofSummary:
    enabled: bool
    front_stop: bool
    rear_stop: bool
    stale: bool
    stale_mask: int
    front_min_m: float
    rear_min_m: float
    front_left_m: float
    front_right_m: float
    rear_left_m: float
    rear_right_m: float
    level: str
    blocked_direction: str


@dataclass(frozen=True)
class PairAlignment:
    center_m: float
    right_minus_left_m: float
    angle_rad: float
    angle_deg: float


def crc16_modbus(payload: bytes) -> int:
    crc = 0xFFFF
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def build_read_distance_request(sensor_id: int) -> bytes:
    if not 1 <= int(sensor_id) <= 254:
        raise ValueError(f"sensor_id must be 1..254, got {sensor_id!r}")
    payload = bytes([int(sensor_id), 0x03, 0x00, 0x00, 0x00, 0x01])
    crc = crc16_modbus(payload)
    return payload + crc.to_bytes(2, "little")


def parse_distance_response(sensor_id: int, response: bytes) -> int | None:
    if len(response) < 7:
        return None
    frame = response[:7]
    if frame[0] != int(sensor_id) or frame[1] != 0x03 or frame[2] != 0x02:
        return None
    if int.from_bytes(frame[5:7], "little") != crc16_modbus(frame[:5]):
        return None
    return (frame[3] << 8) | frame[4]


def summarize_readings(
    readings: Mapping[str, SensorReading],
    *,
    enabled: bool,
    stop_distance_m: float,
    warning_distance_m: float,
    max_distance_m: float = 4.0,
) -> TofSummary:
    distances = {
        key: _reading_to_m(readings.get(key), max_distance_m)
        for key in SENSOR_ORDER
    }
    stale_mask = 0
    for bit, key in enumerate(SENSOR_ORDER):
        if distances[key] is None:
            stale_mask |= 1 << bit

    front_values = [distances["front_left"], distances["front_right"]]
    rear_values = [distances["rear_left"], distances["rear_right"]]
    front_min = _min_present(front_values)
    rear_min = _min_present(rear_values)
    front_stop = front_min is not None and front_min <= stop_distance_m
    rear_stop = rear_min is not None and rear_min <= stop_distance_m
    level = _level(
        stale=stale_mask != 0,
        front_min=front_min,
        rear_min=rear_min,
        stop_distance_m=stop_distance_m,
        warning_distance_m=warning_distance_m,
    )

    return TofSummary(
        enabled=bool(enabled),
        front_stop=front_stop,
        rear_stop=rear_stop,
        stale=stale_mask != 0,
        stale_mask=stale_mask,
        front_min_m=_msg_distance(front_min),
        rear_min_m=_msg_distance(rear_min),
        front_left_m=_msg_distance(distances["front_left"]),
        front_right_m=_msg_distance(distances["front_right"]),
        rear_left_m=_msg_distance(distances["rear_left"]),
        rear_right_m=_msg_distance(distances["rear_right"]),
        level=level,
        blocked_direction=_blocked_direction(front_stop, rear_stop),
    )


def compute_pair_alignment(
    left_m: float | None,
    right_m: float | None,
    *,
    baseline_m: float,
) -> PairAlignment | None:
    if left_m is None or right_m is None or left_m <= 0.0 or right_m <= 0.0:
        return None
    if baseline_m <= 0.0:
        return None
    delta = right_m - left_m
    angle = math.atan(delta / baseline_m)
    return PairAlignment(
        center_m=(left_m + right_m) / 2.0,
        right_minus_left_m=delta,
        angle_rad=angle,
        angle_deg=math.degrees(angle),
    )


def _reading_to_m(reading: SensorReading | None, max_distance_m: float) -> float | None:
    if reading is None or not reading.ok or reading.distance_mm is None:
        return None
    distance_m = float(reading.distance_mm) / 1000.0
    if distance_m <= 0.0 or distance_m > max_distance_m:
        return None
    return distance_m


def _min_present(values: list[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    if not present:
        return None
    return min(present)


def _msg_distance(value: float | None) -> float:
    if value is None:
        return 0.0
    return float(value)


def _level(
    *,
    stale: bool,
    front_min: float | None,
    rear_min: float | None,
    stop_distance_m: float,
    warning_distance_m: float,
) -> str:
    if stale:
        return "stale"
    values = [value for value in (front_min, rear_min) if value is not None]
    if any(value <= stop_distance_m for value in values):
        return "stop"
    if any(value <= warning_distance_m for value in values):
        return "slow"
    return "normal"


def _blocked_direction(front_stop: bool, rear_stop: bool) -> str:
    if front_stop and rear_stop:
        return "both"
    if front_stop:
        return "front"
    if rear_stop:
        return "rear"
    return "none"
