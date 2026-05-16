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
        try:
            server = getattr(self, "_server", None)
            if server is not None:
                server.stop()
        finally:
            super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = AgvApiNode()
        rclpy.spin(node)
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()
