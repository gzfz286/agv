import json

from agv_mcu_bridge.denso_cabin_protocol import (
    build_config_rpc,
    build_sequence_rpc,
    build_slot_rpc,
    build_tof_rpc,
    build_xyz_rpc,
    try_parse_denso_status_event,
)


def line_dict(line: bytes) -> dict:
    return json.loads(line.decode("ascii"))


def test_builds_slot_roller_blue_gate_and_direction_rpc():
    assert line_dict(build_slot_rpc("roll", slot=3, direction="in", speed_mv=2500)) == {
        "cmd": "rpc",
        "device": "slot",
        "op": "roll",
        "id": 3,
        "direction": "in",
        "speed_mv": 2500,
    }
    assert line_dict(build_slot_rpc("stop", slot=3)) == {
        "cmd": "rpc",
        "device": "slot",
        "op": "stop",
        "id": 3,
    }


def test_builds_xyz_home_and_move_slot_rpc():
    assert line_dict(build_xyz_rpc("home")) == {"cmd": "rpc", "device": "xyz", "op": "home"}
    assert line_dict(build_xyz_rpc("move_slot", slot=6)) == {
        "cmd": "rpc",
        "device": "xyz",
        "op": "move_slot",
        "slot": 6,
    }


def test_builds_tof_and_sequence_rpc():
    assert line_dict(build_tof_rpc("read", sensor=21)) == {
        "cmd": "rpc",
        "device": "sensor",
        "op": "tof_read",
        "id": 21,
    }
    assert line_dict(build_sequence_rpc("pickup", slot=2)) == {
        "cmd": "rpc",
        "device": "sequence",
        "op": "pickup",
        "slot": 2,
    }


def test_builds_debug_sequence_rpc_with_door_and_delay():
    assert line_dict(build_sequence_rpc(
        "debug_pickup",
        slot=3,
        door="upper",
        delay_ms=10000,
    )) == {
        "cmd": "rpc",
        "device": "sequence",
        "op": "debug_pickup",
        "slot": 3,
        "door": "upper",
        "delay_ms": 10000,
    }


def test_builds_config_set_rpc_for_common_speed_and_thresholds():
    payload = line_dict(build_config_rpc(
        "set",
        bldc_speed_mv=2500,
        tof_full_mm=120,
        tof_present_mm=350,
        stable_samples=3,
    ))
    assert payload == {
        "cmd": "rpc",
        "device": "config",
        "op": "set",
        "bldc_speed_mv": 2500,
        "tof_full_mm": 120,
        "tof_present_mm": 350,
        "stable_samples": 3,
    }


def test_parses_denso_status_event():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "x_home": 1,
        "y_home": 1,
        "z1_home": 0,
        "z2_home": 1,
        "tof_mm": 123,
        "slot": 4,
        "roller_running": 1,
    })
    assert event is not None
    assert event.x_home is True
    assert event.y_home is True
    assert event.z1_home is False
    assert event.z2_home is True
    assert event.origin_switch_ok is False
    assert event.tof_mm == 123
    assert event.slot == 4
    assert event.roller_running is True
    assert event.fault is False


def test_parses_denso_status_event_progress_and_axis_arrays():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "mode": 4,
        "step": 104,
        "fault": 0,
        "homed": 1,
        "slot": 3,
        "door": 1,
        "position": 4,
        "door_open": 0,
        "roller_mask": 65,
        "queue_depth": 2,
        "active_task_id": 42,
        "xyz_target": [10, 20, 30, 40],
        "xyz_actual": [11, 21, 31, 41],
        "xyz_speed": [0, 1, 0, 1],
        "laser_mm": [100, 101, 102, 103, 104, 105, 106],
        "laser_present": [1, 0, 1, 0, 1, 0, 1],
    })
    assert event is not None
    assert event.mode == 4
    assert event.step == 104
    assert event.fault_code == 0
    assert event.homed is True
    assert event.active_slot == 3
    assert event.active_door == 1
    assert event.position == 4
    assert event.door_open is False
    assert event.roller_mask == 65
    assert event.queue_depth == 2
    assert event.active_task_id == 42
    assert event.xyz_target == (10, 20, 30, 40)
    assert event.xyz_actual == (11, 21, 31, 41)
    assert event.xyz_speed == (0, 1, 0, 1)
    assert event.laser_mm == (100, 101, 102, 103, 104, 105, 106)
    assert event.laser_present == (True, False, True, False, True, False, True)


def test_parses_denso_status_event_fault_flag():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "fault": True,
    })
    assert event is not None
    assert event.fault is True

    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
    })
    assert event is not None
    assert event.fault is False


def test_parses_denso_status_event_with_all_origin_switches_ready():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "x_home": True,
        "y_home": 1,
        "z1_home": True,
        "z2_home": 1,
    })
    assert event is not None
    assert event.x_home is True
    assert event.y_home is True
    assert event.z1_home is True
    assert event.z2_home is True
    assert event.origin_switch_ok is True


def test_ignores_non_denso_status_event_payloads():
    assert try_parse_denso_status_event("not a dict") is None
    assert try_parse_denso_status_event({
        "type": "event",
        "device": "xyz",
        "event": "home",
    }) is None
    assert try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "heartbeat",
    }) is None


def test_parses_denso_status_event_with_invalid_int_fields_as_zero():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "tof_mm": "bad",
        "slot": {},
    })
    assert event is not None
    assert event.tof_mm == 0
    assert event.slot == 0


def test_parses_denso_status_event_with_infinite_int_fields_as_zero():
    event = try_parse_denso_status_event({
        "type": "event",
        "device": "denso",
        "event": "status",
        "tof_mm": float("inf"),
        "slot": float("inf"),
    })
    assert event is not None
    assert event.tof_mm == 0
    assert event.slot == 0
