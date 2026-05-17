import sys
import types
from types import SimpleNamespace

from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, vehicle_status
from agv_api.task_store import TaskStore


def _install_ros_fakes(monkeypatch):
    rclpy = types.ModuleType("rclpy")
    rclpy.init = lambda *args, **kwargs: None
    rclpy.spin = lambda *args, **kwargs: None
    rclpy.shutdown = lambda *args, **kwargs: None

    rclpy_node = types.ModuleType("rclpy.node")

    class Node:
        pass

    rclpy_node.Node = Node

    geometry_msgs = types.ModuleType("geometry_msgs")
    geometry_msgs_msg = types.ModuleType("geometry_msgs.msg")
    geometry_msgs_msg.Pose2D = type("Pose2D", (), {})

    agv_msgs = types.ModuleType("agv_msgs")
    agv_msgs_msg = types.ModuleType("agv_msgs.msg")
    agv_msgs_msg.DensoCabinState = type("DensoCabinState", (), {})

    monkeypatch.setitem(sys.modules, "rclpy", rclpy)
    monkeypatch.setitem(sys.modules, "rclpy.node", rclpy_node)
    monkeypatch.setitem(sys.modules, "geometry_msgs", geometry_msgs)
    monkeypatch.setitem(sys.modules, "geometry_msgs.msg", geometry_msgs_msg)
    monkeypatch.setitem(sys.modules, "agv_msgs", agv_msgs)
    monkeypatch.setitem(sys.modules, "agv_msgs.msg", agv_msgs_msg)


def _api_context(error_code="", error_msg=""):
    cabins = CabinStateStore()
    return ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore("AGV-01", cabins),
        error_code=error_code,
        error_msg=error_msg,
    )


def _denso_msg(tof_mm=1, fault=False, active_slot=1, origin_switch_ok=True):
    return SimpleNamespace(
        tof_mm=tof_mm,
        fault=fault,
        active_slot=active_slot,
        origin_switch_ok=origin_switch_ok,
    )


def _import_api_node(monkeypatch):
    _install_ros_fakes(monkeypatch)
    from agv_api import api_node
    return api_node


def test_vehicle_status_reports_denso_pickup_readiness_details():
    cabins = CabinStateStore()
    ctx = ApiContext(
        vehicle_id="AGV-01",
        map_id="MAP_A",
        cabins=cabins,
        tasks=TaskStore("AGV-01", cabins),
        xyz_homed=True,
        origin_switch_ok=True,
        laser_ready=True,
        door_open=True,
        tray_in_position=True,
    )
    status = vehicle_status(ctx)
    assert status["pickupReadiness"]["ready"] is True
    assert status["pickupReadiness"]["details"]["originSwitchOk"] is True


def test_cabin_store_can_update_full_sensor_from_tof_sequence():
    cabins = CabinStateStore()
    cabins.mark_picked(3, rfid="R1", code="C1")
    api = cabins.to_api_list()
    assert api[2]["loc"] == 3
    assert api[2]["status"] == "FULL"
    assert api[2]["fullSensor"] is True


def test_api_node_subscribes_to_denso_cabin_state_source():
    from pathlib import Path
    text = Path("src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert "DensoCabinState" in text
    assert "denso_cabin_state" in text
    assert "_on_denso_cabin_state" in text


def test_apply_denso_cabin_state_maps_tof_to_laser_ready(monkeypatch):
    api_node = _import_api_node(monkeypatch)
    ctx = _api_context()

    api_node.apply_denso_cabin_state(ctx, _denso_msg(tof_mm=0, fault=False))
    assert ctx.laser_ready is False

    api_node.apply_denso_cabin_state(ctx, _denso_msg(tof_mm=100, fault=False))
    assert ctx.laser_ready is True


def test_apply_denso_cabin_state_maps_fault_to_error(monkeypatch):
    api_node = _import_api_node(monkeypatch)
    ctx = _api_context()

    api_node.apply_denso_cabin_state(ctx, _denso_msg(tof_mm=100, fault=True))

    assert ctx.laser_ready is False
    assert ctx.error_code == api_node.DENSO_CABIN_FAULT
    assert ctx.error_msg == "Denso cabin fault"


def test_apply_denso_cabin_state_maps_active_slot_to_tray_position(monkeypatch):
    api_node = _import_api_node(monkeypatch)
    ctx = _api_context()

    api_node.apply_denso_cabin_state(ctx, _denso_msg(active_slot=0))
    assert ctx.tray_in_position is False

    api_node.apply_denso_cabin_state(ctx, _denso_msg(active_slot=2))
    assert ctx.tray_in_position is True


def test_apply_denso_cabin_state_only_clears_denso_fault(monkeypatch):
    api_node = _import_api_node(monkeypatch)
    ctx = _api_context(
        error_code=api_node.DENSO_CABIN_FAULT,
        error_msg="Denso cabin fault",
    )

    api_node.apply_denso_cabin_state(ctx, _denso_msg(fault=False))

    assert ctx.error_code == ""
    assert ctx.error_msg == ""

    ctx = _api_context(error_code="OTHER_ERROR", error_msg="other failure")
    api_node.apply_denso_cabin_state(ctx, _denso_msg(fault=False))

    assert ctx.error_code == "OTHER_ERROR"
    assert ctx.error_msg == "other failure"
