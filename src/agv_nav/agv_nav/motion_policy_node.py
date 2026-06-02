from __future__ import annotations

import json

import rclpy
from geometry_msgs.msg import Twist
from rcl_interfaces.msg import SetParametersResult
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from .motion_policy_core import (
    MotionCommand,
    MotionPolicyConfig,
    apply_motion_policy,
)


class MotionPolicyNode(Node):
    def __init__(self) -> None:
        super().__init__("motion_policy_node")
        self._cfg = self._read_config()
        self.add_on_set_parameters_callback(self._on_params)
        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self.create_subscription(String, "motion_policy/load_mode", self._on_load_mode, 10)
        self.create_subscription(String, "motion_policy/zone_mode", self._on_zone_mode, 10)
        self._cmd_pub = self.create_publisher(Twist, "cmd_vel_motion_policy", 10)
        self._status_pub = self.create_publisher(String, "motion_policy/status", 10)
        self.get_logger().info("motion_policy_node started")

    def _read_config(self) -> MotionPolicyConfig:
        return MotionPolicyConfig(
            enabled=bool(self.declare_parameter("enabled", True).value),
            load_mode=str(self.declare_parameter("load_mode", "empty").value),
            zone_mode=str(self.declare_parameter("zone_mode", "normal").value),
            straight_angular_z_max=float(self.declare_parameter("straight_angular_z_max", 0.10).value),
            medium_turn_angular_z=float(self.declare_parameter("medium_turn_angular_z", 0.25).value),
            sharp_turn_angular_z=float(self.declare_parameter("sharp_turn_angular_z", 0.35).value),
            medium_turn_linear_mps=float(self.declare_parameter("medium_turn_linear_mps", 0.22).value),
            sharp_turn_linear_mps=float(self.declare_parameter("sharp_turn_linear_mps", 0.12).value),
            max_angular_z=float(self.declare_parameter("max_angular_z", 0.45).value),
            spin_linear_epsilon_mps=float(self.declare_parameter("spin_linear_epsilon_mps", 0.02).value),
            loaded_max_linear_mps=float(self.declare_parameter("loaded_max_linear_mps", 0.28).value),
            loaded_max_angular_z=float(self.declare_parameter("loaded_max_angular_z", 0.40).value),
            heavy_max_linear_mps=float(self.declare_parameter("heavy_max_linear_mps", 0.24).value),
            heavy_max_angular_z=float(self.declare_parameter("heavy_max_angular_z", 0.35).value),
            narrow_max_linear_mps=float(self.declare_parameter("narrow_max_linear_mps", 0.18).value),
            narrow_max_angular_z=float(self.declare_parameter("narrow_max_angular_z", 0.35).value),
            dock_max_linear_mps=float(self.declare_parameter("dock_max_linear_mps", 0.08).value),
            dock_max_angular_z=float(self.declare_parameter("dock_max_angular_z", 0.25).value),
        )

    def _on_params(self, params) -> SetParametersResult:
        values = self._cfg.__dict__.copy()
        for param in params:
            if param.name not in values:
                continue
            values[param.name] = param.value
        self._cfg = MotionPolicyConfig(**values)
        return SetParametersResult(successful=True)

    def _on_load_mode(self, msg: String) -> None:
        self._cfg = MotionPolicyConfig(**{**self._cfg.__dict__, "load_mode": msg.data.strip()})

    def _on_zone_mode(self, msg: String) -> None:
        self._cfg = MotionPolicyConfig(**{**self._cfg.__dict__, "zone_mode": msg.data.strip()})

    def _on_cmd_vel(self, msg: Twist) -> None:
        decision = apply_motion_policy(
            MotionCommand(linear_x=float(msg.linear.x), angular_z=float(msg.angular.z)),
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
                "turn_state": decision.turn_state,
                "load_mode": decision.load_mode,
                "zone_mode": decision.zone_mode,
                "limits": list(decision.limits),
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
    node = MotionPolicyNode()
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
