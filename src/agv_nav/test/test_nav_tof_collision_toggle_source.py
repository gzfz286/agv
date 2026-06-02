from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
GUARD = PKG / "agv_nav" / "tof_safety_guard_node.py"
HEALTH = PKG / "agv_nav" / "hardware_health_node.py"


def test_tof_guard_subscribes_to_collision_enable_topic_and_bypasses_when_disabled():
    text = GUARD.read_text(encoding="utf-8")

    assert "from std_msgs.msg import Bool, String" in text
    assert '"tof_collision_enabled"' in text
    assert "def _on_tof_collision_enabled(self, msg: Bool) -> None:" in text
    assert "self._tof_collision_enabled" in text
    assert "replace(self._cfg, enabled=" in text
    assert "self._clear_recovery_state()" in text
    assert '"enabled": bool(config.enabled)' in text


def test_hardware_health_ignores_tof_stale_warning_when_collision_switch_is_off():
    text = HEALTH.read_text(encoding="utf-8")

    assert "self._tof_reported_stale = bool(msg.stale) and bool(msg.enabled)" in text
