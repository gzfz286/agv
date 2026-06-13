from __future__ import annotations

import rclpy
from geometry_msgs.msg import Pose2D
from agv_msgs.msg import DensoCabinState
from rclpy.node import Node

from .cabin_state import CabinStateStore
from .http_server import ApiContext, ApiHttpServer
from .mqtt_bridge_node import MqttBridgeRuntime
from .models import ApiError
from .task_bridge import RosTaskExecutor, SemanticPointResolver
from .task_store import TaskStore


DENSO_CABIN_FAULT = "DENSO_CABIN_FAULT"


def apply_denso_cabin_state(ctx: ApiContext, msg) -> None:
    fault = bool(msg.fault)
    ctx.origin_switch_ok = bool(msg.origin_switch_ok)
    ctx.xyz_homed = bool(msg.origin_switch_ok)
    ctx.laser_ready = int(msg.tof_mm) > 0 and not fault
    ctx.tray_in_position = int(msg.active_slot) > 0
    if fault:
        ctx.error_code = DENSO_CABIN_FAULT
        ctx.error_msg = "Denso cabin fault"
    elif ctx.error_code == DENSO_CABIN_FAULT:
        ctx.error_code = ""
        ctx.error_msg = ""


class AgvApiNode(Node):
    def __init__(self):
        super().__init__("agv_api")
        self.declare_parameter("host", "0.0.0.0")
        self.declare_parameter("port", 8080)
        self.declare_parameter("vehicle_id", "AGV-01")
        self.declare_parameter("map_id", "MAP_A")
        self.declare_parameter("bearer_token", "dev-token")
        self.declare_parameter("semantic_map_file", "")
        self.declare_parameter("start_task_service_timeout_sec", 2.0)
        self.declare_parameter("start_task_request_timeout_sec", 5.0)
        self.declare_parameter("mqtt_enabled", False)
        self.declare_parameter("mqtt_broker_host", "127.0.0.1")
        self.declare_parameter("mqtt_broker_port", 1883)
        self.declare_parameter("mqtt_username", "")
        self.declare_parameter("mqtt_password", "")

        cabins = CabinStateStore()
        vehicle_id = str(self.get_parameter("vehicle_id").value)
        self._ctx = ApiContext(
            vehicle_id=vehicle_id,
            map_id=str(self.get_parameter("map_id").value),
            cabins=cabins,
            tasks=TaskStore(vehicle_id=vehicle_id, cabins=cabins),
            bearer_token=str(self.get_parameter("bearer_token").value),
        )
        semantic_map_file = str(self.get_parameter("semantic_map_file").value)
        resolver = self._load_semantic_point_resolver(semantic_map_file)
        from agv_msgs.srv import StartTask

        self._start_task_client = self.create_client(StartTask, "start_task")
        self._ctx.task_executor = RosTaskExecutor(
            self,
            self._start_task_client,
            resolver,
            service_timeout_sec=float(self.get_parameter("start_task_service_timeout_sec").value),
            request_timeout_sec=float(self.get_parameter("start_task_request_timeout_sec").value),
        )

        self._denso_sub = self.create_subscription(
            DensoCabinState,
            "denso_cabin_state",
            self._on_denso_cabin_state,
            10,
        )
        self._pose_sub = self.create_subscription(Pose2D, "robot_pose", self._on_pose, 10)

        host = str(self.get_parameter("host").value)
        port = int(self.get_parameter("port").value)
        self._server = ApiHttpServer(host, port, self._ctx)
        self._server.start()
        self.get_logger().info(f"AGV API listening on {host}:{port}")

        self._mqtt_runtime = None
        if _param_bool(self.get_parameter("mqtt_enabled").value):
            self._mqtt_runtime = MqttBridgeRuntime(
                ctx=self._ctx,
                vehicle_id=vehicle_id,
                broker_host=str(self.get_parameter("mqtt_broker_host").value),
                broker_port=int(self.get_parameter("mqtt_broker_port").value),
                username=str(self.get_parameter("mqtt_username").value),
                password=str(self.get_parameter("mqtt_password").value),
                logger=self.get_logger(),
            )
            self._mqtt_runtime.start()

    def _on_pose(self, msg: Pose2D) -> None:
        self._ctx.position = {
            "x": float(msg.x),
            "y": float(msg.y),
            "angle": float(msg.theta),
        }

    def _on_denso_cabin_state(self, msg: DensoCabinState) -> None:
        apply_denso_cabin_state(self._ctx, msg)

    def _load_semantic_point_resolver(self, semantic_map_file: str) -> SemanticPointResolver:
        if not semantic_map_file.strip():
            self.get_logger().warning("semantic_map_file is empty; API task point lookup is disabled")
            return SemanticPointResolver()
        try:
            resolver = SemanticPointResolver.from_file(semantic_map_file)
            self.get_logger().info(
                f"loaded {resolver.point_count} API task points from {semantic_map_file}"
            )
            return resolver
        except ApiError as exc:
            self.get_logger().error(exc.message)
            return SemanticPointResolver()

    def destroy_node(self):
        try:
            server = getattr(self, "_server", None)
            runtime = getattr(self, "_mqtt_runtime", None)
            if runtime is not None:
                runtime.stop()
            if server is not None:
                server.stop()
        finally:
            super().destroy_node()


def _param_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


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
