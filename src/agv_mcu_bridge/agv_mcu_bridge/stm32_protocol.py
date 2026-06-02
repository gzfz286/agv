"""AMKN8638 STM32 lower-computer serial protocol.

The current AMKN8638 firmware receives newline-terminated JSON commands on
UART1. It then fans out internally to:

* UART2 RS485 / IRS42 for pusher motors
* UART4 TTL servo bus for bay doors

Inbound status frame parsing is kept for compatibility with older stubs:
0xAA 0x55 | type | len | payload[len] | checksum | 0xFF.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import json


FRAME_HEAD = bytes((0xAA, 0x55))
FRAME_TAIL = 0xFF
TYPE_ACTION = 0x10
TYPE_STATUS = 0x11
CMD_OPEN_DOOR = 1
CMD_CLOSE_DOOR = 2
CMD_PUSH = 3
CMD_RETRACT = 4
CMD_QUERY_BAT = 5
CMD_AUX_IN = 6
CMD_AUX_PUSH = 7
CMD_RESET = 9
CMD_RAW = 99
DOOR_SEQUENCE_DELAY_MS = 300
DEFAULT_PULSES = 10000
DEFAULT_MOTOR_SPEED = 1200
DEFAULT_SERVO_TRAVEL = 300
DEFAULT_SERVO_SPEED = 800


class ActionCode(IntEnum):
    OPEN_DOOR = CMD_OPEN_DOOR
    CLOSE_DOOR = CMD_CLOSE_DOOR
    PUSH = CMD_PUSH
    RETRACT = CMD_RETRACT
    AUX_IN = CMD_AUX_IN
    AUX_PUSH = CMD_AUX_PUSH
    STOP = CMD_RESET


@dataclass(frozen=True)
class LowerStatus:
    online: bool
    battery_percent: int


@dataclass(frozen=True)
class TofEventState:
    front_stop: bool
    rear_stop: bool
    stale: bool
    stale_mask: int
    front_min_m: float | None
    rear_min_m: float | None
    front_left_m: float | None
    front_right_m: float | None
    rear_left_m: float | None
    rear_right_m: float | None
    level: str
    blocked_direction: str


@dataclass(frozen=True)
class EStopEventState:
    active: bool
    latched: bool
    source: str
    input_id: int


@dataclass(frozen=True)
class PushMotorConfig:
    id: int
    address: int
    push_direction: str
    pulses: int
    speed: int


@dataclass(frozen=True)
class DoorServoConfig:
    id: int
    bay_id: int
    side: str
    open_direction: str
    travel: int
    speed: int


@dataclass(frozen=True)
class BayConfig:
    id: int
    motor_id: int
    left_servo_id: int
    right_servo_id: int


@dataclass(frozen=True)
class HardwareConfig:
    motors: tuple[PushMotorConfig, ...]
    servos: tuple[DoorServoConfig, ...]
    bays: tuple[BayConfig, ...]
    door_sequence_delay_ms: int = DOOR_SEQUENCE_DELAY_MS


@dataclass(frozen=True)
class CommandStep:
    command: bytes
    delay_after_ms: int = 0


def build_rpc_line(device: str, op: str, target_id: int = 0, **params) -> bytes:
    payload: dict[str, int | str] = {
        "cmd": "rpc",
        "device": str(device),
        "op": str(op),
    }
    if int(target_id) > 0:
        payload["id"] = int(target_id)
    for key, value in params.items():
        if value is not None:
            payload[key] = value
    return _json_line(payload)


def try_parse_tof_event(payload: dict) -> TofEventState | None:
    payload_type = str(payload.get("type", ""))
    if payload_type == "event":
        if payload.get("device") != "tof" or payload.get("event") != "safety":
            return None
    elif payload_type != "tof":
        return None

    level = str(payload.get("level", "normal"))
    blocked = str(payload.get("blocked", payload.get("blocked_direction", "none")))
    stale_mask = _int_value(payload.get("stale_mask", 0), 0)
    stale = level == "stale" or bool(payload.get("stale", False)) or stale_mask != 0

    front_min_m = _mm_to_m(payload.get("front_min_mm"))
    rear_min_m = _mm_to_m(payload.get("rear_min_mm"))
    stop_levels = ("stop", "emergency", "stale")
    return TofEventState(
        front_stop=bool(payload.get("front_stop", False))
        or (blocked in ("front", "both", "all") and level in stop_levels),
        rear_stop=bool(payload.get("rear_stop", False))
        or (blocked in ("rear", "both", "all") and level in stop_levels),
        stale=stale,
        stale_mask=stale_mask,
        front_min_m=front_min_m,
        rear_min_m=rear_min_m,
        front_left_m=_mm_to_m(payload.get("fl", payload.get("front_left_mm"))),
        front_right_m=_mm_to_m(payload.get("fr", payload.get("front_right_mm"))),
        rear_left_m=_mm_to_m(payload.get("rl", payload.get("rear_left_mm"))),
        rear_right_m=_mm_to_m(payload.get("rr", payload.get("rear_right_mm"))),
        level=level,
        blocked_direction=blocked,
    )


def try_parse_estop_event(payload: dict) -> EStopEventState | None:
    payload_type = str(payload.get("type", ""))
    if payload_type == "event":
        if payload.get("device") != "estop" or payload.get("event") != "hardware":
            return None
    elif payload_type != "estop":
        return None

    return EStopEventState(
        active=bool(payload.get("active", False)),
        latched=bool(payload.get("latched", payload.get("active", False))),
        source=str(payload.get("source", "di")),
        input_id=_int_value(payload.get("di", payload.get("input_id", 0)), 0),
    )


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


def default_hardware_config() -> HardwareConfig:
    motors = tuple(
        PushMotorConfig(
            id=index + 1,
            address=index + 1,
            push_direction="forward",
            pulses=DEFAULT_PULSES,
            speed=DEFAULT_MOTOR_SPEED,
        )
        for index in range(4)
    )
    servos = tuple(
        DoorServoConfig(
            id=index + 1,
            bay_id=index // 2 + 1,
            side="left" if index % 2 == 0 else "right",
            open_direction="forward",
            travel=DEFAULT_SERVO_TRAVEL,
            speed=DEFAULT_SERVO_SPEED,
        )
        for index in range(8)
    )
    bays = tuple(
        BayConfig(
            id=index + 1,
            motor_id=index + 1,
            left_servo_id=index * 2 + 1,
            right_servo_id=index * 2 + 2,
        )
        for index in range(4)
    )
    return HardwareConfig(motors=motors, servos=servos, bays=bays)


def hardware_config_from_parameter_values(
    *,
    door_sequence_delay_ms: int = DOOR_SEQUENCE_DELAY_MS,
    motor_ids: list[int] | tuple[int, ...] | None = None,
    motor_addresses: list[int] | tuple[int, ...] | None = None,
    motor_push_directions: list[str] | tuple[str, ...] | None = None,
    motor_pulses: list[int] | tuple[int, ...] | None = None,
    motor_speeds: list[int] | tuple[int, ...] | None = None,
    servo_ids: list[int] | tuple[int, ...] | None = None,
    servo_bay_ids: list[int] | tuple[int, ...] | None = None,
    servo_sides: list[str] | tuple[str, ...] | None = None,
    servo_open_directions: list[str] | tuple[str, ...] | None = None,
    servo_travels: list[int] | tuple[int, ...] | None = None,
    servo_speeds: list[int] | tuple[int, ...] | None = None,
    bay_ids: list[int] | tuple[int, ...] | None = None,
    bay_motor_ids: list[int] | tuple[int, ...] | None = None,
    bay_left_servo_ids: list[int] | tuple[int, ...] | None = None,
    bay_right_servo_ids: list[int] | tuple[int, ...] | None = None,
) -> HardwareConfig:
    defaults = default_hardware_config()

    def item(values, index, fallback):
        if values is None or index >= len(values):
            return fallback
        return values[index]

    motors = tuple(
        PushMotorConfig(
            id=int(item(motor_ids, index, fallback.id)),
            address=int(item(motor_addresses, index, fallback.address)),
            push_direction=_direction(item(
                motor_push_directions, index, fallback.push_direction
            )),
            pulses=max(1, int(item(motor_pulses, index, fallback.pulses))),
            speed=max(1, int(item(motor_speeds, index, fallback.speed))),
        )
        for index, fallback in enumerate(defaults.motors)
    )
    servos = tuple(
        DoorServoConfig(
            id=int(item(servo_ids, index, fallback.id)),
            bay_id=int(item(servo_bay_ids, index, fallback.bay_id)),
            side="right" if item(servo_sides, index, fallback.side) == "right" else "left",
            open_direction=_direction(item(
                servo_open_directions, index, fallback.open_direction
            )),
            travel=max(1, min(4095, int(item(servo_travels, index, fallback.travel)))),
            speed=max(1, min(32767, int(item(servo_speeds, index, fallback.speed)))),
        )
        for index, fallback in enumerate(defaults.servos)
    )
    bays = tuple(
        BayConfig(
            id=int(item(bay_ids, index, fallback.id)),
            motor_id=int(item(bay_motor_ids, index, fallback.motor_id)),
            left_servo_id=int(item(
                bay_left_servo_ids, index, fallback.left_servo_id
            )),
            right_servo_id=int(item(
                bay_right_servo_ids, index, fallback.right_servo_id
            )),
        )
        for index, fallback in enumerate(defaults.bays)
    )
    return HardwareConfig(
        motors=motors,
        servos=servos,
        bays=bays,
        door_sequence_delay_ms=max(0, int(door_sequence_delay_ms)),
    )


def build_command_steps(
    command: int,
    target_id: int,
    config: HardwareConfig,
) -> list[CommandStep]:
    if command == CMD_OPEN_DOOR:
        return [CommandStep(build_rpc_line("bay", "open", _target_id(target_id)))]
    if command == CMD_CLOSE_DOOR:
        return [CommandStep(build_rpc_line("bay", "close", _target_id(target_id)))]
    if command == CMD_PUSH:
        return [CommandStep(build_rpc_line("bay", "push", _target_id(target_id)))]
    if command == CMD_RETRACT:
        return [CommandStep(build_rpc_line("bay", "retract", _target_id(target_id)))]
    if command == CMD_AUX_IN:
        return [CommandStep(build_rpc_line("bay", "aux_in", _target_id(target_id)))]
    if command == CMD_AUX_PUSH:
        return [CommandStep(build_rpc_line("bay", "aux_push", _target_id(target_id)))]
    if command == CMD_RESET:
        if target_id > 0:
            return [CommandStep(build_rpc_line("bay", "stop", _target_id(target_id)))]
        return [CommandStep(build_rpc_line("bay", "stop"))]
    raise ValueError(f"unsupported MCU command 0x{command:02X}")


def _json_line(payload: dict[str, int | str]) -> bytes:
    return (
        json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("ascii")
        + b"\n"
    )


def _int_value(value, fallback: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _mm_to_m(value) -> float | None:
    mm = _int_value(value, 0)
    if mm <= 0:
        return None
    return mm / 1000.0


def _direction(value: str) -> str:
    return "reverse" if value == "reverse" else "forward"


def _opposite_direction(value: str) -> str:
    return "reverse" if _direction(value) == "forward" else "forward"


def _target_id(target_id: int) -> int:
    return int(target_id) if int(target_id) > 0 else 1


def _get_bay(config: HardwareConfig, target_id: int) -> BayConfig:
    wanted = _target_id(target_id)
    for bay in config.bays:
        if bay.id == wanted:
            return bay
    raise ValueError(f"unknown bay id {wanted}")


def _get_motor(config: HardwareConfig, motor_id: int) -> PushMotorConfig:
    for motor in config.motors:
        if motor.id == motor_id:
            return motor
    raise ValueError(f"unknown motor id {motor_id}")


def _get_servo(config: HardwareConfig, servo_id: int) -> DoorServoConfig:
    for servo in config.servos:
        if servo.id == servo_id:
            return servo
    raise ValueError(f"unknown servo id {servo_id}")


def _servo_step(
    servo: DoorServoConfig,
    *,
    open_: bool,
    delay_after_ms: int = 0,
) -> CommandStep:
    action = servo.open_direction if open_ else _opposite_direction(servo.open_direction)
    return CommandStep(
        _json_line({
            "cmd": "servo",
            "id": servo.id,
            "action": action,
            "value1": servo.travel,
            "value2": servo.speed,
        }),
        delay_after_ms=delay_after_ms,
    )


def _motor_move_step(motor: PushMotorConfig, direction: str) -> CommandStep:
    return CommandStep(
        _json_line({
            "cmd": "motor",
            "id": motor.address,
            "action": _direction(direction),
            "value1": motor.pulses,
            "value2": motor.speed,
        })
    )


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
