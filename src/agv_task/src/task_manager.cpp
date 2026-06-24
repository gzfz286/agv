// Task scheduler node. Walks waypoints, drives Nav2's NavigateToPose action
// for motion, runs arrival actions via ActionDispatcher, handles failure
// policy (retry / skip / abort).
#include "rclcpp/rclcpp.hpp"
#include "rclcpp/executors/multi_threaded_executor.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "geometry_msgs/msg/transform_stamped.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"
#include "tf2/exceptions.h"
#include "tf2/time.h"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"
#include "agv_msgs/msg/task.hpp"
#include "agv_msgs/msg/task_status.hpp"
#include "agv_msgs/msg/waypoint.hpp"
#include "agv_msgs/srv/start_task.hpp"
#include "agv_msgs/srv/cancel_task.hpp"
#include "agv_msgs/srv/list_tasks.hpp"
#include "agv_msgs/srv/continue_task.hpp"
#include "agv_msgs/srv/plan_route.hpp"

#include "agv_task/task_loader.h"
#include "agv_task/action_dispatcher.h"

#include <ament_index_cpp/get_package_share_directory.hpp>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <future>
#include <memory>
#include <regex>
#include <string>
#include <vector>

using TS = agv_msgs::msg::TaskStatus;
using NavigateToPose = nav2_msgs::action::NavigateToPose;
using NavGoalHandle = rclcpp_action::ClientGoalHandle<NavigateToPose>;

class TaskManagerNode : public rclcpp::Node {
public:
    TaskManagerNode() : Node("task_manager") {
        declare_parameter<std::string>("tasks_yaml", "");
        declare_parameter<std::string>("goal_frame", "map");
        declare_parameter<std::string>("nav_action", "navigate_to_pose");
        declare_parameter<double>("nav_server_wait_sec", 5.0);
        declare_parameter<double>("start_navigation_timeout_sec", 25.0);
        declare_parameter<double>("final_yaw_tolerance_rad", M_PI / 12.0);
        declare_parameter<double>("final_yaw_timeout_sec", 8.0);
        declare_parameter<double>("final_yaw_kp", 1.2);
        declare_parameter<double>("final_yaw_min_omega_rps", 0.08);
        declare_parameter<double>("final_yaw_max_omega_rps", 0.35);
        declare_parameter<bool>("semantic_routes_enabled", false);
        declare_parameter<bool>("semantic_routes_required", false);
        declare_parameter<double>("semantic_route_service_timeout_sec", 1.0);
        goal_frame_           = get_parameter("goal_frame").as_string();
        nav_action_name_      = get_parameter("nav_action").as_string();
        nav_server_wait_sec_  = get_parameter("nav_server_wait_sec").as_double();
        start_navigation_timeout_sec_ =
            get_parameter("start_navigation_timeout_sec").as_double();
        final_yaw_tolerance_rad_ = get_parameter("final_yaw_tolerance_rad").as_double();
        final_yaw_timeout_sec_   = get_parameter("final_yaw_timeout_sec").as_double();
        final_yaw_kp_            = get_parameter("final_yaw_kp").as_double();
        final_yaw_min_omega_rps_ = get_parameter("final_yaw_min_omega_rps").as_double();
        final_yaw_max_omega_rps_ = get_parameter("final_yaw_max_omega_rps").as_double();
        semantic_routes_enabled_ = get_parameter("semantic_routes_enabled").as_bool();
        semantic_routes_required_ = get_parameter("semantic_routes_required").as_bool();
        semantic_route_service_timeout_sec_ =
            get_parameter("semantic_route_service_timeout_sec").as_double();
        std::string yaml = get_parameter("tasks_yaml").as_string();
        if (yaml.empty()) {
            try {
                auto share = ament_index_cpp::get_package_share_directory("agv_task");
                yaml = share + "/config/tasks.yaml";
            } catch (...) { yaml = "config/tasks.yaml"; }
        }
        if (std::filesystem::exists(yaml)) {
            tasks_ = agv::task::TaskLoader::loadFromYaml(yaml);
            RCLCPP_INFO(get_logger(), "Loaded %zu tasks from %s",
                        tasks_.size(), yaml.c_str());
        } else {
            RCLCPP_WARN(get_logger(), "tasks.yaml not found at %s", yaml.c_str());
        }

        sub_pose_ = create_subscription<geometry_msgs::msg::Pose2D>(
            "robot_pose", 10,
            [this](geometry_msgs::msg::Pose2D::SharedPtr m) {
                pose_ = *m;
                have_pose_ = true;
            });

        pub_status_ = create_publisher<TS>("task_status", 10);
        pub_cmdvel_ = create_publisher<geometry_msgs::msg::Twist>("cmd_vel_nav", 10);

        srv_start_ = create_service<agv_msgs::srv::StartTask>("start_task",
            std::bind(&TaskManagerNode::onStart, this,
                      std::placeholders::_1, std::placeholders::_2));
        srv_cancel_ = create_service<agv_msgs::srv::CancelTask>("cancel_task",
            std::bind(&TaskManagerNode::onCancel, this,
                      std::placeholders::_1, std::placeholders::_2));
        srv_list_ = create_service<agv_msgs::srv::ListTasks>("list_tasks",
            std::bind(&TaskManagerNode::onList, this,
                      std::placeholders::_1, std::placeholders::_2));
        srv_continue_ = create_service<agv_msgs::srv::ContinueTask>("continue_task",
            std::bind(&TaskManagerNode::onContinue, this,
                      std::placeholders::_1, std::placeholders::_2));

        dispatcher_ = std::make_unique<agv::task::ActionDispatcher>(this);
        nav_client_ = rclcpp_action::create_client<NavigateToPose>(this, nav_action_name_);
        cli_wheel_enable_ = create_client<std_srvs::srv::SetBool>("wheel_set_enable");
        nav_start_callback_group_ =
            create_callback_group(rclcpp::CallbackGroupType::Reentrant);
        cli_start_navigation_ = create_client<std_srvs::srv::Trigger>(
            "start_navigation", rmw_qos_profile_services_default,
            nav_start_callback_group_);
        route_callback_group_ =
            create_callback_group(rclcpp::CallbackGroupType::Reentrant);
        cli_plan_route_ = create_client<agv_msgs::srv::PlanRoute>("plan_route",
            rmw_qos_profile_services_default, route_callback_group_);
        tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
        tf_listener_ = std::make_unique<tf2_ros::TransformListener>(*tf_buffer_);

        status_timer_ = create_wall_timer(std::chrono::milliseconds(500),
            std::bind(&TaskManagerNode::publishStatus, this));

        RCLCPP_INFO(get_logger(),
            "task_manager ready. /start_task /cancel_task /list_tasks "
            "(nav action='%s', frame='%s')",
            nav_action_name_.c_str(), goal_frame_.c_str());
    }

private:
    void onList(const agv_msgs::srv::ListTasks::Request::SharedPtr,
                agv_msgs::srv::ListTasks::Response::SharedPtr resp) {
        resp->tasks = tasks_;
    }

    void onStart(const agv_msgs::srv::StartTask::Request::SharedPtr req,
                 agv_msgs::srv::StartTask::Response::SharedPtr resp) {
        if (state_ == TS::STATE_RUNNING) {
            resp->accepted = false;
            resp->detail   = "task already running";
            return;
        }
        auto prepared_task = req->task;
        std::string semantic_route_detail;
        if (!prepareSemanticRouteIfEnabled(prepared_task, semantic_route_detail)) {
            resp->accepted = false;
            resp->detail = semantic_route_detail;
            return;
        }
        active_  = prepared_task;
        wp_idx_  = -1;
        ac_idx_  = -1;
        retries_ = 0;
        nav_retries_ = 0;
        loops_done_ = 0;
        terminal_detail_.clear();
        clearRetryTimers();
        clearFinalYawAdjustment();
        state_   = TS::STATE_RUNNING;
        resp->accepted = true;
        resp->detail = semantic_route_detail.empty()
            ? "task started"
            : "task started; " + semantic_route_detail;
        RCLCPP_INFO(get_logger(), "Start task: %s (%zu wp)",
                    active_.name.c_str(), active_.waypoints.size());
        nextWaypoint();
    }

    void onCancel(const agv_msgs::srv::CancelTask::Request::SharedPtr,
                  agv_msgs::srv::CancelTask::Response::SharedPtr resp) {
        const bool active = state_ == TS::STATE_RUNNING || state_ == TS::STATE_PAUSED;
        const bool already_stopped = state_ == TS::STATE_SUCCEEDED ||
                                     state_ == TS::STATE_FAILED ||
                                     state_ == TS::STATE_CANCELLED;
        if (!active && !already_stopped) {
            resp->accepted = false;
            resp->detail   = "no active task";
            return;
        }
        if (already_stopped) {
            stopBaseAndReleaseWheels();
            resp->accepted = true;
            resp->detail = "task already stopped";
            return;
        }
        if (dispatcher_) dispatcher_->cancel();
        finishTask(TS::STATE_CANCELLED, "cancelled");
        RCLCPP_INFO(get_logger(), "Task cancelled");
        resp->accepted = true;
        resp->detail   = "cancelled";
    }

    void onContinue(const agv_msgs::srv::ContinueTask::Request::SharedPtr req,
                    agv_msgs::srv::ContinueTask::Response::SharedPtr resp) {
        if (state_ != TS::STATE_PAUSED) {
            resp->accepted = false;
            resp->detail = "task is not waiting for confirmation";
            return;
        }
        if (!req->task_id.empty() && req->task_id != active_.id) {
            resp->accepted = false;
            resp->detail = "task_id mismatch";
            return;
        }
        state_ = TS::STATE_RUNNING;
        if (!dispatcher_ || !dispatcher_->confirmWait()) {
            state_ = TS::STATE_PAUSED;
            resp->accepted = false;
            resp->detail = "no wait-confirm action is active";
            return;
        }
        resp->accepted = true;
        resp->detail = "confirmed";
    }

    void publishStatus() {
        TS m;
        m.task_id = active_.id;
        m.state   = state_;
        m.current_waypoint_index = wp_idx_;
        m.current_action_index   = ac_idx_;
        m.stamp = now();
        if (wp_idx_ >= 0 && wp_idx_ < (int)active_.waypoints.size()) {
            const auto& wp = active_.waypoints[wp_idx_];
            float total = active_.waypoints.size() ? float(active_.waypoints.size()) : 1.f;
            m.progress = (wp_idx_ + 0.5f) / total;
            if (ac_idx_ >= 0 && ac_idx_ < (int)wp.actions_on_arrival.size()) {
                m.current_action_name = wp.actions_on_arrival[ac_idx_].name;
            }
        }
        if (active_nav_goal_ && last_nav_distance_remaining_ > 0.0f) {
            char buf[64];
            std::snprintf(buf, sizeof(buf), "navigating, %.2f m left",
                          last_nav_distance_remaining_);
            m.detail = buf;
        } else if (final_yaw_adjusting_) {
            char buf[64];
            std::snprintf(buf, sizeof(buf), "aligning yaw, %.1f deg left",
                          std::fabs(final_yaw_error_rad_) * 180.0 / M_PI);
            m.detail = buf;
        } else if (state_ != TS::STATE_RUNNING && !terminal_detail_.empty()) {
            m.detail = terminal_detail_;
        }
        pub_status_->publish(m);
    }

    static double normalizeAngle(double a) {
        return std::atan2(std::sin(a), std::cos(a));
    }

    static double angleDistance(double a, double b) {
        return std::fabs(normalizeAngle(a - b));
    }

    static double yawFromQuaternion(const geometry_msgs::msg::Quaternion& q) {
        const double siny_cosp = 2.0 * (q.w * q.z + q.x * q.y);
        const double cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z);
        return std::atan2(siny_cosp, cosy_cosp);
    }

    bool lookupMapPose(geometry_msgs::msg::Pose2D& pose) {
        if (!tf_buffer_) return false;
        try {
            auto tfm = tf_buffer_->lookupTransform(
                "map", "base_link", tf2::TimePointZero,
                tf2::durationFromSec(0.02));
            pose.x = tfm.transform.translation.x;
            pose.y = tfm.transform.translation.y;
            pose.theta = yawFromQuaternion(tfm.transform.rotation);
            return true;
        } catch (const tf2::TransformException& e) {
            RCLCPP_WARN_THROTTLE(
                get_logger(), *get_clock(), 2000,
                "map->base_link unavailable for final yaw adjustment: %s",
                e.what());
            return false;
        }
    }

    double effectiveFinalYawTolerance(const agv_msgs::msg::Waypoint& wp) const {
        if (!std::isfinite(final_yaw_tolerance_rad_) || final_yaw_tolerance_rad_ <= 0.0) {
            return M_PI / 12.0;
        }
        if (!std::isfinite(wp.heading_tolerance_rad) || wp.heading_tolerance_rad <= 0.0) {
            return final_yaw_tolerance_rad_;
        }
        return std::min(wp.heading_tolerance_rad, final_yaw_tolerance_rad_);
    }

    bool isWithinWaypointTolerance(const agv_msgs::msg::Waypoint& wp) const {
        if (!have_pose_) return false;
        const double dx = pose_.x - wp.pose.x;
        const double dy = pose_.y - wp.pose.y;
        const double dist = std::hypot(dx, dy);
        const double heading_err = angleDistance(pose_.theta, wp.pose.theta);
        return dist <= wp.position_tolerance_m &&
               heading_err <= wp.heading_tolerance_rad;
    }

    struct SemanticRouteWaypoint {
        std::string id;
        agv_msgs::msg::Waypoint waypoint;
    };

    static std::string semanticNodeId(const agv_msgs::msg::Waypoint& wp) {
        return wp.name;
    }

    static std::vector<SemanticRouteWaypoint> parseRouteWaypoints(
            const std::string& route_json) {
        std::vector<SemanticRouteWaypoint> points;
        const std::regex waypoint_pattern(
            R"route(\{\s*"id"\s*:\s*"([^"]+)"\s*,\s*"name"\s*:\s*"([^"]*)"\s*,\s*"type"\s*:\s*"([^"]*)"\s*,\s*"pose"\s*:\s*\{\s*"x"\s*:\s*([-+0-9.eE]+)\s*,\s*"y"\s*:\s*([-+0-9.eE]+)\s*,\s*"theta"\s*:\s*([-+0-9.eE]+)\s*\}\s*,\s*"position_tolerance_m"\s*:\s*([-+0-9.eE]+)\s*,\s*"heading_tolerance_rad"\s*:\s*([-+0-9.eE]+)\s*\})route");
        for (auto it = std::sregex_iterator(route_json.begin(), route_json.end(), waypoint_pattern);
             it != std::sregex_iterator(); ++it) {
            try {
                SemanticRouteWaypoint point;
                point.id = (*it)[1].str();
                point.waypoint.name = point.id;
                point.waypoint.pose.x = std::stod((*it)[4].str());
                point.waypoint.pose.y = std::stod((*it)[5].str());
                point.waypoint.pose.theta = std::stod((*it)[6].str());
                point.waypoint.position_tolerance_m = std::stod((*it)[7].str());
                point.waypoint.heading_tolerance_rad = std::stod((*it)[8].str());
                points.push_back(point);
            } catch (const std::exception&) {
                points.clear();
                return points;
            }
        }
        return points;
    }

    bool handleSemanticRouteUnavailable(
            const std::string& error, std::string& detail) const {
        if (semantic_routes_required_) {
            detail = "semantic route required but unavailable: " + error;
            return false;
        }
        detail = "semantic route unavailable; using original waypoints: " + error;
        return true;
    }

    bool requestPlanRoute(const std::string& map_id,
                          const std::string& start_id,
                          const std::string& goal_id,
                          std::string& route_json,
                          std::string& error) {
        if (!cli_plan_route_) {
            error = "plan_route client not initialized";
            return false;
        }
        auto wait = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::duration<double>(semantic_route_service_timeout_sec_));
        if (!cli_plan_route_->wait_for_service(wait)) {
            error = "plan_route service unavailable";
            return false;
        }

        auto req = std::make_shared<agv_msgs::srv::PlanRoute::Request>();
        req->map_id = map_id;
        req->start_id = start_id;
        req->goal_id = goal_id;
        auto future = cli_plan_route_->async_send_request(req);
        if (future.wait_for(wait) != std::future_status::ready) {
            error = "plan_route service timeout";
            return false;
        }

        try {
            auto resp = future.get();
            if (!resp->success) {
                error = resp->detail.empty() ? "route manager rejected route" : resp->detail;
                return false;
            }
            route_json = resp->route_json;
            return true;
        } catch (const std::exception& e) {
            error = e.what();
            return false;
        }
    }

    static void appendRouteWaypoints(
            std::vector<agv_msgs::msg::Waypoint>& expanded,
            const std::vector<SemanticRouteWaypoint>& route_points,
            const agv_msgs::msg::Waypoint& target) {
        const auto target_actions = target.actions_on_arrival;
        const size_t before_append = expanded.size();
        const bool skip_duplicate_start = !expanded.empty();
        for (size_t i = 0; i < route_points.size(); ++i) {
            if (skip_duplicate_start && i == 0 &&
                route_points[i].id == semanticNodeId(expanded.back())) {
                continue;
            }
            auto route_wp = route_points[i].waypoint;
            route_wp.actions_on_arrival.clear();
            expanded.push_back(route_wp);
        }
        if (expanded.size() == before_append) {
            auto route_wp = target;
            route_wp.actions_on_arrival.clear();
            expanded.push_back(route_wp);
        }
        expanded.back().name = target.name.empty() ? expanded.back().name : target.name;
        expanded.back().actions_on_arrival = target_actions;
    }

    bool prepareSemanticRouteIfEnabled(
            agv_msgs::msg::Task& task, std::string& detail) {
        detail.clear();
        if (!semantic_routes_enabled_ || task.waypoints.size() < 2) {
            return true;
        }

        std::vector<agv_msgs::msg::Waypoint> expanded;
        expanded.reserve(task.waypoints.size());
        expanded.push_back(task.waypoints.front());

        for (size_t i = 1; i < task.waypoints.size(); ++i) {
            const auto& target = task.waypoints[i];
            const std::string start_id = semanticNodeId(expanded.back());
            const std::string goal_id = semanticNodeId(target);
            if (start_id.empty() || goal_id.empty()) {
                return handleSemanticRouteUnavailable(
                    "waypoint name is required as semantic route node id", detail);
            }

            std::string route_json;
            std::string error;
            if (!requestPlanRoute(task.map_id, start_id, goal_id, route_json, error)) {
                return handleSemanticRouteUnavailable(error, detail);
            }

            auto route_points = parseRouteWaypoints(route_json);
            if (route_points.empty()) {
                return handleSemanticRouteUnavailable("plan_route returned no waypoints", detail);
            }
            appendRouteWaypoints(expanded, route_points, target);
        }

        task.waypoints = expanded;
        detail = "semantic route expanded to " +
                 std::to_string(task.waypoints.size()) + " waypoints";
        RCLCPP_INFO(get_logger(), "%s", detail.c_str());
        return true;
    }

    void nextWaypoint() {
        if (state_ != TS::STATE_RUNNING) return;
        wp_idx_++;
        ac_idx_ = -1;

        if (wp_idx_ >= (int)active_.waypoints.size()) {
            // Loop or finish
            using TaskMsg = agv_msgs::msg::Task;
            if (active_.mode == TaskMsg::MODE_CRUISE) {
                loops_done_++;
                int target = active_.cruise_loops;
                if (target == 0 || loops_done_ < target) {
                    wp_idx_ = -1;
                    nextWaypoint();
                    return;
                }
            }
            finishTask(TS::STATE_SUCCEEDED, "completed");
            RCLCPP_INFO(get_logger(), "Task '%s' completed", active_.name.c_str());
            return;
        }

        const auto& wp = active_.waypoints[wp_idx_];
        RCLCPP_INFO(get_logger(),
            "Navigating to wp[%d]: %s (%.2f, %.2f, yaw=%.2f) tol=%.2fm/%.2frad",
            wp_idx_, wp.name.c_str(), wp.pose.x, wp.pose.y, wp.pose.theta,
            wp.position_tolerance_m, wp.heading_tolerance_rad);
        sendNavGoal(wp);
    }

    // -------- Nav2 NavigateToPose action client -------------------------

    void sendNavGoal(const agv_msgs::msg::Waypoint& wp) {
        if (!nav_client_) {
            failNavRetryOrAbort("nav action client not initialized");
            return;
        }
        if (!ensureNavigationStackReady()) {
            failNavRetryOrAbort("navigation stack not ready");
            return;
        }
        auto wait = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::duration<double>(nav_server_wait_sec_));
        if (!nav_client_->wait_for_action_server(wait)) {
            failNavRetryOrAbort(
                "nav2 NavigateToPose action server unavailable "
                "(call /start_navigation first)");
            return;
        }
        setWheelsEnabled(true);

        NavigateToPose::Goal goal;
        goal.pose.header.stamp = now();
        goal.pose.header.frame_id = goal_frame_;
        goal.pose.pose.position.x = wp.pose.x;
        goal.pose.pose.position.y = wp.pose.y;
        goal.pose.pose.position.z = 0.0;
        goal.pose.pose.orientation.z = std::sin(wp.pose.theta * 0.5);
        goal.pose.pose.orientation.w = std::cos(wp.pose.theta * 0.5);

        const int goal_generation = ++nav_goal_generation_;
        rclcpp_action::Client<NavigateToPose>::SendGoalOptions opts;
        opts.goal_response_callback = [this, goal_generation](const NavGoalHandle::SharedPtr& gh) {
            if (goal_generation != nav_goal_generation_) return;
            if (!gh) {
                RCLCPP_WARN(get_logger(), "Nav2 rejected goal");
                failNavRetryOrAbort("nav2 rejected goal");
                return;
            }
            active_nav_goal_ = gh;
            RCLCPP_INFO(get_logger(), "Nav2 accepted goal for wp[%d]", wp_idx_);
        };
        opts.feedback_callback = [this, goal_generation](
                NavGoalHandle::SharedPtr,
                const std::shared_ptr<const NavigateToPose::Feedback> fb) {
            if (goal_generation != nav_goal_generation_) return;
            // Surface distance-remaining as the latest detail line; lets
            // the UI show "1.4 m left" without binding the Nav2 feedback
            // topic directly.
            last_nav_distance_remaining_ = fb->distance_remaining;
        };
        opts.result_callback = [this, goal_generation](const NavGoalHandle::WrappedResult& result) {
            if (goal_generation != nav_goal_generation_) return;
            active_nav_goal_.reset();
            last_nav_distance_remaining_ = 0.0f;
            if (state_ != TS::STATE_RUNNING) return;
            switch (result.code) {
                case rclcpp_action::ResultCode::SUCCEEDED:
                    startFinalYawAdjustment();
                    break;
                case rclcpp_action::ResultCode::CANCELED:
                    RCLCPP_INFO(get_logger(), "Nav goal canceled");
                    break;
                case rclcpp_action::ResultCode::ABORTED:
                default:
                    if (wp_idx_ >= 0 && wp_idx_ < (int)active_.waypoints.size() &&
                        isWithinWaypointTolerance(active_.waypoints[wp_idx_])) {
                        RCLCPP_WARN(get_logger(),
                            "Nav2 aborted goal inside waypoint tolerance; treating wp[%d] as arrived",
                            wp_idx_);
                        startFinalYawAdjustment();
                    } else {
                        failNavRetryOrAbort("nav2 aborted goal");
                    }
                    break;
            }
        };
        nav_client_->async_send_goal(goal, opts);
    }

    bool ensureNavigationStackReady() {
        if (!cli_start_navigation_) {
            RCLCPP_WARN(get_logger(), "start_navigation client not initialized");
            return false;
        }
        const auto timeout = std::chrono::duration<double>(
            start_navigation_timeout_sec_);
        if (!cli_start_navigation_->wait_for_service(timeout)) {
            RCLCPP_WARN(get_logger(), "start_navigation service unavailable");
            return false;
        }

        auto req = std::make_shared<std_srvs::srv::Trigger::Request>();
        auto future = cli_start_navigation_->async_send_request(req);
        const auto deadline = std::chrono::steady_clock::now() + timeout;
        while (rclcpp::ok()) {
            if (state_ != TS::STATE_RUNNING) return false;
            if (future.wait_for(std::chrono::milliseconds(100)) ==
                std::future_status::ready) {
                break;
            }
            if (std::chrono::steady_clock::now() >= deadline) {
                RCLCPP_WARN(get_logger(), "start_navigation service timed out");
                return false;
            }
        }
        if (!rclcpp::ok()) return false;

        try {
            auto resp = future.get();
            if (!resp->success) {
                RCLCPP_WARN(get_logger(), "start_navigation failed: %s",
                            resp->message.c_str());
                return false;
            }
            return true;
        } catch (const std::exception& e) {
            RCLCPP_WARN(get_logger(), "start_navigation exception: %s", e.what());
            return false;
        }
    }

    void failNavRetryOrAbort(const std::string& reason) {
        using TaskMsg = agv_msgs::msg::Task;
        RCLCPP_WARN(get_logger(), "Nav failed: %s", reason.c_str());
        if (state_ != TS::STATE_RUNNING) return;
        if (active_.on_fail == TaskMsg::FAIL_RETRY &&
            nav_retries_ < active_.max_retries) {
            nav_retries_++;
            RCLCPP_WARN(get_logger(), "Nav retry %d/%d for wp[%d]",
                        nav_retries_, active_.max_retries, wp_idx_);
            // Re-send the same waypoint after a small backoff.
            auto retry_timer_fired = std::make_shared<bool>(false);
            auto t = create_wall_timer(std::chrono::milliseconds(1000),
                [this, retry_timer_fired]() {
                    if (*retry_timer_fired) return;
                    *retry_timer_fired = true;
                    clearRetryTimers();
                    if (state_ != TS::STATE_RUNNING) return;
                    if (wp_idx_ < 0 || wp_idx_ >= (int)active_.waypoints.size()) return;
                    sendNavGoal(active_.waypoints[wp_idx_]);
                });
            retry_timers_.push_back(t);
            if (retry_timers_.size() > 16) retry_timers_.erase(retry_timers_.begin());
            return;
        }
        if (active_.on_fail == TaskMsg::FAIL_SKIP) {
            RCLCPP_WARN(get_logger(), "Skip wp[%d] after nav fail", wp_idx_);
            nav_retries_ = 0;
            clearRetryTimers();
            nextWaypoint();
            return;
        }
        clearRetryTimers();
        finishTask(TS::STATE_FAILED, reason.c_str());
    }

    void cancelActiveNavGoal() {
        ++nav_goal_generation_;
        if (!nav_client_ || !active_nav_goal_) return;
        try {
            nav_client_->async_cancel_goal(active_nav_goal_);
        } catch (const std::exception& e) {
            RCLCPP_WARN(get_logger(), "cancel_goal failed: %s", e.what());
        }
        active_nav_goal_.reset();
    }

    void startFinalYawAdjustment() {
        if (state_ != TS::STATE_RUNNING) return;
        if (wp_idx_ < 0 || wp_idx_ >= (int)active_.waypoints.size()) {
            failNavRetryOrAbort("final yaw adjustment without active waypoint");
            return;
        }

        clearFinalYawAdjustment();
        final_yaw_adjusting_ = true;
        final_yaw_started_ = now();
        setWheelsEnabled(true);

        const auto& wp = active_.waypoints[wp_idx_];
        RCLCPP_INFO(get_logger(),
            "Final yaw adjustment for wp[%d]: target=%.2frad tol=%.2frad",
            wp_idx_, wp.pose.theta, effectiveFinalYawTolerance(wp));

        tickFinalYawAdjustment();
        if (!final_yaw_adjusting_) return;
        final_yaw_timer_ = create_wall_timer(
            std::chrono::milliseconds(50),
            std::bind(&TaskManagerNode::tickFinalYawAdjustment, this));
    }

    void tickFinalYawAdjustment() {
        if (!final_yaw_adjusting_) return;
        if (state_ != TS::STATE_RUNNING) {
            clearFinalYawAdjustment();
            return;
        }
        if (wp_idx_ < 0 || wp_idx_ >= (int)active_.waypoints.size()) {
            clearFinalYawAdjustment();
            failNavRetryOrAbort("final yaw adjustment lost waypoint");
            return;
        }

        const auto& wp = active_.waypoints[wp_idx_];
        const double elapsed = (now() - final_yaw_started_).seconds();
        geometry_msgs::msg::Pose2D map_pose;
        if (!lookupMapPose(map_pose)) {
            if (elapsed > final_yaw_timeout_sec_) {
                publishZeroVelocity();
                clearFinalYawAdjustment();
                failNavRetryOrAbort("final yaw map pose unavailable");
            }
            return;
        }

        final_yaw_error_rad_ = normalizeAngle(wp.pose.theta - map_pose.theta);
        const double abs_err = std::fabs(final_yaw_error_rad_);
        if (abs_err <= effectiveFinalYawTolerance(wp)) {
            publishZeroVelocity();
            RCLCPP_INFO(get_logger(),
                "final yaw aligned for wp[%d]: error=%.1fdeg",
                wp_idx_, abs_err * 180.0 / M_PI);
            clearFinalYawAdjustment();
            onWaypointArrived();
            return;
        }

        if (elapsed > final_yaw_timeout_sec_) {
            publishZeroVelocity();
            clearFinalYawAdjustment();
            failNavRetryOrAbort("final yaw adjustment timed out");
            return;
        }

        const double max_w = std::max(0.01, final_yaw_max_omega_rps_);
        const double min_w = std::clamp(final_yaw_min_omega_rps_, 0.0, max_w);
        double cmd_w = std::clamp(final_yaw_error_rad_ * final_yaw_kp_, -max_w, max_w);
        if (std::fabs(cmd_w) < min_w) {
            cmd_w = std::copysign(min_w, final_yaw_error_rad_);
        }
        geometry_msgs::msg::Twist cmd;
        cmd.angular.z = cmd_w;
        pub_cmdvel_->publish(cmd);
    }

    void clearFinalYawAdjustment() {
        final_yaw_adjusting_ = false;
        final_yaw_error_rad_ = 0.0;
        if (final_yaw_timer_) {
            final_yaw_timer_->cancel();
            final_yaw_timer_.reset();
        }
    }

    void onWaypointArrived() {
        RCLCPP_INFO(get_logger(), "Arrived at wp[%d]", wp_idx_);
        clearRetryTimers();
        publishZeroVelocity();
        setWheelsEnabled(false);
        ac_idx_ = -1;
        nav_retries_ = 0;
        nextAction();
    }

    void clearRetryTimers() {
        for (auto& timer : retry_timers_) {
            if (timer) timer->cancel();
        }
        retry_timers_.clear();
    }

    void nextAction() {
        if (state_ != TS::STATE_RUNNING) return;
        const auto& wp = active_.waypoints[wp_idx_];
        ac_idx_++;
        if (ac_idx_ >= (int)wp.actions_on_arrival.size()) {
            nextWaypoint();
            return;
        }
        const auto& a = wp.actions_on_arrival[ac_idx_];
        RCLCPP_INFO(get_logger(), "Action[%d/%zu] type=%d name=%s",
                    ac_idx_ + 1, wp.actions_on_arrival.size(), a.type, a.name.c_str());
        dispatcher_->execute(a, [this, a](bool ok, const std::string& detail) {
            onActionDone(ok, detail, a);
        });
        if (a.type == agv_msgs::msg::Action::TYPE_WAIT_CONFIRM) {
            state_ = TS::STATE_PAUSED;
        }
    }

    void onActionDone(bool ok, const std::string& detail, const agv_msgs::msg::Action& a) {
        RCLCPP_INFO(get_logger(), "Action result: %s (%s)",
                    ok ? "OK" : "FAIL", detail.c_str());
        if (!ok) {
            if (a.critical) {
                using TaskMsg = agv_msgs::msg::Task;
                if (active_.on_fail == TaskMsg::FAIL_RETRY && retries_ < active_.max_retries) {
                    retries_++;
                    RCLCPP_WARN(get_logger(), "Retry %d/%d for action %s",
                                retries_, active_.max_retries, a.name.c_str());
                    ac_idx_--; // re-execute same action
                } else if (active_.on_fail == TaskMsg::FAIL_SKIP) {
                    RCLCPP_WARN(get_logger(), "Skip waypoint after action fail");
                    nextWaypoint();
                    return;
                } else {
                    finishTask(TS::STATE_FAILED, detail.c_str());
                    return;
                }
            }
        } else {
            retries_ = 0;
        }
        nextAction();
    }

    void finishTask(uint8_t terminal_state, const char* reason) {
        clearRetryTimers();
        clearFinalYawAdjustment();
        cancelActiveNavGoal();
        last_nav_distance_remaining_ = 0.0f;
        stopBaseAndReleaseWheels();
        terminal_detail_ = reason ? reason : "";
        state_ = terminal_state;
        RCLCPP_INFO(get_logger(), "Task terminal state=%u (%s)",
                    terminal_state, reason ? reason : "");
    }

    void publishZeroVelocity() {
        if (!pub_cmdvel_) return;
        geometry_msgs::msg::Twist zero;
        pub_cmdvel_->publish(zero);
    }

    void stopBaseAndReleaseWheels() {
        publishZeroVelocity();
        setWheelsEnabled(false);
    }

    void setWheelsEnabled(bool enable) {
        if (!cli_wheel_enable_) return;
        if (!cli_wheel_enable_->service_is_ready()) {
            RCLCPP_WARN_THROTTLE(
                get_logger(), *get_clock(), 5000,
                "wheel_set_enable service not ready; cannot %s wheels",
                enable ? "enable" : "release");
            return;
        }
        auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
        req->data = enable;
        cli_wheel_enable_->async_send_request(
            req,
            [this, enable](rclcpp::Client<std_srvs::srv::SetBool>::SharedFuture future) {
                try {
                    auto resp = future.get();
                    if (!resp->success) {
                        RCLCPP_WARN(get_logger(), "wheel_set_enable(%s) failed: %s",
                                    enable ? "true" : "false",
                                    resp->message.c_str());
                    }
                } catch (const std::exception& e) {
                    RCLCPP_WARN(get_logger(), "wheel_set_enable(%s) exception: %s",
                                enable ? "true" : "false", e.what());
                }
            });
    }

    rclcpp::Subscription<geometry_msgs::msg::Pose2D>::SharedPtr sub_pose_;
    rclcpp::Publisher<TS>::SharedPtr pub_status_;
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr pub_cmdvel_;
    rclcpp::Service<agv_msgs::srv::StartTask>::SharedPtr  srv_start_;
    rclcpp::Service<agv_msgs::srv::CancelTask>::SharedPtr srv_cancel_;
    rclcpp::Service<agv_msgs::srv::ListTasks>::SharedPtr  srv_list_;
    rclcpp::Service<agv_msgs::srv::ContinueTask>::SharedPtr srv_continue_;
    rclcpp::TimerBase::SharedPtr status_timer_;
    std::vector<rclcpp::TimerBase::SharedPtr> retry_timers_;
    rclcpp::TimerBase::SharedPtr final_yaw_timer_;
    std::unique_ptr<agv::task::ActionDispatcher> dispatcher_;
    std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
    std::unique_ptr<tf2_ros::TransformListener> tf_listener_;

    rclcpp_action::Client<NavigateToPose>::SharedPtr nav_client_;
    rclcpp::CallbackGroup::SharedPtr nav_start_callback_group_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr cli_start_navigation_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr cli_wheel_enable_;
    rclcpp::CallbackGroup::SharedPtr route_callback_group_;
    rclcpp::Client<agv_msgs::srv::PlanRoute>::SharedPtr cli_plan_route_;
    NavGoalHandle::SharedPtr active_nav_goal_;
    std::string goal_frame_;
    std::string nav_action_name_;
    double nav_server_wait_sec_{5.0};
    double start_navigation_timeout_sec_{25.0};
    int nav_retries_{0};
    int nav_goal_generation_{0};
    float last_nav_distance_remaining_{0.0f};
    rclcpp::Time final_yaw_started_;
    double final_yaw_tolerance_rad_{M_PI / 12.0};
    double final_yaw_timeout_sec_{8.0};
    double final_yaw_kp_{1.2};
    double final_yaw_min_omega_rps_{0.08};
    double final_yaw_max_omega_rps_{0.35};
    double final_yaw_error_rad_{0.0};
    bool final_yaw_adjusting_{false};
    bool semantic_routes_enabled_{false};
    bool semantic_routes_required_{false};
    double semantic_route_service_timeout_sec_{1.0};

    geometry_msgs::msg::Pose2D pose_;
    bool have_pose_{false};
    std::vector<agv_msgs::msg::Task> tasks_;
    agv_msgs::msg::Task active_;
    std::string terminal_detail_;
    uint8_t state_{TS::STATE_IDLE};
    int wp_idx_{-1}, ac_idx_{-1}, retries_{0}, loops_done_{0};
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    auto node = std::make_shared<TaskManagerNode>();
    rclcpp::executors::MultiThreadedExecutor executor(rclcpp::ExecutorOptions(), 2);
    executor.add_node(node);
    executor.spin();
    rclcpp::shutdown();
    return 0;
}
