from agv_mcu_bridge.stm32_protocol import try_parse_estop_event


def test_try_parse_estop_event_accepts_hardware_di_payload():
    state = try_parse_estop_event({
        "type": "event",
        "device": "estop",
        "event": "hardware",
        "active": 1,
        "latched": 1,
        "source": "di",
        "di": 1,
    })

    assert state is not None
    assert state.active is True
    assert state.latched is True
    assert state.source == "di"
    assert state.input_id == 1


def test_try_parse_estop_event_rejects_unrelated_payloads():
    assert try_parse_estop_event({
        "type": "event",
        "device": "tof",
        "event": "safety",
    }) is None
