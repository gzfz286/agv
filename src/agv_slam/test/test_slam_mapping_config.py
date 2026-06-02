from pathlib import Path
import re


CONFIG = Path(__file__).parents[1] / "config" / "slam_toolbox_async.yaml"
LOCALIZATION_CONFIG = Path(__file__).parents[1] / "config" / "slam_toolbox_localization.yaml"


def _value(name: str, path: Path = CONFIG) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(rf"^\s*{re.escape(name)}:\s*([^\s#]+)", text, re.MULTILINE)
    assert match is not None, f"{name} missing from {path}"
    return match.group(1)


def _float(name: str, path: Path = CONFIG) -> float:
    return float(_value(name, path))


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


def test_localization_updates_often_enough_for_navigation():
    assert _float("max_laser_range", LOCALIZATION_CONFIG) <= 12.0
    assert _float("minimum_time_interval", LOCALIZATION_CONFIG) <= 0.25
    assert 0.15 <= _float("minimum_travel_distance", LOCALIZATION_CONFIG) <= 0.25
    assert 0.12 <= _float("minimum_travel_heading", LOCALIZATION_CONFIG) <= 0.25
