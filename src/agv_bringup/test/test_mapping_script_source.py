from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "start_nav_mapping_test.sh"


def test_mapping_script_enables_depth_camera_avoidance_but_keeps_unplugged_tof_safe():
    text = SCRIPT.read_text(encoding="utf-8")

    assert "use_real_mcu:=false" in text
    assert "use_real_camera:=true" in text
    assert "depth_obstacle_mode:=saved" in text
    assert "depth_avoidance_enabled:=true" in text
    assert "tof_safety_enabled:=false" in text
    assert "tof_fail_closed_on_stale:=false" in text
    assert "safety_fail_closed_on_safety_stale:=false" in text
    assert "safety_fail_closed_on_health_stale:=false" in text
