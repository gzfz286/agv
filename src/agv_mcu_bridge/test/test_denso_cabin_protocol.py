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
    assert _line_dict(build_door_rpc("open", door_id=1)) == {
        "cmd": "rpc", "device": "door", "op": "open", "id": 1
    }
    assert _line_dict(build_slot_rpc("roll_in", slot=3, speed=1200)) == {
        "cmd": "rpc", "device": "slot", "op": "roll_in", "id": 3, "speed": 1200
    }
    assert _line_dict(build_xyz_rpc("move_slot", slot=5)) == {
        "cmd": "rpc", "device": "xyz", "op": "move_slot", "slot": 5
    }
    assert _line_dict(build_sensor_rpc("laser_status")) == {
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
