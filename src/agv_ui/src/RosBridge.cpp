#include "agv_ui/RosBridge.h"
#include "agv_ui/AppState.h"

#include <QElapsedTimer>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMetaObject>
#include <QStringList>
#include <chrono>
#include <exception>
#include <memory>
#include <thread>

#include "agv_msgs/srv/set_dock_alignment_mode.hpp"
#include "tf2/LinearMath/Quaternion.h"
#include "tf2/utils.h"
#include "agv_msgs/srv/set_depth_obstacle_mode.hpp"

namespace agv::ui {

namespace {
constexpr qint64 kMapGuiPublishIntervalMs = 300;
}

RosBridge::RosBridge(QObject* parent) : QObject(parent) {}

RosBridge::~RosBridge() { stop(); }

void RosBridge::start(int /*argc*/, char** /*argv*/) {
    if (running_) return;
    running_ = true;
    worker_ = QThread::create([this]() { rosThreadLoop(0, nullptr); });
    worker_->setObjectName("RosBridge");
    worker_->start();
}

void RosBridge::stop() {
    if (!running_) return;
    running_ = false;
    if (executor_) executor_->cancel();
    if (worker_) {
        if (!worker_->wait(3000)) {
            worker_->terminate();
            worker_->wait(1000);
        }
        delete worker_;
        worker_ = nullptr;
    }
}

void RosBridge::rosThreadLoop(int argc, char** argv) {
    rclcpp::init(argc, argv);
    node_ = std::make_shared<rclcpp::Node>("agv_ui");

    // Helper: marshal callback into the GUI thread
    auto on_gui = [this](auto&& fn) {
        QMetaObject::invokeMethod(this, std::forward<decltype(fn)>(fn),
                                  Qt::QueuedConnection);
    };

    // Subscriptions ----------------------------------------------------------
    sub_scan_ = node_->create_subscription<sensor_msgs::msg::LaserScan>(
        "scan", rclcpp::SensorDataQoS(),
        [on_gui](const sensor_msgs::msg::LaserScan::SharedPtr m) {
            if (AppState::instance().lightRunMode()) return;
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setScan(msg); });
        });

    // /map is published by slam_toolbox with TRANSIENT_LOCAL durability so a
    // late-joining UI sees the last published grid.
    auto map_gui_timer = std::make_shared<QElapsedTimer>();
    sub_map_ = node_->create_subscription<nav_msgs::msg::OccupancyGrid>(
        "map",
        rclcpp::QoS(1).reliable().transient_local(),
        [on_gui, map_gui_timer](const nav_msgs::msg::OccupancyGrid::SharedPtr m) {
            if (AppState::instance().lightRunMode()) return;
            if (map_gui_timer->isValid() &&
                map_gui_timer->elapsed() < kMapGuiPublishIntervalMs) {
                return;
            }
            map_gui_timer->restart();
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setMap(msg); });
        });

    sub_bat_ = node_->create_subscription<agv_msgs::msg::BatteryState>(
        "battery_state", 10,
        [on_gui](const agv_msgs::msg::BatteryState::SharedPtr m) {
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setBattery(msg); });
        });

    sub_safe_ = node_->create_subscription<agv_msgs::msg::SafetyState>(
        "safety_state", 10,
        [on_gui](const agv_msgs::msg::SafetyState::SharedPtr m) {
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setSafety(msg); });
        });

    sub_mode_ = node_->create_subscription<agv_msgs::msg::RobotMode>(
        "robot_mode", 10,
        [on_gui](const agv_msgs::msg::RobotMode::SharedPtr m) {
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setMode(msg); });
        });

    sub_task_ = node_->create_subscription<agv_msgs::msg::TaskStatus>(
        "task_status", 10,
        [on_gui](const agv_msgs::msg::TaskStatus::SharedPtr m) {
            auto msg = *m;
            on_gui([msg]() { AppState::instance().setTaskStatus(msg); });
        });

    sub_denso_cabin_state_ = node_->create_subscription<agv_msgs::msg::DensoCabinState>(
        "denso_cabin_state", 10,
        [this, on_gui](const agv_msgs::msg::DensoCabinState::SharedPtr msg) {
            const QString summary = QString(
                "mode=%1 step=%2 slot=%3 door=%4 pos=%5 roller=%6 fault=%7 task=%8 queue=%9 pdir=%10 rdir=%11")
                .arg(int(msg->mode))
                .arg(int(msg->step))
                .arg(int(msg->active_slot))
                .arg(int(msg->active_door))
                .arg(int(msg->position))
                .arg(int(msg->roller_mask))
                .arg(int(msg->fault_code))
                .arg(msg->active_task_id)
                .arg(int(msg->queue_depth))
                .arg(int(msg->platform_dir))
                .arg(int(msg->roller_dir_mask));
            on_gui([this, summary]() { emit densoCabinStateChanged(summary); });
        });

    sub_nav_speed_profile_ = node_->create_subscription<std_msgs::msg::String>(
        "navigation_speed_profile",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::String::SharedPtr m) {
            const QString profile = QString::fromStdString(m->data);
            on_gui([this, profile]() { emit navigationSpeedProfileChanged(profile); });
        });

    sub_diagnostics_mode_ = node_->create_subscription<std_msgs::msg::String>(
        "nav_diagnostics/mode",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::String::SharedPtr m) {
            const QString mode = QString::fromStdString(m->data);
            on_gui([this, mode]() { emit diagnosticsModeChanged(mode); });
        });

    sub_dock_alignment_mode_ = node_->create_subscription<std_msgs::msg::String>(
        "dock_alignment/mode",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::String::SharedPtr m) {
            const QString mode = QString::fromStdString(m->data);
            on_gui([this, mode]() { emit dockAlignmentModeChanged(mode); });
        });

    sub_tof_collision_enabled_ = node_->create_subscription<std_msgs::msg::Bool>(
        "tof_collision_enabled",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::Bool::SharedPtr m) {
            const bool enabled = bool(m->data);
            on_gui([this, enabled]() { emit tofCollisionEnabledChanged(enabled); });
        });

    sub_phone_remote_enabled_ = node_->create_subscription<std_msgs::msg::Bool>(
        "phone_remote/enabled",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::Bool::SharedPtr m) {
            const bool enabled = bool(m->data);
            on_gui([this, enabled]() { emit phoneRemoteEnabledChanged(enabled); });
        });

    sub_visual_docking_enabled_ = node_->create_subscription<std_msgs::msg::Bool>(
        "visual_docking/enabled",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::Bool::SharedPtr m) {
            const bool enabled = bool(m->data);
            on_gui([this, enabled]() { emit visualDockingEnabledChanged(enabled); });
        });

    sub_depth_obstacle_mode_ = node_->create_subscription<std_msgs::msg::String>(
        "depth_obstacle_mode",
        rclcpp::QoS(1).reliable().transient_local(),
        [this, on_gui](const std_msgs::msg::String::SharedPtr m) {
            const QString mode = QString::fromStdString(m->data);
            on_gui([this, mode]() { emit depthObstacleModeChanged(mode); });
        });

    // /robot_pose subscription intentionally NOT created. Pose now comes
    // from the TF lookup (map -> base_link) below — that's the slam-
    // corrected, IMU-fused pose. Subscribing to /robot_pose at the same
    // time would cause the AppState pose to flip-flop between the wheel-
    // only odom-frame value and the slam-corrected map-frame value,
    // making the UI icon flash between two positions.

    // Publishers -------------------------------------------------------------
    pub_mode_req_ = node_->create_publisher<agv_msgs::msg::RobotMode>("mode_request", 10);
    pub_mcu_cmd_  = node_->create_publisher<agv_msgs::msg::McuCommand>("mcu_command", 10);
    pub_goal_     = node_->create_publisher<geometry_msgs::msg::PoseStamped>(
        "goal_pose",
        rclcpp::QoS(1).reliable().transient_local());

    // Service clients --------------------------------------------------------
    cli_start_task_     = node_->create_client<agv_msgs::srv::StartTask>("start_task");
    cli_cancel_task_    = node_->create_client<agv_msgs::srv::CancelTask>("cancel_task");
    cli_list_tasks_     = node_->create_client<agv_msgs::srv::ListTasks>("list_tasks");
    cli_continue_task_  = node_->create_client<agv_msgs::srv::ContinueTask>("continue_task");
    cli_save_map_       = node_->create_client<agv_msgs::srv::SaveMap>("save_map");
    cli_load_map_       = node_->create_client<agv_msgs::srv::LoadMap>("load_map");
    cli_estop_          = node_->create_client<std_srvs::srv::Trigger>("emergency_stop");
    cli_estop_clear_    = node_->create_client<std_srvs::srv::Trigger>("clear_emergency_stop");
    cli_start_mapping_  = node_->create_client<std_srvs::srv::Trigger>("start_mapping");
    cli_stop_mapping_   = node_->create_client<std_srvs::srv::Trigger>("stop_mapping");
    cli_start_nav_      = node_->create_client<std_srvs::srv::Trigger>("start_navigation");
    cli_stop_nav_       = node_->create_client<std_srvs::srv::Trigger>("stop_navigation");
    cli_wheel_estop_    = node_->create_client<std_srvs::srv::Trigger>("wheel_emergency_stop");
    cli_reload_semantic_map_ = node_->create_client<std_srvs::srv::Trigger>("reload_semantic_map");
    cli_wheel_enable_   = node_->create_client<std_srvs::srv::SetBool>("wheel_set_enable");
    cli_set_nav_speed_  = node_->create_client<agv_msgs::srv::SetNavSpeed>("set_navigation_speed");
    cli_set_diagnostics_debug_ = node_->create_client<std_srvs::srv::SetBool>("set_diagnostics_debug");
    cli_set_tof_collision_enabled_ = node_->create_client<std_srvs::srv::SetBool>("set_tof_collision_enabled");
    cli_set_phone_remote_enabled_ = node_->create_client<std_srvs::srv::SetBool>("set_phone_remote_enabled");
    cli_set_visual_docking_enabled_ = node_->create_client<std_srvs::srv::SetBool>("set_visual_docking_enabled");
    cli_set_depth_obstacle_mode_ = node_->create_client<agv_msgs::srv::SetDepthObstacleMode>("set_depth_obstacle_mode");
    cli_set_dock_alignment_mode_ = node_->create_client<agv_msgs::srv::SetDockAlignmentMode>("set_dock_alignment_mode");
    cli_mcu_rpc_        = node_->create_client<agv_msgs::srv::McuRpc>("mcu_rpc");

    // TF listener — map -> base_link for the map-frame icon overlay.
    // Prefer map-frame pose; fall back to odom-frame pose if SLAM TF drops.
    tf_buffer_   = std::make_unique<tf2_ros::Buffer>(node_->get_clock());
    tf_listener_ = std::make_unique<tf2_ros::TransformListener>(*tf_buffer_);
    tf_pose_timer_ = node_->create_wall_timer(
        std::chrono::milliseconds(50),
        [this, on_gui]() {
            if (!tf_buffer_) return;
            geometry_msgs::msg::TransformStamped tfs;
            try {
                tfs = tf_buffer_->lookupTransform(
                    "map", "base_link", tf2::TimePointZero,
                    tf2::durationFromSec(0.0));
            } catch (const tf2::TransformException&) {
                try {
                    tfs = tf_buffer_->lookupTransform(
                        "odom", "base_link", tf2::TimePointZero,
                        tf2::durationFromSec(0.0));
                } catch (const tf2::TransformException&) {
                    return;
                }
            }
            geometry_msgs::msg::Pose2D p;
            p.x = tfs.transform.translation.x;
            p.y = tfs.transform.translation.y;
            tf2::Quaternion q(
                tfs.transform.rotation.x, tfs.transform.rotation.y,
                tfs.transform.rotation.z, tfs.transform.rotation.w);
            p.theta = tf2::getYaw(q);
            on_gui([p]() { AppState::instance().setPose(p); });
        });

    on_gui([]() { AppState::instance().setRosConnected(true); });

    executor_ = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
    executor_->add_node(node_);
    executor_->spin();
    executor_->remove_node(node_);

    on_gui([]() { AppState::instance().setRosConnected(false); });
    rclcpp::shutdown();
}

// ===== Command slots =======================================================

void RosBridge::startTaskById(const QString& task_id) {
    auto tasks = AppState::instance().tasks();
    for (const auto& t : tasks) {
        if (QString::fromStdString(t.id) == task_id) {
            startTask(t);
            return;
        }
    }
    emit notification("warn", QString("Task not found: %1").arg(task_id));
}

void RosBridge::startTask(const agv_msgs::msg::Task& task) {
    if (!cli_start_task_ || !cli_start_task_->service_is_ready()) {
        emit notification("warn", "Task service unavailable - is agv_task running?");
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::StartTask::Request>();
    req->task = task;
    cli_start_task_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::StartTask>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->accepted ? "info" : "warn",
                              QString::fromStdString(r->detail));
        });
}

void RosBridge::cancelTask(const QString& task_id) {
    if (!cli_cancel_task_) return;
    auto req = std::make_shared<agv_msgs::srv::CancelTask::Request>();
    req->task_id = task_id.toStdString();
    cli_cancel_task_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::CancelTask>::SharedFuture f) {
            auto r = f.get();
            emit notification("info", QString::fromStdString(r->detail));
        });
}

void RosBridge::continueTask(const QString& task_id) {
    if (!cli_continue_task_ || !cli_continue_task_->service_is_ready()) {
        emit notification("warn", "continue_task service unavailable");
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::ContinueTask::Request>();
    req->task_id = task_id.toStdString();
    cli_continue_task_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::ContinueTask>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->accepted ? "info" : "warn",
                              QString::fromStdString(r->detail));
        });
}

void RosBridge::requestEStop() {
    const auto ts = AppState::instance().taskStatus();
    if (ts.state == agv_msgs::msg::TaskStatus::STATE_RUNNING ||
        ts.state == agv_msgs::msg::TaskStatus::STATE_PAUSED) {
        cancelTask(QString::fromStdString(ts.task_id));
    }
    if (cli_estop_) {
        cli_estop_->async_send_request(
            std::make_shared<std_srvs::srv::Trigger::Request>());
    }
    if (cli_wheel_estop_ && cli_wheel_estop_->service_is_ready()) {
        cli_wheel_estop_->async_send_request(
            std::make_shared<std_srvs::srv::Trigger::Request>());
    }
    // Also publish zero twist immediately if manual control owns /cmd_vel.
    releaseManualCmdVel();
    setWheelEnable(false);
    emit notification("warn", "急停已触发");
}

void RosBridge::requestClearEStop() {
    if (cli_estop_clear_) {
        cli_estop_clear_->async_send_request(
            std::make_shared<std_srvs::srv::Trigger::Request>());
    }
}

void RosBridge::requestReturnHome() {
    agv_msgs::msg::RobotMode m;
    m.mode = agv_msgs::msg::RobotMode::MODE_CHARGING;
    if (pub_mode_req_) pub_mode_req_->publish(m);
}

void RosBridge::publishCmdVel(double v_mps, double omega_rps) {
    auto pub = manualCmdVelPublisher();
    if (!pub) return;
    geometry_msgs::msg::Twist t;
    t.linear.x  = v_mps;
    t.angular.z = omega_rps;
    pub->publish(t);
}

rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr RosBridge::manualCmdVelPublisher() {
    if (!node_) return nullptr;
    if (!pub_cmdvel_) {
        pub_cmdvel_ = node_->create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10);
    }
    return pub_cmdvel_;
}

void RosBridge::releaseManualCmdVel() {
    if (!pub_cmdvel_) return;
    geometry_msgs::msg::Twist stop;
    pub_cmdvel_->publish(stop);
    pub_cmdvel_.reset();
}

void RosBridge::publishMcuCommand(uint8_t command, int param_int) {
    if (!pub_mcu_cmd_) return;
    static uint32_t seq = 0;
    agv_msgs::msg::McuCommand m;
    m.sequence  = ++seq;
    m.command   = command;
    m.param_int = param_int;
    pub_mcu_cmd_->publish(m);
    emit notification("info",
        QString("MCU 指令 cmd=%1 param=%2").arg(command).arg(param_int));
}

void RosBridge::requestStartMapping() {
    auto client = cli_start_mapping_;
    std::thread([this, client] {
        if (!client || !client->wait_for_service(std::chrono::seconds(3))) {
            const QString msg = "建图服务未连接 (slam_orchestrator 没起来)";
            emit mappingStartResult(false, msg);
            emit notification("warn", msg);
            return;
        }
        try {
            client->async_send_request(
                std::make_shared<std_srvs::srv::Trigger::Request>(),
                [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
                    auto r = f.get();
                    const QString msg = QString::fromStdString(r->message);
                    emit mappingStartResult(r->success, msg);
                    emit notification(r->success ? "info" : "warn",
                                      QString("开始建图: %1")
                                          .arg(msg));
                });
        } catch (const std::exception& exc) {
            const QString msg = QString("开始建图请求失败: %1").arg(exc.what());
            emit mappingStartResult(false, msg);
            emit notification("warn", msg);
        }
    }).detach();
}

void RosBridge::requestStopMapping() {
    auto client = cli_stop_mapping_;
    std::thread([this, client] {
        if (!client || !client->wait_for_service(std::chrono::seconds(3))) {
            const QString msg = "建图服务未连接";
            emit mappingStopResult(false, msg);
            emit notification("warn", msg);
            return;
        }
        try {
            client->async_send_request(
                std::make_shared<std_srvs::srv::Trigger::Request>(),
                [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
                    auto r = f.get();
                    const QString msg = QString::fromStdString(r->message);
                    emit mappingStopResult(r->success, msg);
                    emit notification(r->success ? "info" : "warn",
                                      QString("停止建图: %1")
                                          .arg(msg));
                });
        } catch (const std::exception& exc) {
            const QString msg = QString("停止建图请求失败: %1").arg(exc.what());
            emit mappingStopResult(false, msg);
            emit notification("warn", msg);
        }
    }).detach();
}

void RosBridge::requestSaveMap(const QString& name) {
    if (!cli_save_map_ || !cli_save_map_->service_is_ready()) {
        emit notification("warn", "保存地图服务未连接");
        emit mapSaveResult(false, QString());
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::SaveMap::Request>();
    req->name = name.toStdString();
    // Empty path -> orchestrator uses its default ~/agv_ws/maps/.
    req->path = "";
    cli_save_map_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::SaveMap>::SharedFuture f) {
            auto r = f.get();
            const QString saved_path = QString::fromStdString(r->saved_path);
            emit mapSaveResult(r->success, saved_path);
            emit notification(r->success ? "info" : "warn",
                QString("保存地图: %1")
                    .arg(r->success ? saved_path : QString("失败")));
        });
}

void RosBridge::requestLoadMap(const QString& path, bool force_reload) {
    const auto ts = AppState::instance().taskStatus();
    if (AppState::instance().lightRunMode() ||
        ts.state == agv_msgs::msg::TaskStatus::STATE_RUNNING ||
        ts.state == agv_msgs::msg::TaskStatus::STATE_PAUSED) {
        emit notification("warn", "skip load_map while navigation is active");
        return;
    }
    if (!cli_load_map_ || !cli_load_map_->service_is_ready()) {
        emit notification("warn", "load_map service unavailable");
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::LoadMap::Request>();
    req->path = path.toStdString();
    req->force_reload = force_reload;
    cli_load_map_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::LoadMap>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->success ? "info" : "warn",
                QString("load map: %1").arg(QString::fromStdString(r->detail)));
        });
}

void RosBridge::requestStartNavigation() {
    releaseManualCmdVel();
    if (!cli_start_nav_ || !cli_start_nav_->service_is_ready()) {
        const QString msg = "navigation service unavailable";
        emit notification("warn", msg);
        emit navigationStartResult(false, msg);
        return;
    }
    if (!cli_start_nav_) {
        emit notification("warn", "导航服务未连接");
        return;
    }
    cli_start_nav_->async_send_request(
        std::make_shared<std_srvs::srv::Trigger::Request>(),
        [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
            auto r = f.get();
            const QString msg = QString::fromStdString(r->message);
            emit navigationStartResult(r->success, msg);
            emit notification(r->success ? "info" : "warn",
                              QString("启动导航: %1")
                                  .arg(QString::fromStdString(r->message)));
        });
}

void RosBridge::requestStopNavigation() {
    if (!cli_stop_nav_) {
        emit notification("warn", "导航服务未连接");
        return;
    }
    cli_stop_nav_->async_send_request(
        std::make_shared<std_srvs::srv::Trigger::Request>(),
        [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->success ? "info" : "warn",
                              QString("停止导航: %1")
                                  .arg(QString::fromStdString(r->message)));
        });
}

void RosBridge::requestNavigationSpeedProfile(const QString& profile) {
    emit navigationSpeedProfileChanged(profile);
    if (!cli_set_nav_speed_ || !cli_set_nav_speed_->service_is_ready()) {
        emit notification("warn",
            QString("speed tuning service unavailable; profile stored locally: %1")
                .arg(profile));
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::SetNavSpeed::Request>();
    req->profile = profile.toStdString();
    cli_set_nav_speed_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::SetNavSpeed>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->success ? "info" : "warn",
                QString("navigation speed: %1")
                    .arg(QString::fromStdString(r->detail)));
        });
}

void RosBridge::requestReloadSemanticMap() {
    if (!cli_reload_semantic_map_ || !cli_reload_semantic_map_->service_is_ready()) {
        emit notification("warn", "semantic map reload service unavailable");
        return;
    }
    cli_reload_semantic_map_->async_send_request(
        std::make_shared<std_srvs::srv::Trigger::Request>(),
        [this](rclcpp::Client<std_srvs::srv::Trigger>::SharedFuture f) {
            auto r = f.get();
            emit notification(r->success ? "info" : "warn",
                QString("semantic map reload: %1")
                    .arg(QString::fromStdString(r->message)));
        });
}

void RosBridge::setDiagnosticsDebug(bool enabled) {
    if (!cli_set_diagnostics_debug_ || !cli_set_diagnostics_debug_->service_is_ready()) {
        const QString detail = "diagnostics mode service unavailable";
        emit notification("warn", detail);
        emit diagnosticsModeSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enabled;
    cli_set_diagnostics_debug_->async_send_request(req,
        [this](rclcpp::Client<std_srvs::srv::SetBool>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            emit diagnosticsModeSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("diagnostics: %1").arg(message));
        });
}

void RosBridge::setTofCollisionEnabled(bool enabled) {
    if (!cli_set_tof_collision_enabled_ || !cli_set_tof_collision_enabled_->service_is_ready()) {
        const QString detail = "tof collision service unavailable";
        emit notification("warn", detail);
        emit tofCollisionSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enabled;
    cli_set_tof_collision_enabled_->async_send_request(req,
        [this](rclcpp::Client<std_srvs::srv::SetBool>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            emit tofCollisionSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("tof collision: %1").arg(message));
        });
}

void RosBridge::setPhoneRemoteEnabled(bool enabled) {
    if (!cli_set_phone_remote_enabled_ || !cli_set_phone_remote_enabled_->service_is_ready()) {
        const QString detail = "phone remote service unavailable";
        emit notification("warn", detail);
        emit phoneRemoteSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enabled;
    cli_set_phone_remote_enabled_->async_send_request(req,
        [this](rclcpp::Client<std_srvs::srv::SetBool>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            emit phoneRemoteSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("phone remote: %1").arg(message));
        });
}

void RosBridge::setVisualDockingEnabled(bool enabled) {
    if (!cli_set_visual_docking_enabled_ || !cli_set_visual_docking_enabled_->service_is_ready()) {
        const QString detail = "visual docking service unavailable";
        emit notification("warn", detail);
        emit visualDockingSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enabled;
    cli_set_visual_docking_enabled_->async_send_request(req,
        [this](rclcpp::Client<std_srvs::srv::SetBool>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            emit visualDockingSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("visual docking: %1").arg(message));
        });
}

void RosBridge::setDepthObstacleMode(const QString& mode) {
    if (!cli_set_depth_obstacle_mode_ || !cli_set_depth_obstacle_mode_->service_is_ready()) {
        const QString detail = "depth obstacle mode service unavailable";
        emit notification("warn", detail);
        emit depthObstacleModeSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::SetDepthObstacleMode::Request>();
    req->mode = mode.toStdString();
    cli_set_depth_obstacle_mode_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::SetDepthObstacleMode>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            if (r->success) {
                const QString mode = QString::fromStdString(r->mode);
                emit depthObstacleModeChanged(mode);
            }
            emit depthObstacleModeSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("depth obstacle: %1").arg(message));
        });
}

void RosBridge::setDockAlignmentMode(const QString& mode) {
    if (!cli_set_dock_alignment_mode_ || !cli_set_dock_alignment_mode_->service_is_ready()) {
        const QString detail = "dock alignment mode service unavailable";
        emit notification("warn", detail);
        emit dockAlignmentModeSetResult(false, detail);
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::SetDockAlignmentMode::Request>();
    req->mode = mode.toStdString();
    cli_set_dock_alignment_mode_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::SetDockAlignmentMode>::SharedFuture f) {
            auto r = f.get();
            const QString message = QString::fromStdString(r->message);
            if (r->success) {
                const QString mode = QString::fromStdString(r->mode);
                emit dockAlignmentModeChanged(mode);
            }
            emit dockAlignmentModeSetResult(r->success, message);
            emit notification(r->success ? "info" : "warn",
                              QString("dock alignment: %1").arg(message));
        });
}

void RosBridge::requestMcuRpc(const QString& request_json) {
    if (!cli_mcu_rpc_ || !cli_mcu_rpc_->service_is_ready()) {
        const QString detail = "mcu_rpc service unavailable";
        emit notification("warn", detail);
        emit mcuRpcResult(false, QString(), detail);
        emit mcuRpcResultForRequest(request_json, false, QString(), detail);
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::McuRpc::Request>();
    req->request_json = request_json.toStdString();
    cli_mcu_rpc_->async_send_request(req,
        [this, request_json](rclcpp::Client<agv_msgs::srv::McuRpc>::SharedFuture f) {
            auto r = f.get();
            const QString response = QString::fromStdString(r->response_json);
            const QString detail = QString::fromStdString(r->detail);
            emit mcuRpcResult(r->success, response, detail);
            emit mcuRpcResultForRequest(request_json, r->success, response, detail);
            emit notification(r->success ? "info" : "warn",
                              QString("MCU RPC: %1").arg(detail));
        });
}

void RosBridge::sendDensoRpc(
    const QString& device, const QString& op, int id, const QJsonObject& params) {
    QJsonObject body;
    const QStringList reserved = {"cmd", "device", "op", "id"};
    for (auto it = params.begin(); it != params.end(); ++it) {
        if (reserved.contains(it.key())) continue;
        body[it.key()] = it.value();
    }
    body["cmd"] = "rpc";
    body["device"] = device;
    body["op"] = op;
    if (id > 0) body["id"] = id;
    requestMcuRpc(QString::fromUtf8(QJsonDocument(body).toJson(QJsonDocument::Compact)));
}

void RosBridge::setWheelEnable(bool enable) {
    if (!cli_wheel_enable_) return;
    auto req = std::make_shared<std_srvs::srv::SetBool::Request>();
    req->data = enable;
    // Fire-and-forget: best-effort, no user-facing notification. The wheel
    // node logs the state change itself, and the call is idempotent.
    cli_wheel_enable_->async_send_request(req);
}

bool RosBridge::publishNavGoal(double wx, double wy, double yaw_rad) {
    if (!pub_goal_) return false;
    if (pub_goal_->get_subscription_count() == 0) {
        emit notification("warn", "Nav2 is not ready - start navigation first");
        return false;
    }
    geometry_msgs::msg::PoseStamped m;
    m.header.frame_id = "map";
    m.header.stamp = node_->now();
    m.pose.position.x = wx;
    m.pose.position.y = wy;
    m.pose.position.z = 0.0;
    m.pose.orientation.z = std::sin(yaw_rad * 0.5);
    m.pose.orientation.w = std::cos(yaw_rad * 0.5);
    pub_goal_->publish(m);
    emit notification("info", QString("导航目标: x=%1m  y=%2m")
                                  .arg(wx, 0, 'f', 2)
                                  .arg(wy, 0, 'f', 2));
    return true;
}

void RosBridge::refreshTaskList() {
    if (!cli_list_tasks_ || !cli_list_tasks_->service_is_ready()) return;
    cli_list_tasks_->async_send_request(
        std::make_shared<agv_msgs::srv::ListTasks::Request>(),
        [](rclcpp::Client<agv_msgs::srv::ListTasks>::SharedFuture f) {
            auto r = f.get();
            std::vector<agv_msgs::msg::Task> v(r->tasks.begin(), r->tasks.end());
            QMetaObject::invokeMethod(&AppState::instance(),
                [v]() { AppState::instance().setTasks(v); },
                Qt::QueuedConnection);
        });
}

} // namespace agv::ui
