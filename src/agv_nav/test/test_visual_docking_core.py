import pytest

from agv_nav.visual_docking_core import (
    MarkerObservation,
    VisualDockingConfig,
    compute_visual_docking_command,
    is_visual_observation_fresh,
)


def test_visual_docking_defaults_to_disabled_and_outputs_no_motion():
    decision = compute_visual_docking_command(
        MarkerObservation(lateral_m=0.08, forward_m=0.65, yaw_rad=0.12),
        VisualDockingConfig(),
    )

    assert decision.state == "disabled"
    assert decision.linear_x == pytest.approx(0.0)
    assert decision.angular_z == pytest.approx(0.0)
    assert decision.aligned is False


def test_visual_docking_reports_aligned_inside_final_tolerance():
    decision = compute_visual_docking_command(
        MarkerObservation(lateral_m=0.005, forward_m=0.452, yaw_rad=0.01),
        VisualDockingConfig(enabled=True),
    )

    assert decision.state == "aligned"
    assert decision.aligned is True
    assert decision.linear_x == pytest.approx(0.0)
    assert decision.angular_z == pytest.approx(0.0)


def test_visual_docking_generates_capped_fine_alignment_command():
    decision = compute_visual_docking_command(
        MarkerObservation(lateral_m=0.20, forward_m=0.90, yaw_rad=0.20),
        VisualDockingConfig(
            enabled=True,
            desired_distance_m=0.45,
            max_linear_mps=0.05,
            max_angular_z=0.18,
        ),
    )

    assert decision.state == "aligning"
    assert decision.aligned is False
    assert decision.linear_x == pytest.approx(0.05)
    assert decision.angular_z == pytest.approx(0.18)


def test_visual_observation_freshness_rejects_missing_and_stale_frames():
    assert is_visual_observation_fresh(None, now_s=10.0, timeout_s=1.0) is False
    assert is_visual_observation_fresh(9.2, now_s=10.0, timeout_s=1.0) is True
    assert is_visual_observation_fresh(8.9, now_s=10.0, timeout_s=1.0) is False
