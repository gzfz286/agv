import pytest

from agv_nav.semantic_map_core import (
    parse_semantic_map,
    plan_route,
    route_to_dict,
)


def _map_data():
    return {
        "version": 1,
        "map_id": "factory_a",
        "route_nodes": [
            {"id": "start", "name": "Start", "pose": {"x": 0.0, "y": 0.0, "theta": 0.0}},
            {"id": "mid", "name": "Middle", "pose": {"x": 1.0, "y": 0.0, "theta": 0.0}},
            {"id": "dock_1", "name": "Dock 1", "type": "dock", "pose": {"x": 2.0, "y": 0.0, "theta": 0.0}},
            {"id": "detour", "name": "Detour", "pose": {"x": 0.5, "y": 1.0, "theta": 0.0}},
        ],
        "route_edges": [
            {"id": "start_mid", "from": "start", "to": "mid", "distance_m": 1.0, "max_speed_mps": 0.30},
            {"id": "mid_dock", "from": "mid", "to": "dock_1", "distance_m": 1.0, "max_speed_mps": 0.20, "zone_ids": ["dock_zone"]},
            {"id": "start_detour", "from": "start", "to": "detour", "distance_m": 0.5, "max_speed_mps": 0.10, "enabled": False},
            {"id": "detour_dock", "from": "detour", "to": "dock_1", "distance_m": 0.5, "max_speed_mps": 0.10},
        ],
        "zones": [
            {
                "id": "dock_zone",
                "type": "speed_limit",
                "max_speed_mps": 0.08,
                "polygon": [[1.5, -0.4], [2.5, -0.4], [2.5, 0.4], [1.5, 0.4]],
            }
        ],
        "dock_points": [
            {
                "id": "dock_1",
                "node_id": "dock_1",
                "approach_node_id": "mid",
                "final_tolerance_m": 0.03,
                "final_tolerance_rad": 0.05,
            }
        ],
    }


def test_parse_semantic_map_keeps_route_zones_and_dock_points():
    semantic_map = parse_semantic_map(_map_data())

    assert semantic_map.map_id == "factory_a"
    assert semantic_map.nodes["dock_1"].type == "dock"
    assert semantic_map.edges["mid_dock"].zone_ids == ("dock_zone",)
    assert semantic_map.zones["dock_zone"].max_speed_mps == pytest.approx(0.08)
    assert semantic_map.dock_points["dock_1"].approach_node_id == "mid"


def test_plan_route_uses_enabled_directed_edges_and_reports_limits():
    semantic_map = parse_semantic_map(_map_data())
    route = plan_route(semantic_map, "start", "dock_1")

    assert route.node_ids == ["start", "mid", "dock_1"]
    assert route.edge_ids == ["start_mid", "mid_dock"]
    assert route.distance_m == pytest.approx(2.0)
    assert route.max_speed_mps == pytest.approx(0.20)
    assert route.zone_ids == ("dock_zone",)


def test_disabled_shortcut_is_not_used():
    semantic_map = parse_semantic_map(_map_data())
    route = plan_route(semantic_map, "start", "dock_1")

    assert "start_detour" not in route.edge_ids


def test_one_way_edges_are_not_traversed_backwards():
    semantic_map = parse_semantic_map(_map_data())

    with pytest.raises(ValueError, match="no route"):
        plan_route(semantic_map, "dock_1", "start")


def test_bidirectional_edge_adds_reverse_travel():
    data = _map_data()
    data["route_edges"].append(
        {"id": "dock_start_service_lane", "from": "dock_1", "to": "start", "distance_m": 2.4, "bidirectional": True}
    )
    semantic_map = parse_semantic_map(data)
    route = plan_route(semantic_map, "start", "dock_1")
    reverse = plan_route(semantic_map, "dock_1", "start")

    assert route.node_ids == ["start", "mid", "dock_1"]
    assert reverse.node_ids == ["dock_1", "start"]
    assert reverse.edge_ids == ["dock_start_service_lane"]


def test_route_dict_contains_waypoint_and_dock_metadata():
    semantic_map = parse_semantic_map(_map_data())
    route = plan_route(semantic_map, "start", "dock_1")
    payload = route_to_dict(semantic_map, route)

    assert payload["map_id"] == "factory_a"
    assert payload["waypoints"][-1]["id"] == "dock_1"
    assert payload["waypoints"][-1]["pose"]["x"] == pytest.approx(2.0)
    assert payload["dock_point"]["id"] == "dock_1"
    assert payload["zones"][0]["id"] == "dock_zone"
