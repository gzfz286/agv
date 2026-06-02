import json

import agv_mcu_bridge.stm32_protocol as protocol


def _api(name):
    value = getattr(protocol, name, None)
    assert value is not None, f"stm32_protocol.{name} is missing"
    return value


def _payload(step):
    return json.loads(step.command.decode("ascii").strip())


def test_build_rpc_line_uses_extensible_device_operation_envelope():
    line = _api("build_rpc_line")("bay", "open", 1)

    assert json.loads(line.decode("ascii")) == {
        "cmd": "rpc",
        "device": "bay",
        "op": "open",
        "id": 1,
    }


def test_open_door_uses_high_level_bay_rpc_command():
    steps = _api("build_command_steps")(
        _api("CMD_OPEN_DOOR"), 1, _api("default_hardware_config")()
    )

    assert [_payload(step) for step in steps] == [
        {"cmd": "rpc", "device": "bay", "op": "open", "id": 1}
    ]
    assert steps[0].delay_after_ms == 0


def test_close_door_uses_high_level_bay_rpc_command():
    steps = _api("build_command_steps")(
        _api("CMD_CLOSE_DOOR"), 1, _api("default_hardware_config")()
    )

    assert [_payload(step) for step in steps] == [
        {"cmd": "rpc", "device": "bay", "op": "close", "id": 1}
    ]


def test_push_and_retract_use_high_level_bay_rpc_commands():
    config = _api("default_hardware_config")()

    push_steps = _api("build_command_steps")(_api("CMD_PUSH"), 3, config)
    retract_steps = _api("build_command_steps")(_api("CMD_RETRACT"), 3, config)

    assert [_payload(step) for step in push_steps] == [
        {"cmd": "rpc", "device": "bay", "op": "push", "id": 3}
    ]
    assert [_payload(step) for step in retract_steps] == [
        {"cmd": "rpc", "device": "bay", "op": "retract", "id": 3}
    ]


def test_reset_without_target_stops_all_push_motors():
    steps = _api("build_command_steps")(
        _api("CMD_RESET"), 0, _api("default_hardware_config")()
    )

    assert [_payload(step) for step in steps] == [
        {"cmd": "rpc", "device": "bay", "op": "stop"}
    ]
