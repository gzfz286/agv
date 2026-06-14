from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "agv_nav" / "nav_speed_tuner_node.py"


def _profile_numbers(name: str) -> tuple[float, float, float, int, int, float, float, float]:
    text = SOURCE.read_text(encoding="utf-8")
    pattern = (
        rf'"{re.escape(name)}":\s*SpeedProfile\('
        rf'\s*"{re.escape(name)}",\s*'
        r"([0-9.]+),\s*([0-9.]+),\s*[0-9.]+,\s*-[0-9.]+,\s*"
        r"[0-9]+,\s*([0-9.]+),\s*([0-9]+),\s*([0-9]+),\s*"
        r"([0-9.]+),\s*([0-9.]+),\s*-([0-9.]+)\s*,?"
    )
    match = re.search(pattern, text)
    assert match is not None, f"{name} profile missing or layout changed"
    groups = match.groups()
    return (
        float(groups[0]),
        float(groups[1]),
        float(groups[2]),
        int(groups[3]),
        int(groups[4]),
        float(groups[5]),
        float(groups[6]),
        -float(groups[7]),
    )


def test_speed_profiles_do_not_request_more_than_wheel_limit():
    for profile in ("slow", "standard", "fast"):
        (
            desired_linear_vel,
            smoother_max_v,
            wheel_max_v,
            _wheel_accel_ms,
            _wheel_decel_ms,
            _max_angular_velocity,
            _max_angular_accel,
            _max_angular_decel,
        ) = _profile_numbers(profile)

        assert desired_linear_vel <= wheel_max_v
        assert smoother_max_v <= wheel_max_v + 0.01


def test_standard_profile_matches_safe_default_navigation_speed():
    (
        desired_linear_vel,
        smoother_max_v,
        wheel_max_v,
        _wheel_accel_ms,
        _wheel_decel_ms,
        _max_angular_velocity,
        _max_angular_accel,
        _max_angular_decel,
    ) = _profile_numbers("standard")

    assert 0.30 <= desired_linear_vel <= 0.32
    assert 0.32 <= smoother_max_v <= 0.34
    assert 0.32 <= wheel_max_v <= 0.34


def test_speed_profiles_keep_final_field_wheel_ramp_for_heavy_chassis():
    for profile in ("slow", "standard", "fast"):
        (
            _desired_linear_vel,
            _smoother_max_v,
            _wheel_max_v,
            wheel_accel_ms,
            wheel_decel_ms,
            max_angular_velocity,
            max_angular_accel,
            max_angular_decel,
        ) = _profile_numbers(profile)

        assert wheel_accel_ms == 50
        assert wheel_decel_ms == 50
        assert max_angular_velocity <= 0.50
        assert max_angular_accel <= 0.50
        assert max_angular_decel >= -0.50


def test_speed_tuner_applies_profile_angular_limits_to_smoother():
    text = SOURCE.read_text(encoding="utf-8")

    assert "profile.max_angular_velocity" in text
    assert "profile.max_angular_accel" in text
    assert "profile.max_angular_decel" in text
