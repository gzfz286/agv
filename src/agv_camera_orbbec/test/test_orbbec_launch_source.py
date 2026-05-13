from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LAUNCH = ROOT / "launch" / "orbbec.launch.py"


def test_orbbec_launch_uses_old_project_gemini_330_safety_profile():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "gemini_330_series.launch.py" in text
    assert "'enable_color': 'false'" in text
    assert "'enable_depth': 'true'" in text
    assert "'enable_point_cloud': 'true'" in text
    assert "'enable_accel': 'true'" in text
    assert "'enable_gyro': 'true'" in text
    assert "'uvc_backend': 'v4l2'" in text
    assert "'depth_registration': 'true'" in text
    assert "'align_mode': 'SW'" in text
