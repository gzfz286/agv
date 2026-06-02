from __future__ import annotations

import json

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from .turn_speed_limiter_core import (
    TurnCommand,
    TurnSpeedLimiterConfig,
    apply_turn_speed_limit,
)


class TurnSpeedLimiterNode(Node):
    def __init__(self) -> None:
        super().__init__("turn_speed_limiter_node")
        self._cfg = self._read_config()
        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self._cmd_pub = self.create_publisher(Twist, "cmd_vel_turn_limited", 10)
        self._status_pub = self.create_publisher(String, "turn_speed_limiter/status", 10)
        self.get_logger().info("turn_speed_limiter_node started")

    def _read_config(self) -> TurnSpeedLimiterConfig:
        return TurnSpeedLimiterConfig(
            enabled=bool(self.declare_parameter("enabled", True).value),
            straight_angular_z_max=float(
                self.declare_parameter("straight_angular_z_max", 0.10).value
            ),
            medium_turn_angular_z=float(
                self.declare_parameter("medium_turn_angular_z", 0.25).value
            ),
            sharp_turn_angular_z=float(
                self.declare_parameter("sharp_turn_angular_z", 0.35).value
            ),
            medium_turn_linear_mps=float(
                self.declare_parameter("medium_turn_linear_mps", 0.22).value
            ),
            sharp_turn_linear_mps=float(
                self.declare_parameter("sharp_turn_linear_mps", 0.12).value
            ),
            max_angular_z=float(self.declare_parameter("max_angular_z", 0.45).value),
            spin_linear_epsilon_mps=float(
                self.declare_parameter("spin_linear_epsilon_mps", 0.02).value
            ),
        )

    def _on_cmd_vel(self, msg: Twist) -> None:
        decision = apply_turn_speed_limit(
            TurnCommand(linear_x=float(msg.linear.x), angular_z=float(msg.angular.z)),
            self._cfg,
        )
        out = Twist()
        out.linear.x = decision.linear_x
        out.angular.z = decision.angular_z
        self._cmd_pub.publish(out)

        status = String()
        status.data = json.dumps(
            {
                "state": decision.state,
                "linear_x": decision.linear_x,
                "angular_z": decision.angular_z,
                "input_linear_x": float(msg.linear.x),
                "input_angular_z": float(msg.angular.z),
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(status)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = TurnSpeedLimiterNode()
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
