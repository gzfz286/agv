from __future__ import annotations

import time
from dataclasses import dataclass

import rclpy
from agv_msgs.srv import SetNavSpeed
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import SetParameters
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String


@dataclass(frozen=True)
class SpeedProfile:
    name: str
    desired_linear_vel: float
    max_velocity: float
    max_accel: float
    max_decel: float
    wheel_max_rpm: int
    wheel_max_v_mps: float
    wheel_accel_time_ms: int
    wheel_decel_time_ms: int
    max_angular_velocity: float
    max_angular_accel: float
    max_angular_decel: float


PROFILES = {
    "slow": SpeedProfile(
        "slow", 0.26, 0.30, 0.25, -0.35, 38, 0.30, 50, 50, 0.35, 0.35, -0.40
    ),
    "standard": SpeedProfile(
        "standard", 0.31, 0.33, 0.30, -0.40, 44, 0.33, 50, 50, 0.45, 0.45, -0.45
    ),
    "fast": SpeedProfile(
        "fast", 0.648, 0.666, 0.30, -0.40, 90, 0.666, 50, 50, 0.45, 0.45, -0.45
    ),
}


def _double_param(name: str, value: float) -> Parameter:
    return Parameter(
        name=name,
        value=ParameterValue(
            type=ParameterType.PARAMETER_DOUBLE,
            double_value=float(value),
        ),
    )


def _integer_param(name: str, value: int) -> Parameter:
    return Parameter(
        name=name,
        value=ParameterValue(
            type=ParameterType.PARAMETER_INTEGER,
            integer_value=int(value),
        ),
    )


def _double_array_param(name: str, values: list[float]) -> Parameter:
    return Parameter(
        name=name,
        value=ParameterValue(
            type=ParameterType.PARAMETER_DOUBLE_ARRAY,
            double_array_value=[float(v) for v in values],
        ),
    )


class NavSpeedTunerNode(Node):
    def __init__(self) -> None:
        super().__init__("nav_speed_tuner")
        callback_group = ReentrantCallbackGroup()
        self._controller_params = self.create_client(
            SetParameters, "/controller_server/set_parameters", callback_group=callback_group
        )
        self._smoother_params = self.create_client(
            SetParameters, "/velocity_smoother/set_parameters", callback_group=callback_group
        )
        self._wheel_params = self.create_client(
            SetParameters, "/zlac_wheel/set_parameters", callback_group=callback_group
        )
        self._current_profile_name = "fast"
        self._pending_profile_name: str | None = None
        profile_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )
        self._profile_pub = self.create_publisher(
            String, "navigation_speed_profile", profile_qos
        )
        self.create_service(
            SetNavSpeed,
            "set_navigation_speed",
            self._on_set_navigation_speed,
            callback_group=callback_group,
        )
        self.create_timer(1.0, self._retry_pending_profile, callback_group=callback_group)
        self._publish_current_profile()
        self.get_logger().info(
            "Nav speed tuner ready. profiles=" + ",".join(PROFILES.keys())
        )

    def _on_set_navigation_speed(self, request, response):
        profile_name = (request.profile or "").strip().lower()
        profile = PROFILES.get(profile_name)
        if profile is None:
            response.success = False
            response.detail = (
                f"unknown profile '{request.profile}', expected one of: "
                + ", ".join(PROFILES.keys())
            )
            return response

        self._current_profile_name = profile.name
        self._pending_profile_name = profile.name
        self._publish_current_profile()

        steps = self._apply_profile(profile)
        ok = all(step_ok for step_ok, _ in steps)
        if ok:
            self._pending_profile_name = None
        detail = "; ".join(message for _, message in steps)
        response.success = True
        response.detail = (
            f"profile={profile.name} applied: {detail}"
            if ok
            else f"profile={profile.name} pending apply: {detail}"
        )
        response.desired_linear_vel = profile.desired_linear_vel
        response.max_velocity = profile.max_velocity
        response.max_accel = profile.max_accel
        response.wheel_max_rpm = profile.wheel_max_rpm
        self.get_logger().info(response.detail)
        return response

    def _publish_current_profile(self) -> None:
        msg = String()
        msg.data = self._current_profile_name
        self._profile_pub.publish(msg)

    def _retry_pending_profile(self) -> None:
        if self._pending_profile_name is None:
            return
        profile = PROFILES.get(self._pending_profile_name)
        if profile is None:
            self._pending_profile_name = None
            return
        steps = self._apply_nav2_profile(profile)
        if all(step_ok for step_ok, _ in steps):
            self._pending_profile_name = None
            self.get_logger().info(f"profile={profile.name} pending apply complete")

    def _apply_profile(self, profile: SpeedProfile) -> list[tuple[bool, str]]:
        return self._apply_nav2_profile(profile) + self._apply_wheel_profile(profile)

    def _apply_nav2_profile(self, profile: SpeedProfile) -> list[tuple[bool, str]]:
        return [
            self._apply_remote_parameters(
                "controller_server",
                self._controller_params,
                [_double_param("FollowPath.desired_linear_vel", profile.desired_linear_vel)],
            ),
            self._apply_remote_parameters(
                "velocity_smoother",
                self._smoother_params,
                [
                    _double_array_param(
                        "max_velocity",
                        [profile.max_velocity, 0.0, profile.max_angular_velocity],
                    ),
                    _double_array_param("min_velocity", [-profile.max_velocity, 0.0, -profile.max_angular_velocity]),
                    _double_array_param("max_accel", [profile.max_accel, 0.0, profile.max_angular_accel]),
                    _double_array_param("max_decel", [profile.max_decel, 0.0, profile.max_angular_decel]),
                ],
            ),
        ]

    def _apply_wheel_profile(self, profile: SpeedProfile) -> list[tuple[bool, str]]:
        return [
            self._apply_remote_parameters(
                "zlac_wheel",
                self._wheel_params,
                [
                    _integer_param("max_rpm", profile.wheel_max_rpm),
                    _double_param("max_v_mps", profile.wheel_max_v_mps),
                    _integer_param("accel_time_ms", profile.wheel_accel_time_ms),
                    _integer_param("decel_time_ms", profile.wheel_decel_time_ms),
                ],
            ),
        ]

    def _apply_remote_parameters(
        self,
        label: str,
        client,
        parameters: list[Parameter],
        *,
        timeout_s: float = 3.0,
    ) -> tuple[bool, str]:
        if not client.wait_for_service(timeout_sec=0.2):
            return False, f"{label}: set_parameters service unavailable"

        req = SetParameters.Request()
        req.parameters = parameters
        future = client.call_async(req)
        deadline = time.monotonic() + timeout_s
        while rclpy.ok() and not future.done() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not future.done():
            return False, f"{label}: set_parameters timeout"

        result = future.result()
        if result is None:
            return False, f"{label}: no set_parameters result"
        failures = [r.reason for r in result.results if not r.successful]
        if failures:
            return False, f"{label}: " + "; ".join(failures)
        return True, f"{label}: ok"


def main(args=None):
    rclpy.init(args=args)
    node = NavSpeedTunerNode()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    finally:
        executor.remove_node(node)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
