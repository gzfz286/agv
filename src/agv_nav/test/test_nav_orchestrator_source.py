from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "agv_nav" / "nav_orchestrator_node.py"


def test_nav2_launch_does_not_pass_malformed_empty_map_argument():
    text = SOURCE.read_text(encoding="utf-8")

    assert '"map:="' not in text


def test_nav2_launch_explicitly_autostarts_lifecycle_nodes():
    text = SOURCE.read_text(encoding="utf-8")

    assert '"autostart:=true"' in text


def test_start_navigation_waits_for_navigate_to_pose_action_server():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _wait_for_navigate_to_pose_action_server" in text
    assert "ActionClient(self, NavigateToPose, \"navigate_to_pose\")" in text
    assert "if not self._wait_for_navigate_to_pose_action_server" in text
    assert "count_subscribers(\"goal_pose\")" not in text
    assert "navigation stack ready" in text


def test_start_navigation_waits_for_nav2_lifecycle_active():
    text = SOURCE.read_text(encoding="utf-8")

    assert "from lifecycle_msgs.srv import GetState" in text
    assert "from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor" in text
    assert "_NAV2_LIFECYCLE_NODES" in text
    assert '"/bt_navigator"' in text
    assert '"/planner_server"' in text
    assert '"/controller_server"' in text
    assert "self._lifecycle_clients" in text
    assert "def _wait_for_nav2_lifecycle_active" in text
    assert 'f"{node_name}/get_state"' in text
    assert "callback_group=self._lifecycle_callback_group" in text
    assert "future.done()" in text
    assert 'current_state.label.lower() == "active"' in text
    assert "if not self._wait_for_nav2_lifecycle_active" in text
    assert "executor = MultiThreadedExecutor" in text
    assert "executor.spin()" in text


def test_start_navigation_uses_long_cold_start_timeout():
    text = SOURCE.read_text(encoding="utf-8")

    assert 'self.declare_parameter("nav2_startup_timeout_sec", 90.0)' in text
    assert "self.nav2_startup_timeout_sec = float(" in text
    assert (
        "timeout_sec=self.nav2_startup_timeout_sec"
        in text.split('self._spawn(', 1)[1].split("response.success = True", 1)[0]
    )
    assert "timeout_sec=20.0" not in text


def test_start_navigation_does_not_force_reset_start_pose_before_nav2_starts():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _reset_navigation_start_pose" not in text
    assert '"wheel_reset_odom"' not in text
    assert '"/set_pose"' not in text
    assert "PoseWithCovarianceStamped" not in text
    assert "_zero_pose_payload" not in text


def test_stop_navigation_cleans_up_orphaned_nav2_processes():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _kill_orphan_nav2_processes" in text
    required_patterns = [
        "navigation_with_depth_avoidance.launch.py",
        "nav2_map_server/map_server",
        "nav2_map_server/costmap_filter_info_server",
        "nav2_controller/controller_server",
        "nav2_planner/planner_server",
        "nav2_behaviors/behavior_server",
        "nav2_bt_navigator/bt_navigator",
        "nav2_waypoint_follower/waypoint_follower",
        "nav2_velocity_smoother/velocity_smoother",
        "nav2_lifecycle_manager/lifecycle_manager",
        "smoother_server",
        "depth_nav_avoidance_node",
        "tof_safety_guard_node",
        "motion_policy_node",
        "safety_velocity_arbiter_node",
    ]
    for pattern in required_patterns:
        assert pattern in text
    assert "self._kill_orphan_nav2_processes()" in text


def test_wheel_keepalive_only_runs_while_nav_goal_is_active():
    text = SOURCE.read_text(encoding="utf-8")

    assert "from action_msgs.msg import GoalStatus, GoalStatusArray" in text
    assert '"/navigate_to_pose/_action/status"' in text
    assert "self._navigate_goal_active = False" in text
    assert "def _on_nav_status" in text
    assert "GoalStatus.STATUS_ACCEPTED" in text
    assert "GoalStatus.STATUS_EXECUTING" in text

    keepalive_body = text.split("def _wheel_keepalive_tick", 1)[1].split(
        "\n    # ---------- Process management", 1
    )[0]
    assert "self._navigate_goal_active" in keepalive_body
    assert "if self._is_running():" not in keepalive_body
