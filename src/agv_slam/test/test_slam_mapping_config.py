from pathlib import Path
import re


CONFIG = Path(__file__).parents[1] / "config" / "slam_toolbox_async.yaml"


def _value(name: str) -> str:
    text = CONFIG.read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(name)}:\s*([^\s#]+)", text, re.MULTILINE)
    assert match is not None, f"{name} missing from {CONFIG}"
    return match.group(1)


def _float(name: str) -> float:
    return float(_value(name))


def test_mapping_scan_matcher_cannot_snap_pose_back_to_origin():
    travel_gate = _float("minimum_travel_distance")
    search_window = _float("correlation_search_space_dimension")

    assert travel_gate >= 0.20
    assert search_window <= 0.12
    assert search_window < travel_gate
    assert _value("do_loop_closing") == "false"


def test_mapping_laser_range_is_limited_to_stable_indoor_returns():
    assert _float("min_laser_range") >= 0.20
    assert _float("max_laser_range") <= 12.0
    assert _float("scan_buffer_maximum_scan_distance") <= _float("max_laser_range")
