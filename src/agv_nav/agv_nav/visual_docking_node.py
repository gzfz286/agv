from __future__ import annotations

import json
import math

import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String
from std_srvs.srv import SetBool, Trigger

from .visual_docking_core import (
    MarkerObservation,
    VisualDockingConfig,
    compute_visual_docking_command,
    is_visual_observation_fresh,
)


class VisualDockingNode(Node):
    def __init__(self) -> None:
        super().__init__("visual_docking_node")
        self._config = VisualDockingConfig(
            enabled=bool(self.declare_parameter("enabled", False).value),
            desired_distance_m=float(self.declare_parameter("desired_distance_m", 0.45).value),
            lateral_tolerance_m=float(self.declare_parameter("lateral_tolerance_m", 0.015).value),
            distance_tolerance_m=float(self.declare_parameter("distance_tolerance_m", 0.03).value),
            yaw_tolerance_rad=float(self.declare_parameter("yaw_tolerance_rad", 0.035).value),
            max_linear_mps=float(self.declare_parameter("max_linear_mps", 0.05).value),
            max_angular_z=float(self.declare_parameter("max_angular_z", 0.18).value),
            linear_kp=float(self.declare_parameter("linear_kp", 0.35).value),
            lateral_kp=float(self.declare_parameter("lateral_kp", 0.75).value),
            yaw_kp=float(self.declare_parameter("yaw_kp", 0.65).value),
        )
        self._target_timeout_s = float(self.declare_parameter("target_timeout_s", 0.8).value)
        self._target_topic = str(self.declare_parameter("target_pose_topic", "visual_docking/tag_pose").value)
        self._drive_command_topic = str(self.declare_parameter("drive_command_topic", "cmd_vel_nav").value)
        self._last_observation: MarkerObservation | None = None
        self._last_seen_s: float | None = None
        self._target_fresh = False

        latched_qos = QoSProfile(depth=1)
        latched_qos.reliability = ReliabilityPolicy.RELIABLE
        latched_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL

        self._enabled_pub = self.create_publisher(Bool, "visual_docking/enabled", latched_qos)
        self._status_pub = self.create_publisher(String, "visual_docking/status", 10)
        self._cmd_pub = self.create_publisher(Twist, "visual_docking/cmd_vel", 10)
        self._drive_cmd_pub = self.create_publisher(Twist, self._drive_command_topic, 10)
        self._target_sub = self.create_subscription(
            PoseStamped,
            self._target_topic,
            self._on_target_pose,
            10,
        )
        self._set_enabled_srv = self.create_service(
            SetBool,
            "set_visual_docking_enabled",
            self._on_set_enabled,
        )
        self._align_srv = self.create_service(
            Trigger,
            "run_visual_docking_alignment",
            self._on_run_alignment,
        )
        self.create_timer(0.1, self._tick)
        self._publish_enabled()
        self._publish_status("ready")
        self.get_logger().info(
            f"visual_docking_node ready, enabled={self._config.enabled}, target_topic={self._target_topic}"
        )

    def _on_set_enabled(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:
        self._config = VisualDockingConfig(
            enabled=bool(request.data),
            desired_distance_m=self._config.desired_distance_m,
            lateral_tolerance_m=self._config.lateral_tolerance_m,
            distance_tolerance_m=self._config.distance_tolerance_m,
            yaw_tolerance_rad=self._config.yaw_tolerance_rad,
            max_linear_mps=self._config.max_linear_mps,
            max_angular_z=self._config.max_angular_z,
            linear_kp=self._config.linear_kp,
            lateral_kp=self._config.lateral_kp,
            yaw_kp=self._config.yaw_kp,
        )
        self._publish_enabled()
        self._publish_status("enabled" if self._config.enabled else "disabled")
        response.success = True
        response.message = (
            "visual docking enabled" if self._config.enabled else "visual docking disabled"
        )
        return response

    def _on_run_alignment(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        del request
        decision = self._current_decision()
        if decision.state != "disabled":
            self._publish_drive_command(decision.linear_x, decision.angular_z)
        response.success = decision.aligned or decision.state == "disabled"
        response.message = decision.detail
        self._publish_status(decision.detail, decision=decision.state, aligned=decision.aligned)
        return response

    def _on_target_pose(self, msg: PoseStamped) -> None:
        q = msg.pose.orientation
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z),
        )
        self._last_observation = MarkerObservation(
            lateral_m=float(msg.pose.position.y),
            forward_m=float(msg.pose.position.x),
            yaw_rad=float(yaw),
            tag_id=msg.header.frame_id,
        )
        self._last_seen_s = self.get_clock().now().nanoseconds * 1e-9

    def _tick(self) -> None:
        decision = self._current_decision()
        self._publish_preview_command(decision.linear_x, decision.angular_z)
        self._publish_status(decision.detail, decision=decision.state, aligned=decision.aligned)

    def _current_decision(self):
        now_s = self.get_clock().now().nanoseconds * 1e-9
        fresh = is_visual_observation_fresh(
            self._last_seen_s,
            now_s=now_s,
            timeout_s=self._target_timeout_s,
        )
        self._target_fresh = fresh
        observation = self._last_observation if fresh else None
        return compute_visual_docking_command(observation, self._config)

    def _publish_preview_command(self, linear_x: float, angular_z: float) -> None:
        cmd = Twist()
        cmd.linear.x = linear_x
        cmd.angular.z = angular_z
        self._cmd_pub.publish(cmd)

    def _publish_drive_command(self, linear_x: float, angular_z: float) -> None:
        cmd = Twist()
        cmd.linear.x = linear_x
        cmd.angular.z = angular_z
        self._drive_cmd_pub.publish(cmd)

    def _publish_enabled(self) -> None:
        msg = Bool()
        msg.data = self._config.enabled
        self._enabled_pub.publish(msg)

    def _publish_status(
        self,
        detail: str,
        *,
        decision: str | None = None,
        aligned: bool = False,
    ) -> None:
        msg = String()
        msg.data = json.dumps(
            {
                "enabled": self._config.enabled,
                "decision": decision or ("enabled" if self._config.enabled else "disabled"),
                "aligned": aligned,
                "target_fresh": self._target_fresh,
                "detail": detail,
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(msg)


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = VisualDockingNode()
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
