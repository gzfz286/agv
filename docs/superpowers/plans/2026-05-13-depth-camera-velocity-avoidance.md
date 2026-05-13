# Depth Camera Velocity Avoidance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Orbbec depth-camera near-field velocity avoidance to the second-version AGV without connecting depth data to Nav2 costmaps.

**Architecture:** Keep SLAM, localization, map loading, `/scan` costmaps, and final `/cmd_vel` execution unchanged. Insert `depth_nav_avoidance_node` between Nav2 controller output `/cmd_vel_nav` and Nav2 `velocity_smoother`, with stale-depth and disabled modes passing commands through.

**Tech Stack:** ROS 2 Humble, Python `rclpy`, NumPy, Nav2 launch structure, pytest source-contract tests, PowerShell deployment script, SSH target `ok@192.168.0.120`.

---

## File Map

- Create: `src/agv_nav/agv_nav/depth_avoidance_core.py`
  Pure logic for unit conversion, sector extraction, freshness checks, and command decisions.
- Create: `src/agv_nav/agv_nav/depth_nav_avoidance_node.py`
  ROS node that subscribes `/camera/depth/image_raw` and `/cmd_vel_nav`, publishes `/cmd_vel_depth_avoid` plus JSON status.
- Create: `src/agv_nav/launch/navigation_with_depth_avoidance.launch.py`
  Nav2 launch wrapper that inserts the depth node and keeps velocity smoother output on `/cmd_vel`.
- Modify: `src/agv_nav/setup.py`
  Install launch file and register `depth_nav_avoidance_node`.
- Modify: `src/agv_nav/config/nav2_params.yaml`
  Add a `depth_nav_avoidance_node` parameter section only. Do not alter costmap `observation_sources`.
- Modify: `src/agv_nav/agv_nav/nav_orchestrator_node.py`
  Start `navigation_with_depth_avoidance.launch.py` from `agv_nav` instead of upstream `nav2_bringup/navigation_launch.py`.
- Modify: `src/agv_camera_orbbec/launch/orbbec.launch.py`
  Use the old-project Orbbec Gemini 330 safety parameters while keeping `present:=false` passthrough behavior.
- Modify: `src/agv_camera_orbbec/README.md`
  Document the target-side SDK copy/build path and topic checks.
- Test: `src/agv_nav/test/test_depth_avoidance_core.py`
  Logic tests for sectors, pass-through, slow, avoid, stop, and stale-depth helpers.
- Test: `src/agv_nav/test/test_depth_nav_launch_source.py`
  Source-contract tests for the inserted velocity chain and no costmap integration.
- Test: `src/agv_camera_orbbec/test/test_orbbec_launch_source.py`
  Source-contract tests for the copied Gemini 330 launch parameters.

### Task 1: Add Depth Avoidance Core

**Files:**
- Create: `src/agv_nav/test/test_depth_avoidance_core.py`
- Create: `src/agv_nav/agv_nav/depth_avoidance_core.py`

- [ ] **Step 1: Write the failing test**

```python
import math

import numpy as np

from agv_nav.depth_avoidance_core import (
    DepthAvoidanceConfig,
    DepthCommand,
    compute_nav_avoidance,
    extract_sector_distances,
    is_depth_observation_fresh,
)


def test_extract_sector_distances_converts_mm_and_ignores_invalid_pixels():
    frame = np.array(
        [[0, 900, 850, 410, 390, 300], [0, 920, 830, 430, 370, 310]],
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


def test_depth_freshness_requires_recent_positive_age():
    assert is_depth_observation_fresh(None, now_s=10.0, timeout_s=1.0) is False
    assert is_depth_observation_fresh(9.5, now_s=10.0, timeout_s=1.0) is True
    assert is_depth_observation_fresh(8.0, now_s=10.0, timeout_s=1.0) is False
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
python -m pytest src/agv_nav/test/test_depth_avoidance_core.py -q
```

Expected: FAIL because `agv_nav.depth_avoidance_core` does not exist.

- [ ] **Step 3: Write minimal implementation**

Implement dataclasses `DepthAvoidanceConfig`, `DepthCommand`, `GuardDecision`, `extract_sector_distances`, `is_depth_observation_fresh`, and `compute_nav_avoidance` in `src/agv_nav/agv_nav/depth_avoidance_core.py`.

- [ ] **Step 4: Run test to verify it passes**

Run:

```powershell
python -m pytest src/agv_nav/test/test_depth_avoidance_core.py -q
```

Expected: PASS.

### Task 2: Add ROS Node and Nav2 Velocity Chain

**Files:**
- Create: `src/agv_nav/agv_nav/depth_nav_avoidance_node.py`
- Create: `src/agv_nav/launch/navigation_with_depth_avoidance.launch.py`
- Modify: `src/agv_nav/setup.py`
- Modify: `src/agv_nav/config/nav2_params.yaml`
- Modify: `src/agv_nav/agv_nav/nav_orchestrator_node.py`
- Create: `src/agv_nav/test/test_depth_nav_launch_source.py`

- [ ] **Step 1: Write the failing source-contract test**

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT
LAUNCH = PKG / "launch" / "navigation_with_depth_avoidance.launch.py"
SETUP = PKG / "setup.py"
PARAMS = PKG / "config" / "nav2_params.yaml"
ORCH = PKG / "agv_nav" / "nav_orchestrator_node.py"


def test_depth_node_console_script_and_params_are_registered():
    assert "depth_nav_avoidance_node = agv_nav.depth_nav_avoidance_node:main" in SETUP.read_text(encoding="utf-8")
    params = PARAMS.read_text(encoding="utf-8")
    assert "depth_nav_avoidance_node:" in params
    assert "slow_distance: 0.9" in params
    assert "depth_timeout_s: 1.0" in params


def test_navigation_launch_inserts_depth_velocity_chain():
    text = LAUNCH.read_text(encoding="utf-8")
    assert "executable='depth_nav_avoidance_node'" in text
    assert "('cmd_vel', 'cmd_vel_nav')" in text
    assert "('cmd_vel', 'cmd_vel_depth_avoid')" in text
    assert "('cmd_vel_smoothed', 'cmd_vel')" in text


def test_depth_not_connected_to_costmaps():
    params = PARAMS.read_text(encoding="utf-8")
    assert "observation_sources: scan" in params
    assert "camera_obstacles" not in params
    assert "/camera/depth/points" not in params


def test_orchestrator_uses_agv_nav_depth_launch():
    text = ORCH.read_text(encoding="utf-8")
    assert '_BRINGUP_PKG = "agv_nav"' in text
    assert '_BRINGUP_LAUNCH = "navigation_with_depth_avoidance.launch.py"' in text
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
python -m pytest src/agv_nav/test/test_depth_nav_launch_source.py -q
```

Expected: FAIL because the launch file, console script, params, and orchestrator wiring are not present.

- [ ] **Step 3: Write minimal implementation**

Add the node, setup entry point, custom launch file, params block, and orchestrator constants. Keep costmap sections unchanged.

- [ ] **Step 4: Run test to verify it passes**

Run:

```powershell
python -m pytest src/agv_nav/test/test_depth_nav_launch_source.py -q
```

Expected: PASS.

### Task 3: Align Orbbec Launch With Old Project Safety Profile

**Files:**
- Modify: `src/agv_camera_orbbec/launch/orbbec.launch.py`
- Modify: `src/agv_camera_orbbec/README.md`
- Create: `src/agv_camera_orbbec/test/test_orbbec_launch_source.py`

- [ ] **Step 1: Write the failing source-contract test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
python -m pytest src/agv_camera_orbbec/test/test_orbbec_launch_source.py -q
```

Expected: FAIL because current launch still uses `gemini2.launch.py` and color defaults.

- [ ] **Step 3: Write minimal implementation**

Update `orbbec.launch.py` to include `orbbec_camera/launch/gemini_330_series.launch.py` with old-project safety arguments. Keep `present:=false` behavior.

- [ ] **Step 4: Run test to verify it passes**

Run:

```powershell
python -m pytest src/agv_camera_orbbec/test/test_orbbec_launch_source.py -q
```

Expected: PASS.

### Task 4: Local Verification

**Files:**
- Modify only if tests expose issues.

- [ ] **Step 1: Run focused tests**

```powershell
python -m pytest src/agv_nav/test/test_depth_avoidance_core.py src/agv_nav/test/test_depth_nav_launch_source.py src/agv_camera_orbbec/test/test_orbbec_launch_source.py src/agv_nav/test/test_nav_orchestrator_source.py src/agv_nav/test/test_nav2_params_source.py -q
```

Expected: PASS.

- [ ] **Step 2: Run package tests most likely affected**

```powershell
python -m pytest src/agv_nav/test src/agv_camera_orbbec/test -q
```

Expected: PASS.

### Task 5: Package and Deploy to Target

**Files:**
- Use existing `deploy_to_target.ps1`.

- [ ] **Step 1: Build deploy ZIP**

```powershell
Compress-Archive -Path VERSION,DEPLOY.md,APPLY.md,remote_setup.sh,scripts,src -DestinationPath .\agv_ws_P1.zip -Force
```

Expected: ZIP exists at `.\agv_ws_P1.zip`.

- [ ] **Step 2: Deploy to target**

```powershell
.\deploy_to_target.ps1 -Target ok@192.168.0.120 -NoDeps
```

Expected: SSH upload succeeds and remote `colcon build` exits 0.

- [ ] **Step 3: Remote smoke checks**

```powershell
ssh ok@192.168.0.120 "bash -lc 'source /opt/ros/humble/setup.bash && source ~/agv_ws/install/setup.bash && ros2 pkg executables agv_nav | grep depth_nav_avoidance_node && ros2 launch agv_camera_orbbec orbbec.launch.py present:=false >/tmp/agv_orbbec_smoke.log 2>&1 & pid=$!; sleep 3; kill $pid 2>/dev/null || true; grep -E \"Skipping driver|agv_camera_orbbec\" /tmp/agv_orbbec_smoke.log'"
```

Expected: executable exists and Orbbec wrapper can launch in `present:=false` mode without crashing.

## Self-Review

- Spec coverage:
  - No costmap integration: Task 2 tests lock `/scan`-only costmap behavior.
  - Velocity-chain avoidance: Task 1 and Task 2.
  - Old-project Orbbec launch profile: Task 3.
  - Deployment to `192.168.0.120`: Task 5.
- Placeholder scan:
  - No TBD/TODO placeholders.
  - Every task has exact file paths and commands.
- Type consistency:
  - Node executable is `depth_nav_avoidance_node`.
  - Navigation input remains `/cmd_vel_nav`.
  - Depth-filtered topic is `/cmd_vel_depth_avoid`.
  - Final execution topic remains `/cmd_vel`.
