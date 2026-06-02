from __future__ import annotations

import json

import rclpy
from agv_msgs.srv import SetDockAlignmentMode
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String

from .dock_alignment_mode_core import normalize_mode, select_mode


class DockAlignmentModeNode(Node):
    def __init__(self) -> None:
        super().__init__("dock_alignment_mode_node")
        self._mode = normalize_mode(str(self.declare_parameter("mode", "hybrid").value))

        latched_qos = QoSProfile(depth=1)
        latched_qos.reliability = ReliabilityPolicy.RELIABLE
        latched_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self._mode_pub = self.create_publisher(String, "dock_alignment/mode", latched_qos)
        self._status_pub = self.create_publisher(String, "dock_alignment/status", 10)
        self._set_mode_srv = self.create_service(
            SetDockAlignmentMode,
            "set_dock_alignment_mode",
            self._on_set_mode,
        )
        self._publish_mode()
        self._publish_status("ready")
        self.get_logger().info(f"dock_alignment_mode_node ready, mode={self._mode}")

    def _on_set_mode(
        self,
        request: SetDockAlignmentMode.Request,
        response: SetDockAlignmentMode.Response,
    ) -> SetDockAlignmentMode.Response:
        decision = select_mode(request.mode, current_mode=self._mode)
        if decision.success:
            self._mode = decision.mode
            self._publish_mode()
        self._publish_status(decision.message)
        response.success = decision.success
        response.message = decision.message
        response.mode = self._mode
        return response

    def _publish_mode(self) -> None:
        msg = String()
        msg.data = self._mode
        self._mode_pub.publish(msg)

    def _publish_status(self, detail: str) -> None:
        msg = String()
        msg.data = json.dumps(
            {
                "mode": self._mode,
                "detail": detail,
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(msg)


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = DockAlignmentModeNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
