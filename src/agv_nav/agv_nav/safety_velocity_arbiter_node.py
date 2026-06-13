from __future__ import annotations

import json

import rclpy
from agv_msgs.msg import SafetyState
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool, String

from .safety_velocity_arbiter_core import (
    SafetyArbiterConfig,
    SafetyInputs,
    TwistCommand,
    arbitrate_velocity,
)


class SafetyVelocityArbiterNode(Node):
    def __init__(self) -> None:
        super().__init__("safety_velocity_arbiter_node")
        self._cfg = self._read_config()
        self._last_safety_stamp_s: float | None = None
        self._last_health_stamp_s: float | None = None
        self._emergency_stop = False
        self._bumper = False
        self._hardware_stop_required = False
        self._last_decision_state = "unknown"

        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self.create_subscription(SafetyState, "safety_state", self._on_safety, 10)
        self.create_subscription(
            Bool,
            "hardware_health/stop_required",
            self._on_hardware_stop_required,
            10,
        )
        self._cmd_pub = self.create_publisher(Twist, "cmd_vel_safe", 10)
        self._status_pub = self.create_publisher(
            String,
            "safety_velocity_arbiter/status",
            10,
        )
        self.create_timer(0.10, self._tick_stop_hold)
        self.get_logger().info("safety_velocity_arbiter_node started")

    def _read_config(self) -> SafetyArbiterConfig:
        return SafetyArbiterConfig(
            safety_timeout_s=float(self.declare_parameter("safety_timeout_s", 1.50).value),
            hardware_health_timeout_s=float(
                self.declare_parameter("hardware_health_timeout_s", 1.50).value
            ),
            fail_closed_on_safety_stale=bool(
                self.declare_parameter("fail_closed_on_safety_stale", True).value
            ),
            fail_closed_on_health_stale=bool(
                self.declare_parameter("fail_closed_on_health_stale", True).value
            ),
            max_linear_mps=float(self.declare_parameter("max_linear_mps", 0.33).value),
            max_angular_rps=float(self.declare_parameter("max_angular_rps", 0.45).value),
        )

    def _on_safety(self, msg: SafetyState) -> None:
        self._last_safety_stamp_s = self._now_s()
        self._emergency_stop = bool(msg.emergency_stop)
        self._bumper = bool(msg.bumper)
        if self._emergency_stop or self._bumper:
            self._publish_arbitrated(TwistCommand(0.0, 0.0))

    def _on_hardware_stop_required(self, msg: Bool) -> None:
        self._last_health_stamp_s = self._now_s()
        self._hardware_stop_required = bool(msg.data)
        if self._hardware_stop_required:
            self._publish_arbitrated(TwistCommand(0.0, 0.0))

    def _on_cmd_vel(self, msg: Twist) -> None:
        self._publish_arbitrated(
            TwistCommand(
                linear_x=float(msg.linear.x),
                angular_z=float(msg.angular.z),
            )
        )

    def _tick_stop_hold(self) -> None:
        if self._last_decision_state == "stopped":
            self._publish_arbitrated(TwistCommand(0.0, 0.0))

    def _publish_arbitrated(self, command: TwistCommand) -> None:
        decision = arbitrate_velocity(
            command,
            SafetyInputs(
                safety_stamp_s=self._last_safety_stamp_s,
                emergency_stop=self._emergency_stop,
                bumper=self._bumper,
                hardware_health_stamp_s=self._last_health_stamp_s,
                hardware_stop_required=self._hardware_stop_required,
            ),
            self._cfg,
            now_s=self._now_s(),
        )
        self._last_decision_state = decision.state

        out = Twist()
        out.linear.x = decision.linear_x
        out.angular.z = decision.angular_z
        self._cmd_pub.publish(out)

        status = String()
        status.data = json.dumps(
            {
                "state": decision.state,
                "reasons": decision.reasons,
                "linear_x": decision.linear_x,
                "angular_z": decision.angular_z,
                "input_linear_x": command.linear_x,
                "input_angular_z": command.angular_z,
                "emergency_stop": self._emergency_stop,
                "bumper": self._bumper,
                "hardware_stop_required": self._hardware_stop_required,
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(status)

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds / 1_000_000_000.0


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = SafetyVelocityArbiterNode()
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
