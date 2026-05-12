// Task scheduler node. Walks waypoints, drives Nav2's NavigateToPose action
// for motion, runs arrival actions via ActionDispatcher, handles failure
// policy (retry / skip / abort).
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "agv_msgs/msg/task.hpp"
#include "agv_msgs/msg/task_status.hpp"
#include "agv_msgs/msg/waypoint.hpp"
#include "agv_msgs/srv/start_task.hpp"
#include "agv_msgs/srv/cancel_task.hpp"
#include "agv_msgs/srv/list_tasks.hpp"

#include "agv_task/task_loader.h"
#include "agv_task/action_dispatcher.h"

#include <ament_index_cpp/get_package_share_directory.hpp>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <memory>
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
        goal_frame_           = get_parameter("goal_frame").as_string();
        nav_action_name_      = get_parameter("nav_action").as_string();
        nav_server_wait_sec_  = get_parameter("nav_server_wait_sec").as_double();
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
            [this](geometry_msgs::msg::Pose2D::SharedPtr m) { pose_ = *m; });

        pub_status_ = create_publisher<TS>("task_status", 10);

        srv_start_ = create_service<agv_msgs::srv::StartTask>("start_task",
            std::bind(&TaskManagerNode::onStart, this,
                      std::placeholders::_1, std::placeholders::_2));
        srv_cancel_ = create_service<agv_msgs::srv::CancelTask>("cancel_task",
            std::bind(&TaskManagerNode::onCancel, this,
                      std::placeholders::_1, std::placeholders::_2));
        srv_list_ = create_service<agv_msgs::srv::ListTasks>("list_tasks",
            std::bind(&TaskManagerNode::onList, this,
                      std::placeholders::_1, std::placeholders::_2));

        dispatcher_ = std::make_unique<agv::task::ActionDispatcher>(this);
        nav_client_ = rclcpp_action::create_client<NavigateToPose>(this, nav_action_name_);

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
        active_  = req->task;
        wp_idx_  = -1;
        ac_idx_  = -1;
        retries_ = 0;
        nav_retries_ = 0;
        loops_done_ = 0;
        state_   = TS::STATE_RUNNING;
        resp->accepted = true;
        resp->detail   = "task started";
        RCLCPP_INFO(get_logger(), "Start task: %s (%zu wp)",
                    active_.name.c_str(), active_.waypoints.size());
        nextWaypoint();
    }

    void onCancel(const agv_msgs::srv::CancelTask::Request::SharedPtr,
                  agv_msgs::srv::CancelTask::Response::SharedPtr resp) {
        if (state_ != TS::STATE_RUNNING && state_ != TS::STATE_PAUSED) {
            resp->accepted = false;
            resp->detail   = "no active task";
            return;
        }
        if (dispatcher_) dispatcher_->cancel();
        cancelActiveNavGoal();
        state_ = TS::STATE_CANCELLED;
        RCLCPP_INFO(get_logger(), "Task cancelled");
        resp->accepted = true;
        resp->detail   = "cancelled";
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
        }
        pub_status_->publish(m);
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
            state_ = TS::STATE_SUCCEEDED;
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
        auto wait = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::duration<double>(nav_server_wait_sec_));
        if (!nav_client_->wait_for_action_server(wait)) {
            failNavRetryOrAbort(
                "nav2 NavigateToPose action server unavailable "
                "(call /start_navigation first)");
            return;
        }

        NavigateToPose::Goal goal;
        goal.pose.header.stamp = now();
        goal.pose.header.frame_id = goal_frame_;
        goal.pose.pose.position.x = wp.pose.x;
        goal.pose.pose.position.y = wp.pose.y;
        goal.pose.pose.position.z = 0.0;
        goal.pose.pose.orientation.z = std::sin(wp.pose.theta * 0.5);
        goal.pose.pose.orientation.w = std::cos(wp.pose.theta * 0.5);

        rclcpp_action::Client<NavigateToPose>::SendGoalOptions opts;
        opts.goal_response_callback = [this](const NavGoalHandle::SharedPtr& gh) {
            if (!gh) {
                RCLCPP_WARN(get_logger(), "Nav2 rejected goal");
                failNavRetryOrAbort("nav2 rejected goal");
                return;
            }
            active_nav_goal_ = gh;
            RCLCPP_INFO(get_logger(), "Nav2 accepted goal for wp[%d]", wp_idx_);
        };
        opts.feedback_callback = [this](
                NavGoalHandle::SharedPtr,
                const std::shared_ptr<const NavigateToPose::Feedback> fb) {
            // Surface distance-remaining as the latest detail line; lets
            // the UI show "1.4 m left" without binding the Nav2 feedback
            // topic directly.
            last_nav_distance_remaining_ = fb->distance_remaining;
        };
        opts.result_callback = [this](const NavGoalHandle::WrappedResult& result) {
            active_nav_goal_.reset();
            last_nav_distance_remaining_ = 0.0f;
            if (state_ != TS::STATE_RUNNING) return;
            switch (result.code) {
                case rclcpp_action::ResultCode::SUCCEEDED:
                    onWaypointArrived();
                    break;
                case rclcpp_action::ResultCode::CANCELED:
                    RCLCPP_INFO(get_logger(), "Nav goal canceled");
                    break;
                case rclcpp_action::ResultCode::ABORTED:
                default:
                    failNavRetryOrAbort("nav2 aborted goal");
                    break;
            }
        };
        nav_client_->async_send_goal(goal, opts);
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
            auto t = create_wall_timer(std::chrono::milliseconds(1000),
                [this]() {
                    if (state_ != TS::STATE_RUNNING) return;
                    if (wp_idx_ < 0 || wp_idx_ >= (int)active_.waypoints.size()) return;
                    sendNavGoal(active_.waypoints[wp_idx_]);
                });
            oneshots_.push_back(t);
            if (oneshots_.size() > 16) oneshots_.erase(oneshots_.begin());
            return;
        }
        if (active_.on_fail == TaskMsg::FAIL_SKIP) {
            RCLCPP_WARN(get_logger(), "Skip wp[%d] after nav fail", wp_idx_);
            nav_retries_ = 0;
            nextWaypoint();
            return;
        }
        state_ = TS::STATE_FAILED;
    }

    void cancelActiveNavGoal() {
        if (!nav_client_ || !active_nav_goal_) return;
        try {
            nav_client_->async_cancel_goal(active_nav_goal_);
        } catch (const std::exception& e) {
            RCLCPP_WARN(get_logger(), "cancel_goal failed: %s", e.what());
        }
        active_nav_goal_.reset();
    }

    void onWaypointArrived() {
        RCLCPP_INFO(get_logger(), "Arrived at wp[%d]", wp_idx_);
        ac_idx_ = -1;
        nav_retries_ = 0;
        nextAction();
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
                    state_ = TS::STATE_FAILED;
                    return;
                }
            }
        } else {
            retries_ = 0;
        }
        nextAction();
    }

    rclcpp::Subscription<geometry_msgs::msg::Pose2D>::SharedPtr sub_pose_;
    rclcpp::Publisher<TS>::SharedPtr pub_status_;
    rclcpp::Service<agv_msgs::srv::StartTask>::SharedPtr  srv_start_;
    rclcpp::Service<agv_msgs::srv::CancelTask>::SharedPtr srv_cancel_;
    rclcpp::Service<agv_msgs::srv::ListTasks>::SharedPtr  srv_list_;
    rclcpp::TimerBase::SharedPtr status_timer_;
    std::vector<rclcpp::TimerBase::SharedPtr> oneshots_;
    std::unique_ptr<agv::task::ActionDispatcher> dispatcher_;

    rclcpp_action::Client<NavigateToPose>::SharedPtr nav_client_;
    NavGoalHandle::SharedPtr active_nav_goal_;
    std::string goal_frame_;
    std::string nav_action_name_;
    double nav_server_wait_sec_{5.0};
    int nav_retries_{0};
    float last_nav_distance_remaining_{0.0f};

    geometry_msgs::msg::Pose2D pose_;
    std::vector<agv_msgs::msg::Task> tasks_;
    agv_msgs::msg::Task active_;
    uint8_t state_{TS::STATE_IDLE};
    int wp_idx_{-1}, ac_idx_{-1}, retries_{0}, loops_done_{0};
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<TaskManagerNode>());
    rclcpp::shutdown();
    return 0;
}
