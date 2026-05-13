import numpy as np
import pytest

from agv_nav.depth_avoidance_core import (
    DepthAvoidanceConfig,
    DepthCommand,
    compute_nav_avoidance,
    extract_sector_distances,
    is_depth_observation_fresh,
)


def test_extract_sector_distances_converts_mm_and_ignores_invalid_pixels():
    frame = np.array(
        [
            [0, 900, 850, 410, 390, 300],
            [0, 920, 830, 430, 370, 310],
        ],
        dtype=np.float32,
    )
    cfg = DepthAvoidanceConfig(min_depth=0.2, max_depth=1.5)

    left, center, right = extract_sector_distances(frame, cfg)

    assert left == pytest.approx(0.905, abs=0.01)
    assert center == pytest.approx(0.415, abs=0.02)
    assert right == pytest.approx(0.307, abs=0.02)


def test_compute_nav_avoidance_prefers_clear_left_side():
    cfg = DepthAvoidanceConfig()
    result = compute_nav_avoidance(
        DepthCommand(linear_x=0.2, angular_z=0.0),
        left_distance=1.1,
        center_distance=0.48,
        right_distance=0.31,
        config=cfg,
    )

    assert result.state == "avoid_left"
    assert 0.0 < result.angular_z <= cfg.max_avoid_angular_z
    assert 0.0 < result.linear_x < 0.2


def test_compute_nav_avoidance_stops_when_center_too_close():
    result = compute_nav_avoidance(
        DepthCommand(linear_x=0.2, angular_z=0.0),
        left_distance=1.1,
        center_distance=0.25,
        right_distance=1.1,
        config=DepthAvoidanceConfig(),
    )

    assert result.state == "stop"
    assert result.linear_x == 0.0
    assert result.angular_z == 0.0


def test_compute_nav_avoidance_allows_clear_in_place_turn_inside_stop_distance():
    cfg = DepthAvoidanceConfig(stop_distance=0.35, side_clearance=0.20)

    result = compute_nav_avoidance(
        DepthCommand(linear_x=0.0, angular_z=0.18),
        left_distance=0.80,
        center_distance=0.25,
        right_distance=0.25,
        config=cfg,
    )

    assert result.state == "turn_in_place"
    assert result.linear_x == 0.0
    assert result.angular_z == pytest.approx(0.18)


def test_depth_freshness_requires_recent_positive_age():
    assert is_depth_observation_fresh(None, now_s=10.0, timeout_s=1.0) is False
    assert is_depth_observation_fresh(9.5, now_s=10.0, timeout_s=1.0) is True
    assert is_depth_observation_fresh(8.0, now_s=10.0, timeout_s=1.0) is False
    assert is_depth_observation_fresh(10.5, now_s=10.0, timeout_s=1.0) is False
