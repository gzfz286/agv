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


def test_fast_profile_is_twenty_percent_above_previous_fast_default():
    text = SOURCE.read_text(encoding="utf-8")
    match = re.search(
        r'"fast":\s*SpeedProfile\(\s*"fast",\s*'
        r"([0-9.]+),\s*([0-9.]+),\s*([0-9.]+),\s*(-[0-9.]+),\s*"
        r"([0-9]+),\s*([0-9.]+),\s*([0-9]+),\s*([0-9]+),\s*"
        r"([0-9.]+),\s*([0-9.]+),\s*(-[0-9.]+)\s*,?",
        text,
    )
    assert match is not None, "fast profile missing or layout changed"

    (
        desired_linear_vel,
        smoother_max_v,
        max_accel,
        max_decel,
        wheel_max_rpm,
        wheel_max_v,
        wheel_accel_ms,
        wheel_decel_ms,
        max_angular_velocity,
        max_angular_accel,
        max_angular_decel,
    ) = match.groups()

    assert float(desired_linear_vel) == 0.648
    assert float(smoother_max_v) == 0.666
    assert int(wheel_max_rpm) == 90
    assert float(wheel_max_v) == 0.666
    assert float(max_accel) == 0.30
    assert float(max_decel) == -0.40
    assert int(wheel_accel_ms) == 50
    assert int(wheel_decel_ms) == 50
    assert float(max_angular_velocity) == 0.45
    assert float(max_angular_accel) == 0.45
    assert float(max_angular_decel) == -0.45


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


def test_speed_tuner_publishes_and_retries_selected_profile_for_late_nav_stack():
    text = SOURCE.read_text(encoding="utf-8")

    assert "from std_msgs.msg import String" in text
    assert "from rclpy.qos import DurabilityPolicy" in text
    assert "DurabilityPolicy.TRANSIENT_LOCAL" in text
    assert '"navigation_speed_profile"' in text
    assert "self._current_profile_name = \"fast\"" in text
    assert "self._pending_profile_name: str | None = None" in text
    assert "self._pending_profile_name = profile.name" in text
    assert "self.create_timer(1.0, self._retry_pending_profile" in text
    assert "def _publish_current_profile" in text
    assert "def _retry_pending_profile" in text
    assert "response.success = True" in text
    assert "pending apply" in text


def test_pending_profile_retry_does_not_repeatedly_touch_wheel_driver():
    text = SOURCE.read_text(encoding="utf-8")
    body = re.search(
        r"def _retry_pending_profile\(self\) -> None:(.*?)\n    def ",
        text,
        re.S,
    ).group(1)

    assert "_apply_nav2_profile(profile)" in body
    assert "_wheel_params" not in body
