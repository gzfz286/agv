import pytest

from agv_nav.dock_alignment_mode_core import (
    SUPPORTED_MODES,
    normalize_mode,
    select_mode,
)


def test_supported_dock_alignment_modes_are_stable():
    assert SUPPORTED_MODES == ("laser_range", "reflector", "hybrid")


def test_normalize_mode_accepts_only_supported_values():
    assert normalize_mode(" laser_range ") == "laser_range"
    assert normalize_mode("reflector") == "reflector"
    assert normalize_mode("hybrid") == "hybrid"
    assert normalize_mode("bad", default="reflector") == "reflector"
    assert normalize_mode("", default="laser_range") == "laser_range"


def test_select_mode_rejects_unknown_value_and_keeps_current_mode():
    ok = select_mode("laser_range", current_mode="hybrid")
    assert ok.success is True
    assert ok.mode == "laser_range"
    assert "laser_range" in ok.message

    rejected = select_mode("camera", current_mode="laser_range")
    assert rejected.success is False
    assert rejected.mode == "laser_range"
    assert "unsupported" in rejected.message
