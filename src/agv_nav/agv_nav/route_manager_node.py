from __future__ import annotations

import json
from pathlib import Path

import rclpy
import yaml
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger

from agv_msgs.srv import PlanRoute

from .semantic_map_core import (
    SemanticMap,
    parse_semantic_map,
    plan_route,
    route_to_dict,
)


class RouteManagerNode(Node):
    def __init__(self) -> None:
        super().__init__("route_manager")
        self.declare_parameter("semantic_map_file", "")
        self.declare_parameter(
            "active_semantic_map_marker",
            str(Path.home() / "agv_ws" / "maps" / ".active_semantic_map"),
        )
        self._configured_semantic_map_file = str(self.get_parameter("semantic_map_file").value)
        self._active_semantic_map_marker = str(
            self.get_parameter("active_semantic_map_marker").value
        )
        self._semantic_map_file = self._configured_semantic_map_file
        self._semantic_map: SemanticMap | None = None
        self._load_error = ""

        self._status_pub = self.create_publisher(String, "route_manager/status", 10)
        self._latest_route_pub = self.create_publisher(String, "route_manager/latest_route", 10)
        self.create_service(PlanRoute, "plan_route", self._on_plan_route)
        self.create_service(Trigger, "reload_semantic_map", self._on_reload_semantic_map)
        self.create_timer(2.0, self._publish_status)

        self._load_map()
        self.get_logger().info("route_manager ready")

    def _resolve_semantic_map_file(self) -> str:
        marker = Path(self._active_semantic_map_marker).expanduser()
        try:
            if marker.exists():
                active_path = marker.read_text(encoding="utf-8").strip()
                if active_path:
                    return active_path
        except Exception as exc:
            self.get_logger().warning(f"failed to read active semantic map marker: {exc}")
        return self._configured_semantic_map_file

    def _load_map(self) -> None:
        try:
            self._semantic_map_file = self._resolve_semantic_map_file()
            path = Path(self._semantic_map_file).expanduser()
            with path.open("r", encoding="utf-8") as handle:
                data = yaml.safe_load(handle) or {}
            self._semantic_map = parse_semantic_map(data)
            self._load_error = ""
            self.get_logger().info(
                f"loaded semantic map {self._semantic_map.map_id}: "
                f"{len(self._semantic_map.nodes)} nodes, "
                f"{len(self._semantic_map.edges)} edges"
            )
        except Exception as exc:
            self._semantic_map = None
            self._load_error = str(exc)
            self.get_logger().error(f"failed to load semantic map: {self._load_error}")

    def _on_reload_semantic_map(self, request, response):
        del request
        self._load_map()
        response.success = self._semantic_map is not None
        response.message = (
            "semantic map reloaded"
            if response.success
            else f"semantic map reload failed: {self._load_error}"
        )
        self._publish_status()
        return response

    def _on_plan_route(self, request, response):
        if self._semantic_map is None:
            response.success = False
            response.detail = f"semantic map unavailable: {self._load_error}"
            response.route_json = "{}"
            return response
        if request.map_id and request.map_id != self._semantic_map.map_id:
            response.success = False
            response.detail = (
                f"map_id mismatch: requested {request.map_id}, "
                f"loaded {self._semantic_map.map_id}"
            )
            response.route_json = "{}"
            return response

        try:
            route = plan_route(self._semantic_map, request.start_id, request.goal_id)
            payload = route_to_dict(self._semantic_map, route)
            response.success = True
            response.detail = (
                f"route {request.start_id}->{request.goal_id}, "
                f"{route.distance_m:.2f}m"
            )
            response.route_json = json.dumps(payload, ensure_ascii=False)
            self._publish_latest_route(response.route_json)
        except Exception as exc:
            response.success = False
            response.detail = str(exc)
            response.route_json = "{}"
        return response

    def _publish_status(self) -> None:
        payload: dict[str, object]
        if self._semantic_map is None:
            payload = {
                "state": "error",
                "semantic_map_file": self._semantic_map_file,
                "detail": self._load_error,
            }
        else:
            payload = {
                "state": "ok",
                "semantic_map_file": self._semantic_map_file,
                "map_id": self._semantic_map.map_id,
                "nodes": len(self._semantic_map.nodes),
                "edges": len(self._semantic_map.edges),
                "zones": len(self._semantic_map.zones),
                "dock_points": len(self._semantic_map.dock_points),
            }
        msg = String()
        msg.data = json.dumps(payload, ensure_ascii=False)
        self._status_pub.publish(msg)

    def _publish_latest_route(self, route_json: str) -> None:
        msg = String()
        msg.data = route_json
        self._latest_route_pub.publish(msg)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = RouteManagerNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
