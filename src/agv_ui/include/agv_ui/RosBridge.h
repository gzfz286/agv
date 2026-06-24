#pragma once

#include <QObject>
#include <QJsonObject>
#include <QThread>
#include <atomic>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "nav_msgs/msg/occupancy_grid.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"
#include "agv_msgs/msg/battery_state.hpp"
#include "agv_msgs/msg/safety_state.hpp"
#include "agv_msgs/msg/denso_cabin_state.hpp"
#include "agv_msgs/msg/robot_mode.hpp"
#include "agv_msgs/msg/task_status.hpp"
#include "agv_msgs/msg/task.hpp"
#include "agv_msgs/msg/mcu_command.hpp"
#include "agv_msgs/srv/start_task.hpp"
#include "agv_msgs/srv/cancel_task.hpp"
#include "agv_msgs/srv/save_map.hpp"
#include "agv_msgs/srv/load_map.hpp"
#include "agv_msgs/srv/list_tasks.hpp"
#include "agv_msgs/srv/continue_task.hpp"
#include "agv_msgs/srv/set_nav_speed.hpp"
#include "agv_msgs/srv/mcu_rpc.hpp"
#include "agv_msgs/srv/set_dock_alignment_mode.hpp"
#include "agv_msgs/srv/set_depth_obstacle_mode.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_srvs/srv/trigger.hpp"
#include "std_srvs/srv/set_bool.hpp"

namespace agv::ui {

// Owns a rclcpp::Node that runs in a background thread. Subscriptions push
// data into AppState (which signals widgets via Qt::QueuedConnection).
// UI -> ROS commands are exposed as Qt slots.
class RosBridge : public QObject {
    Q_OBJECT
public:
    explicit RosBridge(QObject* parent = nullptr);
    ~RosBridge() override;

    void start(int argc, char** argv);
    void stop();

public slots:
    // High-level commands invoked by the UI
    void startTaskById(const QString& task_id);
    void startTask(const agv_msgs::msg::Task& task);
    void cancelTask(const QString& task_id);
    void continueTask(const QString& task_id);
    void requestEStop();
    void requestClearEStop();
    void requestReturnHome();
    void publishCmdVel(double v_mps, double omega_rps);
    void releaseManualCmdVel();
    void publishMcuCommand(uint8_t command, int param_int);
    void requestStartMapping();
    void requestStopMapping();
    void requestSaveMap(const QString& name);
    void requestLoadMap(const QString& path, bool force_reload = false);
    void requestStartNavigation();
    void requestStopNavigation();
    void requestNavigationSpeedProfile(const QString& profile);
    void requestReloadSemanticMap();
    void setDiagnosticsDebug(bool enabled);
    void setTofCollisionEnabled(bool enabled);
    void setPhoneRemoteEnabled(bool enabled);
    void setVisualDockingEnabled(bool enabled);
    void setDepthObstacleMode(const QString& mode);
    void setDockAlignmentMode(const QString& mode);
    void requestMcuRpc(const QString& request_json);
    void sendDensoRpc(const QString& device, const QString& op, int id = 0,
                      const QJsonObject& params = {});
    bool publishNavGoal(double world_x, double world_y, double yaw_rad = 0.0);
    void refreshTaskList();
    // Best-effort call to the wheel driver's /wheel_set_enable SetBool
    // service. ManualPage fires (true) on show, (false) on hide so the
    // servo only stays engaged while the operator is actively driving.
    void setWheelEnable(bool enable);

signals:
    void notification(const QString& level, const QString& message);
    void mappingStartResult(bool success, const QString& message);
    void mappingStopResult(bool success, const QString& message);
    void mapSaveResult(bool success, const QString& saved_path);
    void navigationStartResult(bool success, const QString& message);
    void diagnosticsModeChanged(const QString& mode);
    void diagnosticsModeSetResult(bool success, const QString& message);
    void tofCollisionEnabledChanged(bool enabled);
    void tofCollisionSetResult(bool success, const QString& message);
    void phoneRemoteEnabledChanged(bool enabled);
    void phoneRemoteSetResult(bool success, const QString& message);
    void visualDockingEnabledChanged(bool enabled);
    void visualDockingSetResult(bool success, const QString& message);
    void depthObstacleModeChanged(const QString& mode);
    void depthObstacleModeSetResult(bool success, const QString& message);
    void dockAlignmentModeChanged(const QString& mode);
    void dockAlignmentModeSetResult(bool success, const QString& message);
    void mcuRpcResult(bool success, const QString& response_json, const QString& detail);
    void mcuRpcResultForRequest(const QString& request_json, bool success,
                                const QString& response_json, const QString& detail);
    void densoCabinStateChanged(const QString& summary);
    void navigationSpeedProfileChanged(const QString& profile);

private:
    void rosThreadLoop(int argc, char** argv);
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr manualCmdVelPublisher();

    QThread*                      worker_{nullptr};
    std::shared_ptr<rclcpp::Node> node_;
    std::shared_ptr<rclcpp::executors::SingleThreadedExecutor> executor_;
    std::atomic_bool              running_{false};

    // Subscriptions (held to keep alive)
    rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr     sub_scan_;
    rclcpp::Subscription<nav_msgs::msg::OccupancyGrid>::SharedPtr    sub_map_;
    rclcpp::Subscription<agv_msgs::msg::BatteryState>::SharedPtr     sub_bat_;
    rclcpp::Subscription<agv_msgs::msg::SafetyState>::SharedPtr      sub_safe_;
    rclcpp::Subscription<agv_msgs::msg::RobotMode>::SharedPtr        sub_mode_;
    rclcpp::Subscription<agv_msgs::msg::TaskStatus>::SharedPtr       sub_task_;
    rclcpp::Subscription<agv_msgs::msg::DensoCabinState>::SharedPtr  sub_denso_cabin_state_;
    rclcpp::Subscription<geometry_msgs::msg::Pose2D>::SharedPtr      sub_pose_;
    rclcpp::Subscription<std_msgs::msg::String>::SharedPtr           sub_diagnostics_mode_;
    rclcpp::Subscription<std_msgs::msg::String>::SharedPtr           sub_nav_speed_profile_;
    rclcpp::Subscription<std_msgs::msg::String>::SharedPtr           sub_dock_alignment_mode_;
    rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr             sub_tof_collision_enabled_;
    rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr             sub_phone_remote_enabled_;
    rclcpp::Subscription<std_msgs::msg::Bool>::SharedPtr             sub_visual_docking_enabled_;
    rclcpp::Subscription<std_msgs::msg::String>::SharedPtr           sub_depth_obstacle_mode_;

    // Publishers
    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr          pub_cmdvel_;
    rclcpp::Publisher<agv_msgs::msg::RobotMode>::SharedPtr           pub_mode_req_;
    rclcpp::Publisher<agv_msgs::msg::McuCommand>::SharedPtr          pub_mcu_cmd_;
    rclcpp::Publisher<geometry_msgs::msg::PoseStamped>::SharedPtr    pub_goal_;

    // Service clients
    rclcpp::Client<agv_msgs::srv::StartTask>::SharedPtr              cli_start_task_;
    rclcpp::Client<agv_msgs::srv::CancelTask>::SharedPtr             cli_cancel_task_;
    rclcpp::Client<agv_msgs::srv::ListTasks>::SharedPtr              cli_list_tasks_;
    rclcpp::Client<agv_msgs::srv::ContinueTask>::SharedPtr           cli_continue_task_;
    rclcpp::Client<agv_msgs::srv::SaveMap>::SharedPtr                cli_save_map_;
    rclcpp::Client<agv_msgs::srv::LoadMap>::SharedPtr                cli_load_map_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_estop_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_estop_clear_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_start_mapping_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_stop_mapping_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_start_nav_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_stop_nav_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_wheel_estop_;
    rclcpp::Client<std_srvs::srv::Trigger>::SharedPtr                cli_reload_semantic_map_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr                cli_wheel_enable_;
    rclcpp::Client<agv_msgs::srv::SetNavSpeed>::SharedPtr            cli_set_nav_speed_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr                cli_set_diagnostics_debug_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr                cli_set_tof_collision_enabled_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr                cli_set_phone_remote_enabled_;
    rclcpp::Client<std_srvs::srv::SetBool>::SharedPtr                cli_set_visual_docking_enabled_;
    rclcpp::Client<agv_msgs::srv::SetDepthObstacleMode>::SharedPtr   cli_set_depth_obstacle_mode_;
    rclcpp::Client<agv_msgs::srv::SetDockAlignmentMode>::SharedPtr   cli_set_dock_alignment_mode_;
    rclcpp::Client<agv_msgs::srv::McuRpc>::SharedPtr                 cli_mcu_rpc_;

    // TF lookup for map -> base_link (map-frame pose for UI). Comes online
    // once slam_toolbox + EKF chain is up; before then we fall back to
    // /robot_pose (odom-frame, wheel-only).
    std::unique_ptr<tf2_ros::Buffer>            tf_buffer_;
    std::unique_ptr<tf2_ros::TransformListener> tf_listener_;
    rclcpp::TimerBase::SharedPtr                tf_pose_timer_;
};

} // namespace agv::ui
