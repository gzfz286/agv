from __future__ import annotations

import json
from dataclasses import replace
from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool, String

from agv_msgs.msg import TofSafetyState

from .tof_safety_core import (
    TofCommand,
    TofObservation,
    TofSafetyConfig,
    can_reverse_recover,
    compute_tof_guard,
    is_tof_observation_fresh,
)


class TofSafetyGuardNode(Node):
    def __init__(self) -> None:
        super().__init__("tof_safety_guard_node")
        self._cfg = self._read_config()
        self._tof_collision_enabled = bool(self._cfg.enabled)
        self._tof_timeout_s = float(
            self.declare_parameter("tof_timeout_s", 0.35).value
        )
        self._auto_reverse_enabled = bool(
            self.declare_parameter("auto_reverse_enabled", True).value
        )
        self._reverse_speed_mps = abs(float(
            self.declare_parameter("reverse_speed_mps", 0.08).value
        ))
        self._reverse_duration_s = max(0.0, float(
            self.declare_parameter("reverse_duration_s", 1.5).value
        ))
        self._brake_hold_s = max(0.0, float(
            self.declare_parameter("brake_hold_s", 0.30).value
        ))
        self._latest_observation = TofObservation(
            front_min_m=None,
            rear_min_m=None,
            stale=True,
        )
        self._last_tof_time_s: Optional[float] = None
        self._brake_until_s: Optional[float] = None
        self._reverse_until_s: Optional[float] = None
        self._reverse_pending = False

        control_qos = QoSProfile(depth=1)
        control_qos.reliability = ReliabilityPolicy.RELIABLE
        control_qos.durability = DurabilityPolicy.TRANSIENT_LOCAL
        self.create_subscription(
            Bool,
            "tof_collision_enabled",
            self._on_tof_collision_enabled,
            control_qos,
        )
        self.create_subscription(
            TofSafetyState,
            "tof_safety_state",
            self._on_tof_state,
            10,
        )
        self.create_subscription(Twist, "cmd_vel", self._on_cmd_vel, 10)
        self._cmd_pub = self.create_publisher(Twist, "cmd_vel_tof_guard", 10)
        self._status_pub = self.create_publisher(String, "tof_safety_guard/status", 10)
        self.get_logger().info("tof_safety_guard_node started")

    def _read_config(self) -> TofSafetyConfig:
        return TofSafetyConfig(
            enabled=bool(self.declare_parameter("enabled", True).value),
            slow_distance_m=float(
                self.declare_parameter("slow_distance_m", 0.80).value
            ),
            stop_distance_m=float(
                self.declare_parameter("stop_distance_m", 0.45).value
            ),
            release_distance_m=float(
                self.declare_parameter("release_distance_m", 0.60).value
            ),
            fail_closed_on_stale=bool(
                self.declare_parameter("fail_closed_on_stale", True).value
            ),
        )

    def _on_tof_state(self, msg: TofSafetyState) -> None:
        if not bool(msg.enabled):
            self._tof_collision_enabled = False
            self._clear_recovery_state()
        self._latest_observation = TofObservation(
            front_min_m=self._valid_distance(msg.front_min_m),
            rear_min_m=self._valid_distance(msg.rear_min_m),
            stale=bool(msg.stale),
            front_stop=bool(msg.front_stop),
            rear_stop=bool(msg.rear_stop),
        )
        self._last_tof_time_s = self._now_s()

    def _on_tof_collision_enabled(self, msg: Bool) -> None:
        self._tof_collision_enabled = bool(msg.data)
        if not self._tof_collision_enabled:
            self._clear_recovery_state()

    def _on_cmd_vel(self, msg: Twist) -> None:
        observation = self._fresh_observation()
        now_s = self._now_s()
        config = self._effective_config()
        recovery = self._maybe_recovery_command(now_s, observation)
        if config.enabled and recovery is not None:
            state, linear_x, angular_z = recovery
            self._publish_twist(linear_x, angular_z)
            self._publish_status(state, observation, linear_x, angular_z, config)
            return

        decision = compute_tof_guard(
            TofCommand(linear_x=float(msg.linear.x), angular_z=float(msg.angular.z)),
            observation,
            config,
        )
        if (
            decision.state == "front_stop"
            and self._auto_reverse_enabled
            and can_reverse_recover(observation, self._cfg)
        ):
            self._brake_until_s = now_s + self._brake_hold_s
            self._reverse_pending = True
        elif decision.state == "normal":
            self._reverse_pending = False

        self._publish_twist(decision.linear_x, decision.angular_z)
        self._publish_status(
            decision.state,
            observation,
            decision.linear_x,
            decision.angular_z,
            config,
        )

    def _effective_config(self) -> TofSafetyConfig:
        return replace(self._cfg, enabled=self._cfg.enabled and self._tof_collision_enabled)

    def _clear_recovery_state(self) -> None:
        self._brake_until_s = None
        self._reverse_until_s = None
        self._reverse_pending = False

    def _maybe_recovery_command(
        self,
        now_s: float,
        observation: TofObservation,
    ) -> tuple[str, float, float] | None:
        if self._reverse_until_s is not None:
            if now_s < self._reverse_until_s:
                if can_reverse_recover(observation, self._cfg):
                    return ("reverse_recovery", -self._reverse_speed_mps, 0.0)
                self._reverse_until_s = None
                self._reverse_pending = False
                return ("rear_stop", 0.0, 0.0)
            self._reverse_until_s = None
            self._reverse_pending = False

        if self._brake_until_s is not None:
            if now_s < self._brake_until_s:
                return ("front_stop_hold", 0.0, 0.0)
            self._brake_until_s = None
            if self._reverse_pending and can_reverse_recover(observation, self._cfg):
                self._reverse_until_s = now_s + self._reverse_duration_s
                return ("reverse_recovery", -self._reverse_speed_mps, 0.0)
            self._reverse_pending = False
        return None

    def _fresh_observation(self) -> TofObservation:
        if is_tof_observation_fresh(
            self._last_tof_time_s,
            self._now_s(),
            self._tof_timeout_s,
        ):
            return self._latest_observation
        return TofObservation(
            front_min_m=None,
            rear_min_m=None,
            stale=True,
        )

    def _publish_twist(self, linear_x: float, angular_z: float) -> None:
        out = Twist()
        out.linear.x = float(linear_x)
        out.angular.z = float(angular_z)
        self._cmd_pub.publish(out)

    def _publish_status(
        self,
        state: str,
        observation: TofObservation,
        linear_x: float,
        angular_z: float,
        config: TofSafetyConfig,
    ) -> None:
        msg = String()
        msg.data = json.dumps(
            {
                "state": state,
                "enabled": bool(config.enabled),
                "linear_x": float(linear_x),
                "angular_z": float(angular_z),
                "front_min_m": observation.front_min_m,
                "rear_min_m": observation.rear_min_m,
                "tof_fresh": not observation.stale,
            },
            ensure_ascii=False,
        )
        self._status_pub.publish(msg)

    def _now_s(self) -> float:
        return self.get_clock().now().nanoseconds / 1_000_000_000.0

    def _valid_distance(self, value: float) -> float | None:
        if value <= 0.0:
            return None
        return float(value)


def main(args: list[str] | None = None) -> int:
    rclpy.init(args=args)
    node = TofSafetyGuardNode()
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
