import re
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "src" / "task_manager.cpp"


def test_nav_retry_timer_is_one_shot_and_stale_results_are_ignored():
    source = SOURCE.read_text(encoding="utf-8")

    assert "clearRetryTimers();" in source
    assert "retry_timer_fired" in source
    assert "++nav_goal_generation_" in source
    assert "goal_generation != nav_goal_generation_" in source


def test_nav_abort_inside_waypoint_tolerance_counts_as_arrived():
    source = SOURCE.read_text(encoding="utf-8")

    assert "isWithinWaypointTolerance" in source
    assert "Nav2 aborted goal inside waypoint tolerance" in source
    assert "onWaypointArrived();" in source


def test_wheels_are_released_whenever_task_is_not_actively_navigating():
    source = SOURCE.read_text(encoding="utf-8")

    assert '#include "std_srvs/srv/set_bool.hpp"' in source
    assert 'create_client<std_srvs::srv::SetBool>("wheel_set_enable")' in source
    assert "void setWheelsEnabled(bool enable)" in source
    assert re.search(r"void sendNavGoal\(.*?setWheelsEnabled\(true\);", source, re.S)
    assert re.search(r"void onWaypointArrived\(\).*?setWheelsEnabled\(false\);", source, re.S)
    assert re.search(r"void finishTask\(.*?setWheelsEnabled\(false\);", source, re.S)
    assert "finishTask(TS::STATE_SUCCEEDED" in source
    assert "finishTask(TS::STATE_FAILED" in source
    assert "finishTask(TS::STATE_CANCELLED" in source


def test_task_manager_starts_and_waits_for_nav_stack_before_goal():
    source = SOURCE.read_text(encoding="utf-8")

    assert '#include "std_srvs/srv/trigger.hpp"' in source
    assert 'declare_parameter<double>("start_navigation_timeout_sec", 25.0)' in source
    assert re.search(
        r"create_client<std_srvs::srv::Trigger>\(\s*\"start_navigation\"",
        source,
        re.S,
    )
    assert "bool ensureNavigationStackReady()" in source

    send_body = source.split("void sendNavGoal", 1)[1].split(
        "\n    void failNavRetryOrAbort", 1
    )[0]
    assert "ensureNavigationStackReady()" in send_body
    assert send_body.index("ensureNavigationStackReady()") < send_body.index(
        "wait_for_action_server"
    )


def test_task_manager_publishes_terminal_failure_detail():
    source = SOURCE.read_text(encoding="utf-8")
    start_body = re.search(
        r"void onStart\(.*?\) \{(.*?)\n    void onCancel",
        source,
        re.S,
    ).group(1)
    status_body = re.search(
        r"void publishStatus\(\) \{(.*?)\n    static double normalizeAngle",
        source,
        re.S,
    ).group(1)
    finish_body = re.search(
        r"void finishTask\(.*?\) \{(.*?)\n    void publishZeroVelocity",
        source,
        re.S,
    ).group(1)

    assert "terminal_detail_" in source
    assert "terminal_detail_.clear();" in start_body
    assert 'terminal_detail_ = reason ? reason : "";' in finish_body
    assert "m.detail = terminal_detail_;" in status_body


def test_task_manager_aligns_absolute_yaw_before_arrival_actions():
    source = SOURCE.read_text(encoding="utf-8")

    assert 'declare_parameter<double>("final_yaw_tolerance_rad", M_PI / 12.0)' in source
    assert "startFinalYawAdjustment();" in source
    assert re.search(
        r"case rclcpp_action::ResultCode::SUCCEEDED:\s*startFinalYawAdjustment\(\);",
        source,
        re.S,
    )
    assert re.search(r'lookupTransform\(\s*"map",\s*"base_link"', source, re.S)
    assert "effectiveFinalYawTolerance" in source
    assert "std::min(wp.heading_tolerance_rad, final_yaw_tolerance_rad_)" in source
    assert "final_yaw_adjusting_" in source
    assert "onWaypointArrived();" in source
    assert "final yaw aligned" in source


def test_task_manager_has_tf_dependencies_for_map_frame_yaw():
    cmake = (SOURCE.parents[1] / "CMakeLists.txt").read_text(encoding="utf-8")
    package = (SOURCE.parents[1] / "package.xml").read_text(encoding="utf-8")

    assert "find_package(tf2 REQUIRED)" in cmake
    assert "find_package(tf2_ros REQUIRED)" in cmake
    assert "tf2 tf2_ros" in cmake
    assert "<depend>tf2</depend>" in package
    assert "<depend>tf2_ros</depend>" in package


def test_task_manager_can_expand_waypoints_through_route_manager():
    source = SOURCE.read_text(encoding="utf-8")
    launch = (SOURCE.parents[1] / "launch" / "task.launch.py").read_text(encoding="utf-8")

    assert '#include "agv_msgs/srv/plan_route.hpp"' in source
    assert 'declare_parameter<bool>("semantic_routes_enabled", false)' in source
    assert 'declare_parameter<bool>("semantic_routes_required", false)' in source
    assert 'declare_parameter<double>("semantic_route_service_timeout_sec", 1.0)' in source
    assert 'create_client<agv_msgs::srv::PlanRoute>("plan_route"' in source
    assert "prepareSemanticRouteIfEnabled(prepared_task, semantic_route_detail)" in source
    assert "requestPlanRoute(" in source
    assert "appendRouteWaypoints(" in source
    assert re.search(
        r"auto prepared_task\s*=\s*req->task;.*?"
        r"prepareSemanticRouteIfEnabled\(prepared_task, semantic_route_detail\).*?"
        r"active_\s*=\s*prepared_task;.*?"
        r"state_\s*=\s*TS::STATE_RUNNING;.*?"
        r"nextWaypoint\(\);",
        source,
        re.S,
    )
    assert "'semantic_routes_enabled': True" in launch
    assert "'semantic_routes_required': False" in launch


def test_semantic_route_preserves_target_arrival_actions_only_on_final_route_point():
    source = SOURCE.read_text(encoding="utf-8")

    assert "const auto target_actions = target.actions_on_arrival;" in source
    assert "route_wp.actions_on_arrival.clear();" in source
    assert "expanded.back().actions_on_arrival = target_actions;" in source
    assert "skip_duplicate_start" in source


def test_semantic_route_falls_back_when_optional_and_rejects_when_required():
    source = SOURCE.read_text(encoding="utf-8")

    assert "semantic_routes_required_" in source
    assert "semantic route unavailable; using original waypoints" in source
    assert "semantic route required but unavailable" in source
    assert re.search(
        r"if \(semantic_routes_required_\).*?return false;.*?"
        r"detail = \"semantic route unavailable; using original waypoints",
        source,
        re.S,
    )
