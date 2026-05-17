import json

from agv_mcu_bridge.denso_cabin_protocol import (
    build_door_rpc,
    build_sensor_rpc,
    build_slot_rpc,
    build_xyz_rpc,
    try_parse_xyz_home_event,
)


def _line_dict(line: bytes) -> dict:
    return json.loads(line.decode("ascii"))


def test_builds_door_slot_xyz_and_sensor_rpc_lines():
    door_line = build_door_rpc("open", door_id=1)
    slot_line = build_slot_rpc("roll_in", slot=3, speed=1200)
    xyz_line = build_xyz_rpc("move_slot", slot=5)
    sensor_line = build_sensor_rpc("laser_status")
    for line in [door_line, slot_line, xyz_line, sensor_line]:
        assert isinstance(line, bytes)
        assert line.endswith(b"\n")
        assert not line.endswith(b"\n\n")
        line.decode("ascii")
    assert _line_dict(door_line) == {
        "cmd": "rpc", "device": "door", "op": "open", "id": 1
    }
    assert _line_dict(slot_line) == {
        "cmd": "rpc", "device": "slot", "op": "roll_in", "id": 3, "speed": 1200
    }
    assert _line_dict(xyz_line) == {
        "cmd": "rpc", "device": "xyz", "op": "move_slot", "slot": 5
    }
    assert _line_dict(sensor_line) == {
        "cmd": "rpc", "device": "sensor", "op": "laser_status"
    }


def test_parses_xyz_home_origin_switch_event():
    event = try_parse_xyz_home_event({
        "type": "event",
        "device": "xyz",
        "event": "home",
        "ok": 1,
        "x": True,
        "y": True,
        "z1": True,
        "z2": False,
    })
    assert event is not None
    assert event.ok is True
    assert event.z2_home is False
    assert event.origin_switch_ok is False


def test_xyz_home_event_parses_false_like_strings_as_false():
    event = try_parse_xyz_home_event({
        "type": "event",
        "device": "xyz",
        "event": "home",
        "ok": "0",
        "x": "false",
        "y": "False",
        "z1": "no",
        "z2": "off",
    })
    assert event is not None
    assert event.ok is False
    assert event.x_home is False
    assert event.y_home is False
    assert event.z1_home is False
    assert event.z2_home is False
    assert event.origin_switch_ok is False


def test_xyz_home_event_accepts_true_like_numbers_and_strings():
    event = try_parse_xyz_home_event({
        "type": "event",
        "device": "xyz",
        "event": "home",
        "ok": 1,
        "x": "1",
        "y": "true",
        "z1": "yes",
        "z2": "on",
    })
    assert event is not None
    assert event.ok is True
    assert event.x_home is True
    assert event.y_home is True
    assert event.z1_home is True
    assert event.z2_home is True
    assert event.origin_switch_ok is True


def test_xyz_home_event_ignores_non_dict_payloads():
    assert try_parse_xyz_home_event([]) is None
    assert try_parse_xyz_home_event("not-json") is None
    assert try_parse_xyz_home_event(None) is None
