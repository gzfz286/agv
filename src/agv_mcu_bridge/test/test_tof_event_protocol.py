import pytest

from agv_mcu_bridge.stm32_protocol import try_parse_tof_event


def test_try_parse_tof_event_accepts_lower_computer_event_payload():
    state = try_parse_tof_event({
        "type": "event",
        "device": "tof",
        "event": "safety",
        "level": "stop",
        "blocked": "front",
        "fl": 390,
        "fr": 520,
        "rl": 900,
        "rr": 870,
        "front_min_mm": 390,
        "rear_min_mm": 870,
        "stale_mask": 0,
    })

    assert state is not None
    assert state.front_stop is True
    assert state.rear_stop is False
    assert state.front_min_m == pytest.approx(0.390)
    assert state.rear_min_m == pytest.approx(0.870)
    assert state.front_left_m == pytest.approx(0.390)
    assert state.front_right_m == pytest.approx(0.520)
    assert state.rear_left_m == pytest.approx(0.900)
    assert state.rear_right_m == pytest.approx(0.870)


def test_try_parse_tof_event_accepts_compact_type_payload():
    state = try_parse_tof_event({
        "type": "tof",
        "level": "normal",
        "blocked": "none",
        "front_min_mm": 800,
        "rear_min_mm": 760,
    })

    assert state is not None
    assert state.front_stop is False
    assert state.rear_stop is False
    assert state.front_min_m == pytest.approx(0.800)


def test_try_parse_tof_event_rejects_rpc_payloads():
    assert try_parse_tof_event({
        "type": "rpc",
        "ok": 1,
        "device": "bay",
        "op": "open",
    }) is None


def test_try_parse_tof_event_marks_stale_masks():
    state = try_parse_tof_event({
        "type": "event",
        "device": "tof",
        "event": "safety",
        "level": "stale",
        "blocked": "front",
        "front_stop": 1,
        "rear_stop": 1,
        "front_min_mm": 0,
        "rear_min_mm": 900,
        "stale_mask": 0x03,
    })

    assert state is not None
    assert state.front_stop is True
    assert state.rear_stop is True
    assert state.stale is True
    assert state.stale_mask == 0x03
    assert state.front_min_m is None
