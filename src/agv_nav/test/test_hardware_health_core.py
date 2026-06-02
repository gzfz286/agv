from agv_nav.hardware_health_core import (
    BatterySnapshot,
    ComponentSnapshot,
    SafetySnapshot,
    evaluate_hardware_health,
    normalize_uint8_level,
    should_update_last_seen,
)


def test_all_required_components_fresh_reports_ok():
    result = evaluate_hardware_health(
        now_s=10.0,
        components=[
            ComponentSnapshot("wheel", last_seen_s=9.9, timeout_s=0.7, required=True),
            ComponentSnapshot("imu", last_seen_s=9.8, timeout_s=0.7, required=True),
            ComponentSnapshot("lidar", last_seen_s=9.6, timeout_s=1.0, required=True),
            ComponentSnapshot("mcu", last_seen_s=9.9, timeout_s=0.7, required=True),
        ],
        safety=SafetySnapshot(),
        battery=BatterySnapshot(),
    )

    assert result.state == "ok"
    assert result.stop_required is False
    assert result.components["wheel"].state == "ok"
    assert result.reasons == []


def test_required_stale_component_requires_stop():
    result = evaluate_hardware_health(
        now_s=10.0,
        components=[
            ComponentSnapshot("wheel", last_seen_s=8.8, timeout_s=0.7, required=True),
            ComponentSnapshot("tof", last_seen_s=None, timeout_s=0.5, required=False),
        ],
        safety=SafetySnapshot(),
        battery=BatterySnapshot(),
    )

    assert result.state == "stop_required"
    assert result.stop_required is True
    assert result.components["wheel"].state == "stale"
    assert result.components["tof"].state == "not_required"
    assert "wheel stale" in result.reasons
    assert "tof stale" not in result.reasons


def test_safety_emergency_is_fault_latched():
    result = evaluate_hardware_health(
        now_s=10.0,
        components=[
            ComponentSnapshot("mcu", last_seen_s=9.9, timeout_s=0.7, required=True),
        ],
        safety=SafetySnapshot(emergency_stop=True),
        battery=BatterySnapshot(),
    )

    assert result.state == "fault_latched"
    assert result.stop_required is True
    assert "emergency_stop" in result.reasons


def test_drive_fault_requires_stop_without_hiding_component_freshness():
    result = evaluate_hardware_health(
        now_s=10.0,
        components=[
            ComponentSnapshot(
                "wheel",
                last_seen_s=9.9,
                timeout_s=0.7,
                required=True,
                fault=True,
                detail="ZLAC left fault",
            ),
        ],
        safety=SafetySnapshot(),
        battery=BatterySnapshot(),
    )

    assert result.state == "stop_required"
    assert result.stop_required is True
    assert result.components["wheel"].state == "fault"
    assert "wheel fault: ZLAC left fault" in result.reasons


def test_battery_warning_and_stop_thresholds():
    warning = evaluate_hardware_health(
        now_s=10.0,
        components=[],
        safety=SafetySnapshot(),
        battery=BatterySnapshot(voltage=22.5, warning_voltage=23.0, stop_voltage=21.5),
    )
    stopped = evaluate_hardware_health(
        now_s=10.0,
        components=[],
        safety=SafetySnapshot(),
        battery=BatterySnapshot(voltage=21.0, warning_voltage=23.0, stop_voltage=21.5),
    )

    assert warning.state == "degraded"
    assert warning.stop_required is False
    assert "battery low: 22.50V" in warning.reasons
    assert stopped.state == "stop_required"
    assert stopped.stop_required is True
    assert "battery critical: 21.00V" in stopped.reasons


def test_last_seen_updates_are_throttled_for_high_rate_topics():
    assert should_update_last_seen(None, now_s=10.0, min_interval_s=0.1) is True
    assert should_update_last_seen(9.95, now_s=10.0, min_interval_s=0.1) is False
    assert should_update_last_seen(9.89, now_s=10.0, min_interval_s=0.1) is True


def test_normalize_uint8_level_accepts_ros_byte_fields():
    assert normalize_uint8_level(b"\x00") == 0
    assert normalize_uint8_level(b"\x02") == 2
    assert normalize_uint8_level(bytearray([1])) == 1
    assert normalize_uint8_level(3) == 3
