from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Any


@dataclass(frozen=True)
class Pose2D:
    x: float
    y: float
    theta: float

    def as_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.y, "theta": self.theta}


@dataclass(frozen=True)
class RouteNode:
    id: str
    name: str
    pose: Pose2D
    type: str = "waypoint"
    position_tolerance_m: float = 0.20
    heading_tolerance_rad: float = 0.20

    def as_waypoint_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "pose": self.pose.as_dict(),
            "position_tolerance_m": self.position_tolerance_m,
            "heading_tolerance_rad": self.heading_tolerance_rad,
        }


@dataclass(frozen=True)
class RouteEdge:
    id: str
    from_id: str
    to_id: str
    distance_m: float
    max_speed_mps: float | None = None
    zone_ids: tuple[str, ...] = ()
    enabled: bool = True
    bidirectional: bool = False

    def reversed_copy(self) -> "RouteEdge":
        return RouteEdge(
            id=self.id,
            from_id=self.to_id,
            to_id=self.from_id,
            distance_m=self.distance_m,
            max_speed_mps=self.max_speed_mps,
            zone_ids=self.zone_ids,
            enabled=self.enabled,
            bidirectional=self.bidirectional,
        )


@dataclass(frozen=True)
class RouteZone:
    id: str
    type: str
    polygon: tuple[tuple[float, float], ...] = ()
    max_speed_mps: float | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "type": self.type,
            "polygon": [list(point) for point in self.polygon],
            "max_speed_mps": self.max_speed_mps,
        }


@dataclass(frozen=True)
class DockPoint:
    id: str
    node_id: str
    approach_node_id: str
    final_tolerance_m: float = 0.05
    final_tolerance_rad: float = 0.08

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "node_id": self.node_id,
            "approach_node_id": self.approach_node_id,
            "final_tolerance_m": self.final_tolerance_m,
            "final_tolerance_rad": self.final_tolerance_rad,
        }


@dataclass(frozen=True)
class SemanticMap:
    version: int
    map_id: str
    nodes: dict[str, RouteNode]
    edges: dict[str, RouteEdge]
    zones: dict[str, RouteZone]
    dock_points: dict[str, DockPoint]


@dataclass(frozen=True)
class PlannedRoute:
    map_id: str
    start_id: str
    goal_id: str
    node_ids: list[str]
    edge_ids: list[str]
    distance_m: float
    max_speed_mps: float | None
    zone_ids: tuple[str, ...]


def parse_semantic_map(data: dict[str, Any]) -> SemanticMap:
    nodes = {}
    for node_data in data.get("route_nodes", []):
        node = _parse_node(node_data)
        nodes[node.id] = node

    edges = {}
    for edge_data in data.get("route_edges", []):
        edge = _parse_edge(edge_data)
        _require_node(nodes, edge.from_id, f"edge {edge.id}")
        _require_node(nodes, edge.to_id, f"edge {edge.id}")
        edges[edge.id] = edge

    zones = {}
    for zone_data in data.get("zones", []):
        zone = _parse_zone(zone_data)
        zones[zone.id] = zone

    dock_points = {}
    for dock_data in data.get("dock_points", []):
        dock = _parse_dock(dock_data)
        _require_node(nodes, dock.node_id, f"dock {dock.id}")
        _require_node(nodes, dock.approach_node_id, f"dock {dock.id}")
        dock_points[dock.id] = dock

    return SemanticMap(
        version=int(data.get("version", 1)),
        map_id=str(data.get("map_id", "")),
        nodes=nodes,
        edges=edges,
        zones=zones,
        dock_points=dock_points,
    )


def plan_route(semantic_map: SemanticMap, start_id: str, goal_id: str) -> PlannedRoute:
    _require_node(semantic_map.nodes, start_id, "route start")
    _require_node(semantic_map.nodes, goal_id, "route goal")
    if start_id == goal_id:
        return PlannedRoute(
            map_id=semantic_map.map_id,
            start_id=start_id,
            goal_id=goal_id,
            node_ids=[start_id],
            edge_ids=[],
            distance_m=0.0,
            max_speed_mps=None,
            zone_ids=(),
        )

    graph = _build_graph(semantic_map.edges.values())
    queue: list[tuple[float, str]] = [(0.0, start_id)]
    distances = {start_id: 0.0}
    previous: dict[str, tuple[str, RouteEdge]] = {}

    while queue:
        distance, node_id = heappop(queue)
        if distance > distances.get(node_id, float("inf")):
            continue
        if node_id == goal_id:
            break
        for edge in graph.get(node_id, []):
            candidate = distance + edge.distance_m
            if candidate < distances.get(edge.to_id, float("inf")):
                distances[edge.to_id] = candidate
                previous[edge.to_id] = (node_id, edge)
                heappush(queue, (candidate, edge.to_id))

    if goal_id not in previous:
        raise ValueError(f"no route from {start_id} to {goal_id}")

    node_ids = [goal_id]
    edge_path: list[RouteEdge] = []
    cursor = goal_id
    while cursor != start_id:
        parent, edge = previous[cursor]
        edge_path.append(edge)
        node_ids.append(parent)
        cursor = parent
    node_ids.reverse()
    edge_path.reverse()

    speeds = [edge.max_speed_mps for edge in edge_path if edge.max_speed_mps is not None]
    zone_ids: list[str] = []
    for edge in edge_path:
        for zone_id in edge.zone_ids:
            if zone_id not in zone_ids:
                zone_ids.append(zone_id)

    return PlannedRoute(
        map_id=semantic_map.map_id,
        start_id=start_id,
        goal_id=goal_id,
        node_ids=node_ids,
        edge_ids=[edge.id for edge in edge_path],
        distance_m=distances[goal_id],
        max_speed_mps=min(speeds) if speeds else None,
        zone_ids=tuple(zone_ids),
    )


def route_to_dict(semantic_map: SemanticMap, route: PlannedRoute) -> dict[str, object]:
    dock = semantic_map.dock_points.get(route.goal_id)
    if dock is None:
        dock = next(
            (candidate for candidate in semantic_map.dock_points.values() if candidate.node_id == route.goal_id),
            None,
        )
    return {
        "map_id": route.map_id,
        "start_id": route.start_id,
        "goal_id": route.goal_id,
        "node_ids": list(route.node_ids),
        "edge_ids": list(route.edge_ids),
        "distance_m": route.distance_m,
        "max_speed_mps": route.max_speed_mps,
        "zone_ids": list(route.zone_ids),
        "waypoints": [
            semantic_map.nodes[node_id].as_waypoint_dict()
            for node_id in route.node_ids
        ],
        "zones": [
            semantic_map.zones[zone_id].as_dict()
            for zone_id in route.zone_ids
            if zone_id in semantic_map.zones
        ],
        "dock_point": dock.as_dict() if dock is not None else None,
    }


def _parse_node(data: dict[str, Any]) -> RouteNode:
    pose = data.get("pose", {})
    node_id = str(data["id"])
    return RouteNode(
        id=node_id,
        name=str(data.get("name", node_id)),
        type=str(data.get("type", "waypoint")),
        pose=Pose2D(
            x=float(pose.get("x", 0.0)),
            y=float(pose.get("y", 0.0)),
            theta=float(pose.get("theta", 0.0)),
        ),
        position_tolerance_m=float(data.get("position_tolerance_m", 0.20)),
        heading_tolerance_rad=float(data.get("heading_tolerance_rad", 0.20)),
    )


def _parse_edge(data: dict[str, Any]) -> RouteEdge:
    edge_id = str(data["id"])
    speed = data.get("max_speed_mps")
    return RouteEdge(
        id=edge_id,
        from_id=str(data.get("from")),
        to_id=str(data.get("to")),
        distance_m=float(data.get("distance_m", 1.0)),
        max_speed_mps=float(speed) if speed is not None else None,
        zone_ids=tuple(str(zone_id) for zone_id in data.get("zone_ids", [])),
        enabled=bool(data.get("enabled", True)),
        bidirectional=bool(data.get("bidirectional", False)),
    )


def _parse_zone(data: dict[str, Any]) -> RouteZone:
    speed = data.get("max_speed_mps")
    return RouteZone(
        id=str(data["id"]),
        type=str(data.get("type", "speed_limit")),
        max_speed_mps=float(speed) if speed is not None else None,
        polygon=tuple(
            (float(point[0]), float(point[1]))
            for point in data.get("polygon", [])
        ),
    )


def _parse_dock(data: dict[str, Any]) -> DockPoint:
    dock_id = str(data["id"])
    return DockPoint(
        id=dock_id,
        node_id=str(data.get("node_id", dock_id)),
        approach_node_id=str(data.get("approach_node_id", "")),
        final_tolerance_m=float(data.get("final_tolerance_m", 0.05)),
        final_tolerance_rad=float(data.get("final_tolerance_rad", 0.08)),
    )


def _build_graph(edges: list[RouteEdge] | Any) -> dict[str, list[RouteEdge]]:
    graph: dict[str, list[RouteEdge]] = {}
    for edge in edges:
        if not edge.enabled:
            continue
        graph.setdefault(edge.from_id, []).append(edge)
        if edge.bidirectional:
            graph.setdefault(edge.to_id, []).append(edge.reversed_copy())
    return graph


def _require_node(nodes: dict[str, RouteNode], node_id: str, owner: str) -> None:
    if node_id not in nodes:
        raise ValueError(f"{owner} references missing node {node_id}")
