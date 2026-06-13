from agv_api.cabin_state import CabinStateStore
from agv_api.task_bridge import (
    SemanticPointResolver,
    SimpleMessageFactory,
    build_start_task,
)


def _resolver():
    return SemanticPointResolver.from_data({
        "map_id": "factory_a",
        "route_nodes": [
            {
                "id": "home",
                "name": "Home",
                "pose": {"x": 0.0, "y": 0.0, "theta": 0.0},
            },
            {
                "id": "cabin_dock",
                "name": "Cabin Dock",
                "pose": {"x": 1.5, "y": 2.0, "theta": 1.5708},
                "position_tolerance_m": 0.05,
                "heading_tolerance_rad": 0.06,
            },
        ],
    })


def test_build_start_task_maps_move_only_point_to_ros_waypoint():
    payload = {
        "vehicleId": "AGV-01",
        "missionType": "MOVE_ONLY",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "cabin_dock"}},
        ],
    }
    task = build_start_task(
        payload,
        {"taskId": "TASK_2001"},
        resolver=_resolver(),
        map_id="MAP_A",
        message_factory=SimpleMessageFactory(),
    )

    assert task.id == "TASK_2001"
    assert task.mode == task.MODE_DELIVERY
    assert task.map_id == "factory_a"
    assert len(task.waypoints) == 1
    waypoint = task.waypoints[0]
    assert waypoint.name == "cabin_dock"
    assert waypoint.pose.x == 1.5
    assert waypoint.pose.y == 2.0
    assert waypoint.pose.theta == 1.5708
    assert waypoint.position_tolerance_m == 0.05
    assert waypoint.heading_tolerance_rad == 0.06


def test_build_start_task_attaches_sample_in_pickup_action():
    payload = {
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_IN",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "cabin_dock"}},
            {"id": "S2", "type": "PICK", "params": {"targetCabin": 2}},
        ],
    }
    task = build_start_task(
        payload,
        {"taskId": "TASK_2002"},
        resolver=_resolver(),
        map_id="MAP_A",
        cabins=CabinStateStore(),
        message_factory=SimpleMessageFactory(),
    )

    action = task.waypoints[0].actions_on_arrival[0]
    assert action.type == action.TYPE_CUSTOM
    assert action.name == "PICK"
    assert action.critical is True
    assert '"action":"denso.sequence.pickup"' in action.params_json
    assert '"slot":2' in action.params_json


def test_build_start_task_resolves_sample_out_rfid_to_cabin_slot():
    cabins = CabinStateStore()
    cabins.mark_picked(3, rfid="RFID-003", code="S003")
    payload = {
        "vehicleId": "AGV-01",
        "missionType": "SAMPLE_OUT",
        "steps": [
            {"id": "S1", "type": "MOVE", "params": {"pointId": "cabin_dock"}},
            {"id": "S2", "type": "UNLOAD", "params": {"rfid": "RFID-003"}},
        ],
    }
    task = build_start_task(
        payload,
        {"taskId": "TASK_2003"},
        resolver=_resolver(),
        map_id="MAP_A",
        cabins=cabins,
        message_factory=SimpleMessageFactory(),
    )

    action = task.waypoints[0].actions_on_arrival[0]
    assert action.name == "UNLOAD"
    assert '"action":"denso.sequence.unload"' in action.params_json
    assert '"slot":3' in action.params_json
