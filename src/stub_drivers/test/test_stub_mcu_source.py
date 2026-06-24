from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_stub_mcu_publishes_safety_faster_than_hardware_health_timeout():
    source = (ROOT / "src/stub_drivers/src/stub_mcu.cpp").read_text(encoding="utf-8")

    assert "create_wall_timer(std::chrono::milliseconds(200)" in source
    assert "std::chrono::milliseconds(1000)" not in source
    assert "pub_safe_->publish(s)" in source


def test_stub_mcu_battery_publisher_can_be_disabled_when_real_wheel_publishes():
    source = (ROOT / "src/stub_drivers/src/stub_mcu.cpp").read_text(encoding="utf-8")

    assert 'declare_parameter<bool>("publish_battery_state", true)' in source
    assert "publish_battery_state_" in source
    assert "if (publish_battery_state_)" in source
    assert "pub_bat_->publish(b)" in source
