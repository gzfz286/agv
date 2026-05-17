from agv_api.cabin_state import CabinStateStore
from agv_api.http_server import ApiContext, vehicle_status
from agv_api.task_store import TaskStore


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
