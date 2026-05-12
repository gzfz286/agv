"""AMKN8638 STM32 lower-computer serial protocol.

Frame:  0xAA 0x55 | type | len | payload[len] | checksum | 0xFF
Checksum = (type + len + sum(payload)) & 0xFF.

Outbound action frame (TYPE_ACTION = 0x10):
    payload = [ActionCode]

Inbound status frame (TYPE_STATUS = 0x11):
    payload = [online (0/1), battery_percent (0..100), ...optional...]
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


FRAME_HEAD = bytes((0xAA, 0x55))
FRAME_TAIL = 0xFF
TYPE_ACTION = 0x10
TYPE_STATUS = 0x11


class ActionCode(IntEnum):
    OPEN_DOOR = 1
    CLOSE_DOOR = 2
    PUSH = 3
    RETRACT = 4
    STOP = 5


@dataclass(frozen=True)
class LowerStatus:
    online: bool
    battery_percent: int


def _checksum(frame_type: int, payload: bytes) -> int:
    return (frame_type + len(payload) + sum(payload)) & 0xFF


def build_frame(frame_type: int, payload: bytes) -> bytes:
    return (
        FRAME_HEAD
        + bytes((frame_type & 0xFF, len(payload) & 0xFF))
        + payload
        + bytes((_checksum(frame_type, payload), FRAME_TAIL))
    )


def build_action_frame(action: ActionCode) -> bytes:
    return build_frame(TYPE_ACTION, bytes((int(action),)))


def parse_status_frame(frame: bytes) -> LowerStatus:
    if len(frame) < 8:
        raise ValueError("status frame is too short")
    if frame[0:2] != FRAME_HEAD or frame[-1] != FRAME_TAIL:
        raise ValueError("invalid status frame boundary")
    frame_type = frame[2]
    payload_len = frame[3]
    payload = frame[4:4 + payload_len]
    if frame_type != TYPE_STATUS or payload_len < 2:
        raise ValueError("not a lower status frame")
    if _checksum(frame_type, payload) != frame[-2]:
        raise ValueError("status frame checksum mismatch")
    return LowerStatus(online=bool(payload[0]), battery_percent=int(payload[1]))


def try_parse_status_frames(buffer: bytearray) -> list[LowerStatus]:
    statuses: list[LowerStatus] = []
    while len(buffer) >= 6:
        if buffer[0:2] != FRAME_HEAD:
            del buffer[0]
            continue
        payload_len = buffer[3]
        total = payload_len + 6
        if len(buffer) < total:
            break
        frame = bytes(buffer[:total])
        del buffer[:total]
        try:
            statuses.append(parse_status_frame(frame))
        except ValueError:
            continue
    return statuses
