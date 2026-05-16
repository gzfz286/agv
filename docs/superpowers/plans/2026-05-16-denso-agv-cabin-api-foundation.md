# Denso AGV Cabin API Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first testable Denso AGV cabin foundation: independent lower-computer project layout checks, V1.4 API domain/state logic, REST API endpoints, and Denso cabin RPC protocol builders.

**Architecture:** Add a new Python ROS2 package `agv_api` for the external V1.4 REST API and in-memory task/cabin state foundation. Keep motion execution behind clear adapters so this plan can return correct API/task/cabin status before firmware drivers and Qt UI are implemented. Extend `agv_mcu_bridge` with Denso-specific RPC builders and event parsers without removing existing safety bridge behavior.

**Tech Stack:** ROS2 ament Python/CMake workspace, Python standard library `http.server` for the first REST API server, `rclpy`, existing `agv_msgs`, pytest source/unit tests, PowerShell for lower-computer SDK layout verification.

---

## Scope

This plan covers the foundation only. It intentionally does not implement UML244R, MD-2865, brushless roller, Qt settings page, or Qt manual page hardware controls. Those need separate plans after IO mapping and driver manuals are converted into exact register/IO tables.

This plan must produce:

- A verified lower-computer directory layout strategy that prevents editing the original real-estate project.
- A new `agv_api` package with V1.4-compatible response shapes and task validation.
- 7 real cabin slots plus virtual disabled slot 8 in API status.
- `targetCabin` / `sourceCabin` validation for 1-7.
- `PICK`, `UNLOAD`, and `MOVE_ONLY` V1.4 task validation.
- `pause`, `resume`, `stop`, task query, vehicle status, fleet status, and cargo reset behavior in the foundation API.
- Denso cabin RPC helper functions in `agv_mcu_bridge`, including XYZ origin status parsing.

---

## File Structure

Create:

- `src/agv_api/package.xml` - ROS2 Python package metadata.
- `src/agv_api/setup.py` - package installation and console entry point.
- `src/agv_api/setup.cfg` - pytest and script install config.
- `src/agv_api/resource/agv_api` - ament resource marker.
- `src/agv_api/agv_api/__init__.py` - package marker.
- `src/agv_api/agv_api/models.py` - V1.4 enums, response helpers, and error helpers.
- `src/agv_api/agv_api/cabin_state.py` - cabin state store with 7 real slots plus disabled virtual slot 8.
- `src/agv_api/agv_api/task_store.py` - task validation, task lifecycle, and result model.
- `src/agv_api/agv_api/http_server.py` - standard-library HTTP router.
- `src/agv_api/agv_api/api_node.py` - ROS2 node wrapping the HTTP server and state stores.
- `src/agv_api/launch/api.launch.py` - launch file for API server.
- `src/agv_api/test/test_models.py` - response and error helper tests.
- `src/agv_api/test/test_cabin_state.py` - cabin state tests.
- `src/agv_api/test/test_task_store.py` - V1.4 task validation tests.
- `src/agv_api/test/test_http_server.py` - endpoint behavior tests without ROS.
- `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py` - Denso cabin RPC line builders and event parsers.
- `src/agv_mcu_bridge/test/test_denso_cabin_protocol.py` - protocol tests.
- `src/agv_mcu_bridge/test/test_lower_denso_layout_source.py` - lower-computer independence/source-layout checks.

Modify:

- `src/agv_bringup/launch/agv_full.launch.py` - include `agv_api` launch by default.
- `README.md` - document the V1.4 API foundation and lower-computer isolation rule.

Do not modify in this plan:

- `src/agv_ui/**`
- `E:\项目\地产机器人\**`
- Lower-computer C firmware source files, except copying the full SDK as described in Task 1 if the implementation session has explicit local disk access.

---

### Task 1: Lower-Computer SDK Isolation Check

**Files:**
- Test: `src/agv_mcu_bridge/test/test_lower_denso_layout_source.py`
- External directory to inspect: `E:\项目\电装项目\下位机`

- [ ] **Step 1: Write the failing layout test**

Create `src/agv_mcu_bridge/test/test_lower_denso_layout_source.py`:

```python
from pathlib import Path


DENSO_LOWER = Path(r"E:\项目\电装项目\下位机")
REAL_ESTATE_LOWER = Path(r"E:\项目\地产机器人\下位机(FreeRTOS)")


def test_denso_lower_project_has_full_sdk_roots():
    assert (DENSO_LOWER / "source").exists()
    assert (DENSO_LOWER / "libapp").exists()
    assert (DENSO_LOWER / "FreeRTOS").exists()
    assert (DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx").exists()


def test_denso_uvprojx_does_not_reference_real_estate_path():
    project = DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx"
    text = project.read_text(encoding="utf-8", errors="ignore")
    assert str(REAL_ESTATE_LOWER) not in text
    assert "地产机器人" not in text


def test_denso_target_paths_resolve_inside_denso_lower_tree():
    project = DENSO_LOWER / "targets" / "AMKN8638" / "AMKN8638.uvprojx"
    text = project.read_text(encoding="utf-8", errors="ignore")
    assert r"..\..\source\protocol.c" in text
    resolved = (project.parent / r"..\..\source\protocol.c").resolve()
    assert str(resolved).startswith(str(DENSO_LOWER.resolve()))
```

- [ ] **Step 2: Run the test to verify it fails before SDK copy**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_layout_source.py -q
```

Expected: FAIL because `E:\项目\电装项目\下位机\source` does not exist yet.

- [ ] **Step 3: Copy the full SDK into the Denso lower-computer directory**

Run these PowerShell commands from any directory. They copy the SDK root contents, preserving the existing `targets\AMKN8638` content by placing it in the correct target location.

```powershell
$src = 'E:\项目\地产机器人\下位机(FreeRTOS)\AMKNxxxx_FreeRTOS_V1.31.01_20251119\AMKNxxxx_FreeRTOS_V1.31.01_20251119'
$dst = 'E:\项目\电装项目\下位机'
$backup = 'E:\项目\电装项目\下位机_existing_targets_backup'

if (!(Test-Path -LiteralPath $src)) { throw "Source SDK not found: $src" }
if (!(Test-Path -LiteralPath $dst)) { throw "Denso lower dir not found: $dst" }

if (Test-Path -LiteralPath (Join-Path $dst 'source')) {
    Write-Host 'Denso lower SDK roots already exist; skipping copy.'
} else {
    if (Test-Path -LiteralPath (Join-Path $dst 'AMKN8638.uvprojx')) {
        New-Item -ItemType Directory -Force -Path (Join-Path $backup 'AMKN8638') | Out-Null
        Copy-Item -LiteralPath (Join-Path $dst '*') -Destination (Join-Path $backup 'AMKN8638') -Recurse -Force
    }
    Copy-Item -LiteralPath (Join-Path $src '*') -Destination $dst -Recurse -Force
    if (Test-Path -LiteralPath (Join-Path $backup 'AMKN8638\AMKN8638.uvprojx')) {
        Copy-Item -LiteralPath (Join-Path $backup 'AMKN8638\*') -Destination (Join-Path $dst 'targets\AMKN8638') -Recurse -Force
    }
}
```

- [ ] **Step 4: Run the layout test again**

Run:

```powershell
python -m pytest src/agv_mcu_bridge/test/test_lower_denso_layout_source.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the test**

Run:

```powershell
git add src/agv_mcu_bridge/test/test_lower_denso_layout_source.py
git commit -m "test: guard denso lower computer isolation"
```

The copied lower-computer SDK may be outside this git repository. Do not add SDK files to the upper-computer git repository.

---

### Task 2: Create `agv_api` Package Skeleton

**Files:**
- Create: `src/agv_api/package.xml`
- Create: `src/agv_api/setup.py`
- Create: `src/agv_api/setup.cfg`
- Create: `src/agv_api/resource/agv_api`
- Create: `src/agv_api/agv_api/__init__.py`
- Create: `src/agv_api/launch/api.launch.py`
- Test: `src/agv_api/test/test_models.py`

- [ ] **Step 1: Write the package import test**

Create `src/agv_api/test/test_models.py`:

```python
from agv_api.models import ok_response, error_response


def test_ok_response_shape_has_v1_4_fields():
    payload = ok_response({"taskId": "TASK_1"}, "任务创建成功", now="2026-04-11T10:30:00Z")
    assert payload == {
        "ok": True,
        "data": {"taskId": "TASK_1"},
        "message": "任务创建成功",
        "timestamp": "2026-04-11T10:30:00Z",
    }


def test_error_response_shape_has_v1_4_fields():
    payload = error_response("AGV_BUSY", "AGV 正在执行其他任务", now="2026-04-11T10:30:00Z")
    assert payload == {
        "ok": False,
        "errorCode": "AGV_BUSY",
        "errorMsg": "AGV 正在执行其他任务",
        "timestamp": "2026-04-11T10:30:00Z",
    }
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
python -m pytest src/agv_api/test/test_models.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'agv_api'`.

- [ ] **Step 3: Create package metadata**

Create `src/agv_api/package.xml`:

```xml
<?xml version="1.0"?>
<package format="3">
  <name>agv_api</name>
  <version>0.1.0</version>
  <description>Denso AGV external REST API compatible with AGV Control System API V1.4.</description>
  <maintainer email="dev@example.com">AGV Team</maintainer>
  <license>Proprietary</license>

  <buildtool_depend>ament_python</buildtool_depend>

  <exec_depend>rclpy</exec_depend>
  <exec_depend>agv_msgs</exec_depend>
  <exec_depend>geometry_msgs</exec_depend>
  <exec_depend>std_srvs</exec_depend>

  <test_depend>ament_pytest</test_depend>

  <export>
    <build_type>ament_python</build_type>
  </export>
</package>
```

Create `src/agv_api/setup.py`:

```python
from glob import glob

from setuptools import setup

package_name = "agv_api"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="AGV Team",
    maintainer_email="dev@example.com",
    description="Denso AGV external REST API compatible with AGV Control System API V1.4.",
    license="Proprietary",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "api_node = agv_api.api_node:main",
        ],
    },
)
```

Create `src/agv_api/setup.cfg`:

```ini
[develop]
script_dir=$base/lib/agv_api
[install]
install_scripts=$base/lib/agv_api
```

Create empty files:

```text
src/agv_api/resource/agv_api
src/agv_api/agv_api/__init__.py
```

Create `src/agv_api/launch/api.launch.py`:

```python
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("host", default_value="0.0.0.0"),
        DeclareLaunchArgument("port", default_value="8080"),
        DeclareLaunchArgument("vehicle_id", default_value="AGV-01"),
        DeclareLaunchArgument("bearer_token", default_value="dev-token"),
        Node(
            package="agv_api",
            executable="api_node",
            name="agv_api",
            output="screen",
            parameters=[{
                "host": LaunchConfiguration("host"),
                "port": LaunchConfiguration("port"),
                "vehicle_id": LaunchConfiguration("vehicle_id"),
                "bearer_token": LaunchConfiguration("bearer_token"),
            }],
        ),
    ])
```

- [ ] **Step 4: Implement response helpers**

Create `src/agv_api/agv_api/models.py`:

```python
from __future__ import annotations

from datetime import datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ok_response(data: dict, message: str = "查询成功", *, now: str | None = None) -> dict:
    return {
        "ok": True,
        "data": data,
        "message": message,
        "timestamp": now or utc_now(),
    }


def error_response(error_code: str, error_msg: str, *, now: str | None = None) -> dict:
    return {
        "ok": False,
        "errorCode": error_code,
        "errorMsg": error_msg,
        "timestamp": now or utc_now(),
    }


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
```

- [ ] **Step 5: Run package tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_models.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit package skeleton**

Run:

```powershell
git add src/agv_api
git commit -m "feat: add denso agv api package"
```

---

### Task 3: Cabin State Store

**Files:**
- Create: `src/agv_api/agv_api/cabin_state.py`
- Test: `src/agv_api/test/test_cabin_state.py`

- [ ] **Step 1: Write failing cabin state tests**

Create `src/agv_api/test/test_cabin_state.py`:

```python
import pytest

from agv_api.cabin_state import CabinStateStore
from agv_api.models import ApiError


def test_status_returns_7_real_cabins_and_disabled_virtual_8():
    store = CabinStateStore()
    cabins = store.to_api_list()
    assert len(cabins) == 8
    assert [c["loc"] for c in cabins] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert cabins[0]["status"] == "EMPTY"
    assert cabins[7] == {
        "loc": 8,
        "status": "EMPTY",
        "rfid": "",
        "code": "",
        "disabled": True,
        "fullSensor": False,
    }


def test_target_cabin_8_is_rejected_as_disabled():
    store = CabinStateStore()
    with pytest.raises(ApiError) as err:
        store.require_pick_target(8)
    assert err.value.status == 400
    assert err.value.code == "CABIN_DISABLED"


def test_pick_and_unload_update_business_binding():
    store = CabinStateStore()
    loc = store.require_pick_target(1)
    store.mark_picked(loc, rfid="RFID-1", code="SAMPLE-1")
    assert store.to_api_list()[0]["status"] == "FULL"
    assert store.find_unload_source(source_cabin=None, rfid="RFID-1") == 1
    record = store.mark_unloaded(1)
    assert record == {"cabinLoc": 1, "rfid": "RFID-1", "code": "SAMPLE-1"}
    assert store.to_api_list()[0]["status"] == "EMPTY"


def test_reset_cargo_state_clears_real_cabins_but_keeps_disabled_8():
    store = CabinStateStore()
    store.mark_picked(2, rfid="RFID-2", code="SAMPLE-2")
    payload = store.reset_cargo_state(operator="zhangsan", reason="manual clear", now="2026-04-11T10:45:00Z")
    assert payload["cargoState"]["loaded"] is False
    assert payload["cargoState"]["loadedCount"] == 0
    assert payload["cargoState"]["lastResetBy"] == "zhangsan"
    assert payload["cabins"][1]["status"] == "EMPTY"
    assert payload["cabins"][7]["disabled"] is True
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_cabin_state.py -q
```

Expected: FAIL because `agv_api.cabin_state` does not exist.

- [ ] **Step 3: Implement cabin state store**

Create `src/agv_api/agv_api/cabin_state.py`:

```python
from __future__ import annotations

from dataclasses import dataclass

from .models import ApiError, utc_now


@dataclass
class CabinRecord:
    loc: int
    status: str = "EMPTY"
    rfid: str = ""
    code: str = ""
    disabled: bool = False
    full_sensor: bool = False

    def to_api(self) -> dict:
        return {
            "loc": self.loc,
            "status": self.status,
            "rfid": self.rfid,
            "code": self.code,
            "disabled": self.disabled,
            "fullSensor": self.full_sensor,
        }


class CabinStateStore:
    def __init__(self):
        self._cabins = {loc: CabinRecord(loc=loc) for loc in range(1, 8)}
        self._last_reset_at: str | None = None
        self._last_reset_by: str | None = None

    def to_api_list(self) -> list[dict]:
        real = [self._cabins[loc].to_api() for loc in range(1, 8)]
        real.append({
            "loc": 8,
            "status": "EMPTY",
            "rfid": "",
            "code": "",
            "disabled": True,
            "fullSensor": False,
        })
        return real

    def cargo_state(self) -> dict:
        loaded_count = sum(1 for cabin in self._cabins.values() if cabin.status == "FULL")
        return {
            "loaded": loaded_count > 0,
            "loadedCount": loaded_count,
            "lastResetAt": self._last_reset_at,
            "lastResetBy": self._last_reset_by,
        }

    def require_pick_target(self, target_cabin: int | None) -> int:
        if target_cabin is None:
            for loc, cabin in self._cabins.items():
                if not cabin.disabled and cabin.status == "EMPTY" and not cabin.full_sensor:
                    return loc
            raise ApiError(400, "CABIN_FULL", "无可用库位")
        if target_cabin == 8:
            raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
        if target_cabin not in self._cabins:
            raise ApiError(400, "INVALID_PARAM", "targetCabin must be 1-7")
        cabin = self._cabins[target_cabin]
        if cabin.disabled:
            raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
        if cabin.status == "FULL" or cabin.full_sensor:
            raise ApiError(400, "CABIN_FULL", "库位已满")
        return target_cabin

    def mark_picked(self, loc: int, *, rfid: str = "", code: str = "") -> None:
        cabin = self._cabins[loc]
        cabin.status = "FULL"
        cabin.rfid = rfid
        cabin.code = code
        cabin.full_sensor = True

    def find_unload_source(self, *, source_cabin: int | None, rfid: str | None) -> int:
        if source_cabin is not None:
            if source_cabin == 8:
                raise ApiError(400, "CABIN_DISABLED", "库位已禁用")
            if source_cabin not in self._cabins:
                raise ApiError(400, "INVALID_PARAM", "sourceCabin must be 1-7")
            if self._cabins[source_cabin].status != "FULL":
                raise ApiError(400, "CABIN_EMPTY", "库位为空")
            return source_cabin
        matches = [loc for loc, cabin in self._cabins.items() if cabin.rfid == (rfid or "")]
        if not matches:
            raise ApiError(400, "NO_SAMPLE", "未找到对应 RFID 的样品")
        if len(matches) > 1:
            raise ApiError(400, "RFID_DUPLICATE", "RFID 在多个库位中存在")
        return matches[0]

    def mark_unloaded(self, loc: int) -> dict:
        cabin = self._cabins[loc]
        if cabin.status != "FULL":
            raise ApiError(400, "CABIN_EMPTY", "库位为空")
        record = {"cabinLoc": loc, "rfid": cabin.rfid, "code": cabin.code}
        cabin.status = "EMPTY"
        cabin.rfid = ""
        cabin.code = ""
        cabin.full_sensor = False
        return record

    def reset_cargo_state(self, *, operator: str = "", reason: str = "", now: str | None = None) -> dict:
        for cabin in self._cabins.values():
            cabin.status = "EMPTY"
            cabin.rfid = ""
            cabin.code = ""
            cabin.full_sensor = False
        self._last_reset_at = now or utc_now()
        self._last_reset_by = operator or None
        return {
            "vehicleId": "",
            "cabins": self.to_api_list(),
            "cargoState": self.cargo_state(),
        }
```

- [ ] **Step 4: Run tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_cabin_state.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit cabin state store**

Run:

```powershell
git add src/agv_api/agv_api/cabin_state.py src/agv_api/test/test_cabin_state.py
git commit -m "feat: add denso cabin state store"
```

---

### Task 4: V1.4 Task Store and Validation

**Files:**
- Create: `src/agv_api/agv_api/task_store.py`
- Test: `src/agv_api/test/test_task_store.py`

- [ ] **Step 1: Write failing task validation tests**

Create `src/agv_api/test/test_task_store.py`:

```python
import pytest

from agv_api.cabin_state import CabinStateStore
from agv_api.models import ApiError
from agv_api.task_store import TaskStore


def _store():
    return TaskStore(vehicle_id="AGV-01", cabins=CabinStateStore())


def test_sample_in_accepts_move_then_single_pick():
    store = _store()
    task = store.create_task({
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "priority": "NORMAL",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001", "layer": "UPPER"}},
            {"id": "S2", "type": "PICK", "params": {"pointId": "DP001", "targetCabin": 1}},
        ],
    }, now="2026-04-11T10:30:00Z")
    assert task["taskId"].startswith("TASK_")
    detail = store.get_task(task["taskId"])
    assert detail["status"] == "IDLE"
    assert detail["steps"][1] == {"id": "S2", "type": "PICK", "status": "IDLE"}


def test_busy_rejects_second_unfinished_task():
    store = _store()
    store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
        {"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}
    ]})
    with pytest.raises(ApiError) as err:
        store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP006"}}
        ]})
    assert err.value.code == "AGV_BUSY"


def test_rejects_pick_and_unload_in_same_task():
    store = _store()
    with pytest.raises(ApiError) as err:
        store.create_task({"vehicleId": "AGV-01", "missionType": "SAMPLE_IN", "steps": [
            {"id": "S1", "type": "PICK", "params": {"pointId": "DP001"}},
            {"id": "S2", "type": "UNLOAD", "params": {"pointId": "DP003", "rfid": "R1"}},
        ]})
    assert err.value.code == "INVALID_STEP"


def test_pause_resume_stop_state_transitions():
    store = _store()
    created = store.create_task({"vehicleId": "AGV-01", "missionType": "MOVE_ONLY", "steps": [
        {"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}
    ]})
    task_id = created["taskId"]
    store.start_task(task_id, now="2026-04-11T10:31:00Z")
    assert store.pause(task_id)["status"] == "PAUSED"
    assert store.resume(task_id)["status"] == "RUNNING"
    assert store.stop(task_id, reason="用户手动取消")["status"] == "CANCELLED"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_task_store.py -q
```

Expected: FAIL because `agv_api.task_store` does not exist.

- [ ] **Step 3: Implement task store**

Create `src/agv_api/agv_api/task_store.py`:

```python
from __future__ import annotations

from copy import deepcopy

from .cabin_state import CabinStateStore
from .models import ApiError, utc_now


FINISHED = {"DONE", "CANCELLED", "ERROR"}


class TaskStore:
    def __init__(self, *, vehicle_id: str, cabins: CabinStateStore):
        self.vehicle_id = vehicle_id
        self.cabins = cabins
        self._seq = 2000
        self._tasks: dict[str, dict] = {}

    def create_task(self, payload: dict, *, now: str | None = None) -> dict:
        if payload.get("vehicleId") != self.vehicle_id:
            raise ApiError(404, "VEHICLE_NOT_FOUND", "车辆不存在")
        if self.current_task() is not None:
            raise ApiError(400, "AGV_BUSY", "该车已有未结束任务")
        mission_type = str(payload.get("missionType", ""))
        steps = payload.get("steps")
        if not isinstance(steps, list) or not steps:
            raise ApiError(400, "INVALID_STEP", "steps must be a non-empty array")
        self._validate_steps(mission_type, steps)

        self._seq += 1
        task_id = f"TASK_{self._seq}"
        task = {
            "taskId": task_id,
            "vehicleId": self.vehicle_id,
            "missionType": mission_type,
            "priority": payload.get("priority", "NORMAL"),
            "status": "IDLE",
            "progress": 0,
            "currentStepId": None,
            "steps": [
                {"id": str(step.get("id", f"S{idx + 1}")), "type": step["type"], "status": "IDLE", "params": dict(step.get("params", {}))}
                for idx, step in enumerate(steps)
            ],
            "result": None,
            "createdAt": now or utc_now(),
            "startedAt": None,
            "completedAt": None,
            "errorCode": "",
            "errorMsg": "",
        }
        self._tasks[task_id] = task
        return {"taskId": task_id, "vehicleId": self.vehicle_id, "estimatedTime": 120, "stepCount": len(steps)}

    def _validate_steps(self, mission_type: str, steps: list[dict]) -> None:
        step_types = [str(step.get("type", "")) for step in steps]
        if any(t not in {"MOVE", "PICK", "UNLOAD"} for t in step_types):
            raise ApiError(400, "INVALID_STEP", "步骤类型错误")
        if step_types.count("PICK") > 1 or step_types.count("UNLOAD") > 1:
            raise ApiError(400, "INVALID_STEP", "单次任务仅允许一个 PICK 或 UNLOAD")
        if "PICK" in step_types and "UNLOAD" in step_types:
            raise ApiError(400, "INVALID_STEP", "同一任务不得同时出现 PICK 与 UNLOAD")
        if mission_type == "SAMPLE_IN":
            if any(t not in {"MOVE", "PICK"} for t in step_types) or "PICK" not in step_types:
                raise ApiError(400, "INVALID_STEP", "SAMPLE_IN requires MOVE/PICK")
        elif mission_type == "SAMPLE_OUT":
            if any(t not in {"MOVE", "UNLOAD"} for t in step_types) or "UNLOAD" not in step_types:
                raise ApiError(400, "INVALID_STEP", "SAMPLE_OUT requires MOVE/UNLOAD")
        elif mission_type == "MOVE_ONLY":
            if any(t != "MOVE" for t in step_types):
                raise ApiError(400, "INVALID_STEP", "MOVE_ONLY only allows MOVE")
        else:
            raise ApiError(400, "INVALID_PARAM", "missionType is invalid")
        for step in steps:
            params = step.get("params", {})
            if step.get("type") == "MOVE" and not params.get("pointId"):
                raise ApiError(400, "BAD_POINT", "MOVE pointId is required")
            if step.get("type") == "PICK":
                target = params.get("targetCabin")
                self.cabins.require_pick_target(int(target) if target is not None else None)
            if step.get("type") == "UNLOAD":
                source = params.get("sourceCabin")
                rfid = params.get("rfid")
                if source is None and not rfid:
                    raise ApiError(400, "INVALID_PARAM", "UNLOAD requires rfid or sourceCabin")

    def current_task(self) -> dict | None:
        for task in self._tasks.values():
            if task["status"] not in FINISHED:
                return task
        return None

    def get_task(self, task_id: str) -> dict:
        if task_id not in self._tasks:
            raise ApiError(404, "TASK_NOT_FOUND", "任务不存在")
        task = deepcopy(self._tasks[task_id])
        for step in task["steps"]:
            step.pop("params", None)
        return task

    def start_task(self, task_id: str, *, now: str | None = None) -> None:
        task = self._raw_task(task_id)
        if task["status"] != "IDLE":
            raise ApiError(400, "INVALID_STATE", "任务状态不允许开始")
        task["status"] = "RUNNING"
        task["startedAt"] = now or utc_now()
        task["currentStepId"] = task["steps"][0]["id"]
        task["steps"][0]["status"] = "RUNNING"

    def pause(self, task_id: str) -> dict:
        task = self._raw_task(task_id)
        if task["status"] != "RUNNING":
            raise ApiError(400, "INVALID_STATE", "任务状态不允许暂停")
        task["status"] = "PAUSED"
        return {"taskId": task_id, "status": "PAUSED"}

    def resume(self, task_id: str) -> dict:
        task = self._raw_task(task_id)
        if task["status"] != "PAUSED":
            raise ApiError(400, "INVALID_STATE", "任务状态不允许恢复")
        task["status"] = "RUNNING"
        return {"taskId": task_id, "status": "RUNNING"}

    def stop(self, task_id: str, *, reason: str = "") -> dict:
        task = self._raw_task(task_id)
        if task["status"] in FINISHED:
            raise ApiError(400, "INVALID_STATE", "任务状态不允许停止")
        task["status"] = "CANCELLED"
        task["completedAt"] = utc_now()
        for step in task["steps"]:
            if step["status"] == "IDLE":
                step["status"] = "SKIPPED"
        task["currentStepId"] = None
        return {"taskId": task_id, "status": "CANCELLED"}

    def vehicle_current_task_api(self) -> dict | None:
        task = self.current_task()
        if task is None:
            return None
        return {
            "taskId": task["taskId"],
            "missionType": task["missionType"],
            "status": task["status"],
            "progress": task["progress"],
            "currentStepId": task["currentStepId"],
        }

    def _raw_task(self, task_id: str) -> dict:
        if task_id not in self._tasks:
            raise ApiError(404, "TASK_NOT_FOUND", "任务不存在")
        return self._tasks[task_id]
```

- [ ] **Step 4: Run task store tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_task_store.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit task store**

Run:

```powershell
git add src/agv_api/agv_api/task_store.py src/agv_api/test/test_task_store.py
git commit -m "feat: add v1.4 task store"
```

---

### Task 5: REST HTTP Server

**Files:**
- Create: `src/agv_api/agv_api/http_server.py`
- Test: `src/agv_api/test/test_http_server.py`

- [ ] **Step 1: Write endpoint tests**

Create `src/agv_api/test/test_http_server.py`:

```python
from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, dispatch
from agv_api.task_store import TaskStore


def _ctx():
    cabins = CabinStateStore()
    return ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore(vehicle_id="AGV-01", cabins=cabins),
    )


def test_fleet_status_contains_disabled_virtual_cabin_8():
    status, payload = dispatch("GET", "/api/v1/agv/fleet/status", {}, None, _ctx())
    assert status == 200
    vehicle = payload["data"]["vehicles"][0]
    assert vehicle["cabins"][7]["loc"] == 8
    assert vehicle["cabins"][7]["disabled"] is True
    assert vehicle["pickupReadiness"]["details"]["xyzHomed"] is False


def test_create_task_endpoint_returns_task_id():
    ctx = _ctx()
    body = {
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "DP001"}},
            {"id": "S2", "type": "PICK", "params": {"pointId": "DP001", "targetCabin": 1}},
        ],
    }
    status, payload = dispatch("POST", "/api/v1/agv/tasks", {}, body, ctx)
    assert status == 200
    assert payload["ok"] is True
    assert payload["data"]["stepCount"] == 2
    task_id = payload["data"]["taskId"]
    status, query = dispatch("GET", f"/api/v1/agv/tasks/{task_id}", {}, None, ctx)
    assert query["data"]["taskId"] == task_id


def test_stop_endpoint_cancels_running_task():
    ctx = _ctx()
    created = ctx.tasks.create_task({
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "steps": [{"id": "S1", "type": "MOVE", "params": {"pointId": "DP005"}}],
    })
    ctx.tasks.start_task(created["taskId"])
    status, payload = dispatch("POST", "/api/v1/agv/task/stop", {}, {
        "taskId": created["taskId"], "vehicleId": "AGV-01", "reason": "manual"
    }, ctx)
    assert status == 200
    assert payload["data"]["status"] == "CANCELLED"
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_http_server.py -q
```

Expected: FAIL because `agv_api.http_server` does not exist.

- [ ] **Step 3: Implement dispatch and HTTP server**

Create `src/agv_api/agv_api/http_server.py`:

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlparse

from .cabin_state import CabinStateStore
from .models import ApiError, error_response, ok_response
from .task_store import TaskStore


@dataclass
class ApiContext:
    vehicle_id: str
    map_id: str
    cabins: CabinStateStore
    tasks: TaskStore
    bearer_token: str = "dev-token"
    position: dict | None = None
    battery: float = 0.0
    alarm: bool = False
    error_code: str = ""
    error_msg: str = ""
    xyz_homed: bool = False
    origin_switch_ok: bool = False
    laser_ready: bool = False
    door_open: bool = False
    tray_in_position: bool = False


def vehicle_status(ctx: ApiContext) -> dict:
    readiness = {
        "ready": bool(ctx.door_open and ctx.tray_in_position and ctx.xyz_homed and ctx.origin_switch_ok and ctx.laser_ready),
        "details": {
            "doorOpen": ctx.door_open,
            "trayInPosition": ctx.tray_in_position,
            "xyzHomed": ctx.xyz_homed,
            "originSwitchOk": ctx.origin_switch_ok,
            "laserReady": ctx.laser_ready,
        },
    }
    return {
        "vehicleId": ctx.vehicle_id,
        "position": ctx.position or {"x": 0.0, "y": 0.0, "angle": 0.0},
        "cabins": ctx.cabins.to_api_list(),
        "vehicle": {
            "state": "RUNNING" if ctx.tasks.current_task() else "IDLE",
            "battery": ctx.battery,
            "alarm": ctx.alarm,
            "errorCode": ctx.error_code,
            "errorMsg": ctx.error_msg,
        },
        "pickupReadiness": readiness,
        "cargoState": ctx.cabins.cargo_state(),
        "currentTask": ctx.tasks.vehicle_current_task_api(),
    }


def dispatch(method: str, path: str, headers: dict, body: dict | None, ctx: ApiContext) -> tuple[int, dict]:
    try:
        return _dispatch(method, path, body or {}, ctx)
    except ApiError as exc:
        return exc.status, error_response(exc.code, exc.message)


def _dispatch(method: str, path: str, body: dict, ctx: ApiContext) -> tuple[int, dict]:
    if method == "GET" and path == "/api/v1/agv/map":
        return 200, ok_response({"mapId": ctx.map_id, "name": ctx.map_id, "coordinateSystem": "meter", "version": "dev", "assets": {}})
    if method == "GET" and path == "/api/v1/agv/map/geometry":
        return 200, ok_response({"mapId": ctx.map_id, "points": [], "edges": []})
    if method == "GET" and path == "/api/v1/agv/map/dock-points":
        return 200, ok_response({"total": 0, "page": 1, "pageSize": 20, "items": []})
    if method == "GET" and path == "/api/v1/agv/fleet/status":
        return 200, ok_response({"mapId": ctx.map_id, "vehicles": [vehicle_status(ctx)]})
    if method == "GET" and path == f"/api/v1/agv/vehicles/{ctx.vehicle_id}/status":
        return 200, ok_response(vehicle_status(ctx))
    if method == "POST" and path == "/api/v1/agv/tasks":
        return 200, ok_response(ctx.tasks.create_task(body), "任务创建成功")
    if method == "POST" and path == "/api/v1/agv/task/pause":
        return 200, ok_response(ctx.tasks.pause(str(body.get("taskId", ""))), "任务已暂停")
    if method == "POST" and path == "/api/v1/agv/task/resume":
        return 200, ok_response(ctx.tasks.resume(str(body.get("taskId", ""))), "任务已恢复")
    if method == "POST" and path == "/api/v1/agv/task/stop":
        return 200, ok_response(ctx.tasks.stop(str(body.get("taskId", "")), reason=str(body.get("reason", ""))), "任务已停止")
    if method == "POST" and path == f"/api/v1/agv/vehicles/{ctx.vehicle_id}/reset-cargo-state":
        if ctx.tasks.current_task() is not None:
            raise ApiError(400, "TASK_IN_PROGRESS", "车辆正在执行任务，无法重置")
        data = ctx.cabins.reset_cargo_state(operator=str(body.get("operator", "")), reason=str(body.get("reason", "")))
        data["vehicleId"] = ctx.vehicle_id
        return 200, ok_response(data, "车辆载货状态已重置")
    prefix = "/api/v1/agv/tasks/"
    if method == "GET" and path.startswith(prefix):
        return 200, ok_response(ctx.tasks.get_task(path[len(prefix):]))
    raise ApiError(404, "NOT_FOUND", "资源不存在")


class ApiHttpServer:
    def __init__(self, host: str, port: int, ctx: ApiContext):
        self._ctx = ctx
        context = ctx

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self._handle("GET")

            def do_POST(self):
                self._handle("POST")

            def _handle(self, method: str):
                path = urlparse(self.path).path
                if context.bearer_token:
                    auth = self.headers.get("Authorization", "")
                    if auth != f"Bearer {context.bearer_token}":
                        self._send(401, error_response("AUTH_FAILED", "认证失败"))
                        return
                body = {}
                if method == "POST":
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length) if length > 0 else b"{}"
                    body = json.loads(raw.decode("utf-8") or "{}")
                status, payload = dispatch(method, path, dict(self.headers), body, context)
                self._send(status, payload)

            def _send(self, status: int, payload: dict):
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, fmt, *args):
                return

        self._server = ThreadingHTTPServer((host, port), Handler)
        self._thread = Thread(target=self._server.serve_forever, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)
```

- [ ] **Step 4: Run endpoint tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test/test_http_server.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit HTTP server**

Run:

```powershell
git add src/agv_api/agv_api/http_server.py src/agv_api/test/test_http_server.py
git commit -m "feat: add v1.4 rest api foundation"
```

---

### Task 6: ROS2 API Node and Bringup

**Files:**
- Create: `src/agv_api/agv_api/api_node.py`
- Modify: `src/agv_bringup/launch/agv_full.launch.py`
- Test: `src/agv_api/test/test_api_node_source.py`

- [ ] **Step 1: Write source test for node and launch inclusion**

Create `src/agv_api/test/test_api_node_source.py`:

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_api_node_declares_http_parameters_and_starts_server():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert 'declare_parameter("host", "0.0.0.0")' in text
    assert 'declare_parameter("port", 8080)' in text
    assert "ApiHttpServer" in text
    assert "self._server.start()" in text


def test_bringup_includes_agv_api_launch():
    text = (ROOT / "src/agv_bringup/launch/agv_full.launch.py").read_text(encoding="utf-8")
    assert "FindPackageShare('agv_api')" in text
    assert "'api.launch.py'" in text
```

- [ ] **Step 2: Run test to verify failure**

Run:

```powershell
python -m pytest src/agv_api/test/test_api_node_source.py -q
```

Expected: FAIL because `api_node.py` does not exist and bringup does not include `agv_api`.

- [ ] **Step 3: Implement API node**

Create `src/agv_api/agv_api/api_node.py`:

```python
from __future__ import annotations

import rclpy
from geometry_msgs.msg import Pose2D
from rclpy.node import Node

from .cabin_state import CabinStateStore
from .http_server import ApiContext, ApiHttpServer
from .task_store import TaskStore


class AgvApiNode(Node):
    def __init__(self):
        super().__init__("agv_api")
        self.declare_parameter("host", "0.0.0.0")
        self.declare_parameter("port", 8080)
        self.declare_parameter("vehicle_id", "AGV-01")
        self.declare_parameter("map_id", "MAP_A")
        self.declare_parameter("bearer_token", "dev-token")

        cabins = CabinStateStore()
        vehicle_id = str(self.get_parameter("vehicle_id").value)
        self._ctx = ApiContext(
            vehicle_id=vehicle_id,
            map_id=str(self.get_parameter("map_id").value),
            cabins=cabins,
            tasks=TaskStore(vehicle_id=vehicle_id, cabins=cabins),
            bearer_token=str(self.get_parameter("bearer_token").value),
        )

        self._pose_sub = self.create_subscription(Pose2D, "robot_pose", self._on_pose, 10)

        host = str(self.get_parameter("host").value)
        port = int(self.get_parameter("port").value)
        self._server = ApiHttpServer(host, port, self._ctx)
        self._server.start()
        self.get_logger().info(f"AGV API listening on {host}:{port}")

    def _on_pose(self, msg: Pose2D) -> None:
        self._ctx.position = {
            "x": float(msg.x),
            "y": float(msg.y),
            "angle": float(msg.theta),
        }

    def destroy_node(self):
        self._server.stop()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = AgvApiNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
```

- [ ] **Step 4: Include API launch in bringup**

Modify `src/agv_bringup/launch/agv_full.launch.py`.

Add this block near the always-on task manager include:

```python
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_api'), 'launch', 'api.launch.py']))
        ),
```

- [ ] **Step 5: Run source test**

Run:

```powershell
python -m pytest src/agv_api/test/test_api_node_source.py -q
```

Expected: PASS.

- [ ] **Step 6: Run all API package tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;$env:PYTHONPATH"
python -m pytest src/agv_api/test -q
```

Expected: PASS.

- [ ] **Step 7: Commit API node and bringup**

Run:

```powershell
git add src/agv_api/agv_api/api_node.py src/agv_api/test/test_api_node_source.py src/agv_bringup/launch/agv_full.launch.py
git commit -m "feat: launch v1.4 agv api server"
```

---

### Task 7: Denso Cabin RPC Protocol Builders

**Files:**
- Create: `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py`
- Test: `src/agv_mcu_bridge/test/test_denso_cabin_protocol.py`

- [ ] **Step 1: Write failing protocol tests**

Create `src/agv_mcu_bridge/test/test_denso_cabin_protocol.py`:

```python
import json

from agv_mcu_bridge.denso_cabin_protocol import (
    build_door_rpc,
    build_sensor_rpc,
    build_slot_rpc,
    build_xyz_rpc,
    try_parse_xyz_home_event,
)


def _line_dict(line: bytes) -> dict:
    return json.loads(line.decode("ascii"))


def test_builds_door_slot_xyz_and_sensor_rpc_lines():
    assert _line_dict(build_door_rpc("open", door_id=1)) == {
        "cmd": "rpc", "device": "door", "op": "open", "id": 1
    }
    assert _line_dict(build_slot_rpc("roll_in", slot=3, speed=1200)) == {
        "cmd": "rpc", "device": "slot", "op": "roll_in", "id": 3, "speed": 1200
    }
    assert _line_dict(build_xyz_rpc("move_slot", slot=5)) == {
        "cmd": "rpc", "device": "xyz", "op": "move_slot", "slot": 5
    }
    assert _line_dict(build_sensor_rpc("laser_status")) == {
        "cmd": "rpc", "device": "sensor", "op": "laser_status"
    }


def test_parses_xyz_home_origin_switch_event():
    event = try_parse_xyz_home_event({
        "type": "event",
        "device": "xyz",
        "event": "home",
        "ok": 1,
        "x": True,
        "y": True,
        "z1": True,
        "z2": False,
    })
    assert event is not None
    assert event.ok is True
    assert event.z2_home is False
    assert event.origin_switch_ok is False
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```powershell
$env:PYTHONPATH="src\agv_mcu_bridge;$env:PYTHONPATH"
python -m pytest src/agv_mcu_bridge/test/test_denso_cabin_protocol.py -q
```

Expected: FAIL because `agv_mcu_bridge.denso_cabin_protocol` does not exist.

- [ ] **Step 3: Implement protocol module**

Create `src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
import json


def _json_line(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def _rpc(device: str, op: str, **params) -> bytes:
    payload = {"cmd": "rpc", "device": device, "op": op}
    for key, value in params.items():
        if value is not None:
            payload[key] = value
    return _json_line(payload)


def build_door_rpc(op: str, *, door_id: int | None = None) -> bytes:
    return _rpc("door", op, id=door_id)


def build_slot_rpc(op: str, *, slot: int | None = None, speed: int | None = None) -> bytes:
    return _rpc("slot", op, id=slot, speed=speed)


def build_xyz_rpc(op: str, *, slot: int | None = None, x: int | None = None, y: int | None = None, z: int | None = None) -> bytes:
    return _rpc("xyz", op, slot=slot, x=x, y=y, z=z)


def build_sensor_rpc(op: str, **params) -> bytes:
    return _rpc("sensor", op, **params)


@dataclass(frozen=True)
class XyzHomeEvent:
    ok: bool
    x_home: bool
    y_home: bool
    z1_home: bool
    z2_home: bool

    @property
    def origin_switch_ok(self) -> bool:
        return self.ok and self.x_home and self.y_home and self.z1_home and self.z2_home


def try_parse_xyz_home_event(payload: dict) -> XyzHomeEvent | None:
    if payload.get("type") != "event":
        return None
    if payload.get("device") != "xyz" or payload.get("event") != "home":
        return None
    return XyzHomeEvent(
        ok=bool(payload.get("ok", False)),
        x_home=bool(payload.get("x", payload.get("x_home", False))),
        y_home=bool(payload.get("y", payload.get("y_home", False))),
        z1_home=bool(payload.get("z1", payload.get("z1_home", False))),
        z2_home=bool(payload.get("z2", payload.get("z2_home", False))),
    )
```

- [ ] **Step 4: Run protocol tests**

Run:

```powershell
$env:PYTHONPATH="src\agv_mcu_bridge;$env:PYTHONPATH"
python -m pytest src/agv_mcu_bridge/test/test_denso_cabin_protocol.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit protocol module**

Run:

```powershell
git add src/agv_mcu_bridge/agv_mcu_bridge/denso_cabin_protocol.py src/agv_mcu_bridge/test/test_denso_cabin_protocol.py
git commit -m "feat: add denso cabin rpc protocol"
```

---

### Task 8: Documentation and Workspace Verification

**Files:**
- Modify: `README.md`
- Test: `src/agv_api/test/test_readme_api_source.py`

- [ ] **Step 1: Write README source test**

Create `src/agv_api/test/test_readme_api_source.py`:

```python
from pathlib import Path


def test_readme_documents_v1_4_api_and_denso_lower_isolation():
    root = Path(__file__).resolve().parents[3]
    text = (root / "README.md").read_text(encoding="utf-8")
    assert "AGV 控制系统 API V1.4" in text
    assert "/api/v1/agv/tasks" in text
    assert "E:\\项目\\电装项目\\下位机" in text
    assert "不要修改原地产项目" in text
```

- [ ] **Step 2: Run test to verify failure**

Run:

```powershell
python -m pytest src/agv_api/test/test_readme_api_source.py -q
```

Expected: FAIL until README is updated.

- [ ] **Step 3: Update README**

Append this section to `README.md`:

```markdown
## 电装 AGV 取放样项目

电装项目对外兼容 `AGV 控制系统 API V1.4`。调度系统通过 `/api/v1/agv/tasks` 下发 `MOVE`、`PICK`、`UNLOAD` 步骤式任务；调度系统不直接调用箱体 `door/slot/xyz` 底层动作。

电装项目实际箱体为 7 个真实仓位。对外状态接口为了兼容 V1.4 的 `cabins[]` 结构，返回 1-7 真实仓位和第 8 个虚拟禁用仓。`targetCabin` 与 `sourceCabin` 只接受 1-7。

下位机必须在 `E:\项目\电装项目\下位机` 内独立修改。不要修改原地产项目：

- `E:\项目\地产机器人\上位机(第二版)`
- `E:\项目\地产机器人\下位机(FreeRTOS)\...`
```

- [ ] **Step 4: Run README test**

Run:

```powershell
python -m pytest src/agv_api/test/test_readme_api_source.py -q
```

Expected: PASS.

- [ ] **Step 5: Run foundation test suite**

Run:

```powershell
$env:PYTHONPATH="src\agv_api;src\agv_mcu_bridge;$env:PYTHONPATH"
python -m pytest src/agv_api/test src/agv_mcu_bridge/test/test_denso_cabin_protocol.py src/agv_mcu_bridge/test/test_lower_denso_layout_source.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit documentation**

Run:

```powershell
git add README.md src/agv_api/test/test_readme_api_source.py
git commit -m "docs: document denso v1.4 api foundation"
```

---

## Final Verification

Run all tests touched by this plan:

```powershell
$env:PYTHONPATH="src\agv_api;src\agv_mcu_bridge;$env:PYTHONPATH"
python -m pytest src/agv_api/test src/agv_mcu_bridge/test/test_denso_cabin_protocol.py src/agv_mcu_bridge/test/test_lower_denso_layout_source.py -q
```

Expected: all tests PASS.

Run a package build when ROS2 environment is sourced:

```powershell
colcon build --packages-select agv_api agv_mcu_bridge agv_bringup --symlink-install
```

Expected: build completes successfully.

Manual API smoke test after launching:

```powershell
ros2 launch agv_api api.launch.py bearer_token:=dev-token port:=8080
```

In another terminal:

```powershell
$headers = @{ Authorization = 'Bearer dev-token' }
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8080/api/v1/agv/fleet/status' -Headers $headers
```

Expected: response has `ok = true`, one `vehicles[]` entry, and `cabins[7].loc = 8` with `disabled = true`.

---

## Follow-Up Plans

After this foundation is complete and verified, create separate implementation plans for:

1. Lower-computer Denso firmware drivers: UML244R door, MD-2865 XYZ, brushless rollers, laser, fullSensor, XYZ origin switches, W25Q config.
2. Qt settings and manual UI: 7-slot cabin testing, XYZ homing/status, motor configuration, laser thresholds.
3. Full sequence execution: `PICK` and `UNLOAD` mapped to real navigation, cabin sequence manager, mcu RPC calls, recovery and resume behavior.

