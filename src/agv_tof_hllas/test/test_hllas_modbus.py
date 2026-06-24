import math

from agv_tof_hllas.hllas_modbus import (
    SensorReading,
    build_read_distance_request,
    compute_pair_alignment,
    crc16_modbus,
    parse_distance_response,
    summarize_readings,
)


def test_builds_modbus_read_distance_request_for_register_zero():
    assert build_read_distance_request(1) == bytes.fromhex("01 03 00 00 00 01 84 0a")


def test_parses_distance_response_with_crc_validation():
    assert parse_distance_response(1, bytes.fromhex("01 03 02 07 d0 bb e8")) == 2000


def test_rejects_response_with_bad_crc():
    assert parse_distance_response(2, bytes.fromhex("02 03 02 03 d9 3f 6a")) is None


def test_summarizes_four_sensor_readings_with_stale_mask_and_min_distances():
    readings = {
        "front_left": SensorReading(sensor_id=1, distance_mm=420, ok=True),
        "front_right": SensorReading(sensor_id=2, distance_mm=None, ok=False),
        "rear_left": SensorReading(sensor_id=3, distance_mm=900, ok=True),
        "rear_right": SensorReading(sensor_id=4, distance_mm=610, ok=True),
    }

    state = summarize_readings(
        readings,
        enabled=True,
        stop_distance_m=0.45,
        warning_distance_m=0.80,
    )

    assert state.stale is True
    assert state.stale_mask == 0b0010
    assert math.isclose(state.front_left_m, 0.420)
    assert state.front_right_m == 0.0
    assert math.isclose(state.rear_min_m, 0.610)
    assert state.front_stop is True
    assert state.rear_stop is False
    assert state.level == "stale"
    assert state.blocked_direction == "front"


def test_computes_pair_alignment_from_left_right_distances_and_baseline():
    alignment = compute_pair_alignment(0.50, 0.56, baseline_m=0.29)

    assert math.isclose(alignment.center_m, 0.53)
    assert math.isclose(alignment.right_minus_left_m, 0.06)
    assert math.isclose(alignment.angle_rad, math.atan(0.06 / 0.29))
    assert math.isclose(alignment.angle_deg, math.degrees(math.atan(0.06 / 0.29)))


def test_crc_matches_manual_example_from_sensor_documentation():
    payload = bytes.fromhex("ff 03 00 01 00 01")
    crc = crc16_modbus(payload)

    assert crc.to_bytes(2, "little") == bytes.fromhex("c0 14")
