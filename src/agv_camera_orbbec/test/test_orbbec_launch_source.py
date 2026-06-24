from pathlib import Path
import ast
import re


ROOT = Path(__file__).resolve().parents[1]
LAUNCH = ROOT / "launch" / "orbbec.launch.py"


def test_orbbec_launch_uses_old_project_gemini_330_safety_profile():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "gemini_330_series.launch.py" in text
    assert "'enable_color': 'false'" in text
    assert "'enable_depth': 'true'" in text
    assert "'enable_point_cloud': 'true'" in text
    assert "'enable_accel': 'false'" in text
    assert "'enable_gyro': 'false'" in text
    assert "'uvc_backend': 'v4l2'" in text
    assert "'depth_registration': 'true'" in text
    assert "'align_mode': 'SW'" in text


def test_base_to_camera_tf_matches_upward_45_degree_mount():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "base_to_camera" in text
    match = re.search(
        r"name='base_to_camera'.*?arguments=(\[[^\]]+\])",
        text,
        flags=re.S,
    )
    assert match, "base_to_camera static transform arguments not found"
    args = ast.literal_eval(match.group(1))

    assert args == [
        "0.10",
        "0.0",
        "0.25",
        "0",
        "-0.382683",
        "0",
        "0.923880",
        "base_link",
        "camera_link",
    ]
