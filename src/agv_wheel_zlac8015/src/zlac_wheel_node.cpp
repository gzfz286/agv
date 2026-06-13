// ROS 2 node wrapping the ZLAC8015D RS485 driver. Drop-in replacement for
// stub_wheel: subscribes /cmd_vel, publishes /odom, /robot_pose,
// /battery_state (driver bus voltage), /diagnostics_zlac, broadcasts
// odom -> base_link TF.
#include "rclcpp/rclcpp.hpp"
#include "rclcpp/executors/multi_threaded_executor.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "geometry_msgs/msg/transform_stamped.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "rcl_interfaces/msg/set_parameters_result.hpp"
#include "std_srvs/srv/set_bool.hpp"
#include "std_srvs/srv/trigger.hpp"
#include "tf2_ros/transform_broadcaster.h"
#include "tf2/LinearMath/Quaternion.h"
#include "agv_msgs/msg/battery_state.hpp"
#include "agv_msgs/msg/safety_state.hpp"

#include "agv_wheel_zlac8015/zlac_driver.h"

#include <atomic>
#include <chrono>
#include <mutex>

using namespace std::chrono_literals;
using agv::zlac::DriverConfig;
using agv::zlac::ZlacDriver;

class ZlacWheelNode : public rclcpp::Node {
public:
    ZlacWheelNode() : Node("zlac_wheel"), tf_(this) {
        // Parameters ----------------------------------------------------------
        DriverConfig cfg;
        cfg.device                  = declare_parameter<std::string>("device", cfg.device);
        cfg.baud                    = declare_parameter<int>("baud", cfg.baud);
        cfg.slave_address           = static_cast<uint8_t>(declare_parameter<int>("slave_address", cfg.slave_address));
        cfg.read_timeout_ms         = declare_parameter<int>("read_timeout_ms", cfg.read_timeout_ms);
        cfg.wheel_radius_m          = declare_parameter<double>("wheel_radius_m", cfg.wheel_radius_m);
        cfg.wheel_base_m            = declare_parameter<double>("wheel_base_m", cfg.wheel_base_m);
        cfg.encoder_counts_per_rev  = declare_parameter<int>("encoder_counts_per_rev", cfg.encoder_counts_per_rev);
        cfg.gear_ratio              = declare_parameter<double>("gear_ratio", cfg.gear_ratio);
        cfg.left_invert             = declare_parameter<bool>("left_invert", cfg.left_invert);
        cfg.right_invert            = declare_parameter<bool>("right_invert", cfg.right_invert);
        cfg.accel_time_ms           = declare_parameter<int>("accel_time_ms", cfg.accel_time_ms);
        cfg.decel_time_ms           = declare_parameter<int>("decel_time_ms", cfg.decel_time_ms);
        cfg.max_rpm                 = declare_parameter<int>("max_rpm", cfg.max_rpm);
        cfg.max_v_mps               = declare_parameter<double>("max_v_mps", cfg.max_v_mps);
        cfg.max_omega_rps           = declare_parameter<double>("max_omega_rps", cfg.max_omega_rps);
        cfg.odom_distance_scale     = declare_parameter<double>("odom_distance_scale", cfg.odom_distance_scale);
        cfg.odom_yaw_scale          = declare_parameter<double>("odom_yaw_scale", cfg.odom_yaw_scale);
        cfg.position_feedback_scale = declare_parameter<double>("position_feedback_scale", cfg.position_feedback_scale);
        base_frame_                 = declare_parameter<std::string>("base_frame", "base_link");
        odom_frame_                 = declare_parameter<std::string>("odom_frame", "odom");
        publish_tf_                 = declare_parameter<bool>("publish_tf", true);
        cmd_timeout_ms_             = declare_parameter<int>("cmd_timeout_ms", 500);
        manual_push_position_odom_  = declare_parameter<bool>("manual_push_position_odom", true);
        battery_min_v_              = declare_parameter<double>("battery_min_v", 22.0);
        battery_max_v_              = declare_parameter<double>("battery_max_v", 29.4);
        // Start with the wheel servo released so the cart can be hand-pushed
        // by default. Manual / navigation modes flip this on via
        // /wheel_set_enable.
        start_disabled_             = declare_parameter<bool>("start_disabled", true);

        driver_ = std::make_unique<ZlacDriver>(cfg);
        motion_param_cb_ = add_on_set_parameters_callback(
            [this](const std::vector<rclcpp::Parameter>& params) {
                return onMotionParameters(params);
            });

        // Pub/sub -------------------------------------------------------------
        command_input_group_ = create_callback_group(
            rclcpp::CallbackGroupType::MutuallyExclusive);
        command_timer_group_ = create_callback_group(
            rclcpp::CallbackGroupType::MutuallyExclusive);
        poll_callback_group_ = create_callback_group(
            rclcpp::CallbackGroupType::MutuallyExclusive);
        rclcpp::SubscriptionOptions cmd_options;
        cmd_options.callback_group = command_input_group_;
        rclcpp::SubscriptionOptions safety_options;
        safety_options.callback_group = command_input_group_;

        sub_cmd_ = create_subscription<geometry_msgs::msg::Twist>(
            "cmd_vel", 10,
            [this](geometry_msgs::msg::Twist::SharedPtr m) {
                std::lock_guard<std::mutex> lock(command_mu_);
                v_cmd_     = m->linear.x;
                omega_cmd_ = m->angular.z;
                last_cmd_t_ = now();
            },
            cmd_options);
        sub_safety_ = create_subscription<agv_msgs::msg::SafetyState>(
            "safety_state", 10,
            [this](agv_msgs::msg::SafetyState::SharedPtr m) {
                bool tof_stale = (m->io_bitmap & 0x40u) != 0u;
                std::lock_guard<std::mutex> lock(command_mu_);
                safety_stop_ = m->emergency_stop || m->bumper || tof_stale;
            },
            safety_options);

        // Publish under the topic chosen in yaml. The default `odom` is
        // good when this node is the only odom publisher; switch to
        // `odom/wheel` when a robot_localization EKF is in the chain
        // (EKF then publishes the fused /odom + TF and we step out).
        const std::string odom_topic = declare_parameter<std::string>("odom_topic", "odom");
        pub_odom_  = create_publisher<nav_msgs::msg::Odometry>(odom_topic, 50);
        pub_pose_  = create_publisher<geometry_msgs::msg::Pose2D>("robot_pose", 10);
        pub_bat_   = create_publisher<agv_msgs::msg::BatteryState>("battery_state", 10);
        pub_diag_  = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("diagnostics_zlac", 10);
        wheel_service_group_ = create_callback_group(
            rclcpp::CallbackGroupType::MutuallyExclusive);

        srv_estop_ = create_service<std_srvs::srv::Trigger>(
            "wheel_emergency_stop",
            [this](const std_srvs::srv::Trigger::Request::SharedPtr,
                   std_srvs::srv::Trigger::Response::SharedPtr resp) {
                std::lock_guard<std::mutex> lock(driver_mu_);
                bool ok = driver_->emergencyStop();
                resp->success = ok;
                resp->message = ok ? "stopped" : driver_->state().online ? "fail" : "offline";
            });
        srv_clear_ = create_service<std_srvs::srv::Trigger>(
            "wheel_clear_alarm",
            [this](const std_srvs::srv::Trigger::Request::SharedPtr,
                   std_srvs::srv::Trigger::Response::SharedPtr resp) {
                std::lock_guard<std::mutex> lock(driver_mu_);
                resp->success = driver_->clearAlarm();
                resp->message = resp->success ? "cleared" : "fail";
            });
        // Trigger: zero out the integrated odom_x/y/theta. Used at the
        // start of a SLAM session so the map's (0,0,0) coincides with the
        // AGV's current pose — that lets the MapCanvas overlay (which
        // mixes /robot_pose in odom frame with map.info.origin in map
        // frame) line up without doing a proper TF lookup.
        srv_reset_odom_ = create_service<std_srvs::srv::Trigger>(
            "wheel_reset_odom",
            [this](const std_srvs::srv::Trigger::Request::SharedPtr,
                   std_srvs::srv::Trigger::Response::SharedPtr resp) {
                std::lock_guard<std::mutex> lock(driver_mu_);
                if (driver_) driver_->resetOdometry();
                resp->success = true;
                resp->message = "odometry reset to (0, 0, 0)";
                RCLCPP_INFO(get_logger(), "wheel_reset_odom triggered");
            });

        // SetBool: data=false -> CTRL_REG=STOP (0x07) lets the wheels
        // free-wheel so an operator can push the cart for SLAM mapping.
        // data=true -> re-run velocity-mode init (clears alarm, enables).
        srv_set_enable_ = create_service<std_srvs::srv::SetBool>(
            "wheel_set_enable",
            [this](const std_srvs::srv::SetBool::Request::SharedPtr req,
                   std_srvs::srv::SetBool::Response::SharedPtr resp) {
                if (req->data) {
                    // Idempotent: skip the heavy initVelocityMode reset if
                    // we're already enabled. The nav_orchestrator pings this
                    // path at 1 Hz while navigation runs to keep the servo
                    // engaged even if the operator briefly visits ManualPage.
                    if (enabled_.load()) {
                        resp->success = true;
                        resp->message = "already enabled";
                        return;
                    }
                    std::lock_guard<std::mutex> lock(driver_mu_);
                    if (enabled_.load()) {
                        resp->success = true;
                        resp->message = "already enabled";
                        return;
                    }
                    bool ok = driver_->initVelocityMode();
                    enabled_.store(ok);
                    resp->success = ok;
                    resp->message = ok ? "wheel enabled" : "init failed";
                } else {
                    if (!enabled_.load()) {
                        resp->success = true;
                        resp->message = "already disabled";
                        return;
                    }
                    std::lock_guard<std::mutex> lock(driver_mu_);
                    if (!enabled_.load()) {
                        resp->success = true;
                        resp->message = "already disabled";
                        return;
                    }
                    bool ok = driver_->stop();
                    if (ok) enabled_.store(false);
                    resp->success = ok;
                    resp->message = ok
                        ? "wheel disabled (free-wheel for manual push)"
                        : "disable command failed";
                }
                RCLCPP_INFO(get_logger(), "wheel_set_enable -> %s",
                            resp->message.c_str());
            },
            rmw_qos_profile_services_default,
            wheel_service_group_);

        // Connect & init drive ------------------------------------------------
        if (!driver_->connect()) {
            RCLCPP_ERROR(get_logger(), "Failed to open serial %s @ %d (errno-ish): %s",
                         cfg.device.c_str(), cfg.baud,
                         driver_->state().online ? "ok" : "open failed");
        } else {
            if (driver_->initVelocityMode()) {
                if (start_disabled_) {
                    // Release the servo immediately so the cart is push-able
                    // by default. UI / nav_orchestrator will re-engage it
                    // when the operator enters a powered mode.
                    driver_->stop();
                    enabled_.store(false);
                    RCLCPP_INFO(get_logger(),
                        "ZLAC8015D ready on %s @ %d (start_disabled=true, "
                        "wheels released for manual push)",
                        cfg.device.c_str(), cfg.baud);
                } else {
                    RCLCPP_INFO(get_logger(), "ZLAC8015D ready on %s @ %d",
                                cfg.device.c_str(), cfg.baud);
                }
            } else {
                RCLCPP_WARN(get_logger(), "Drive init failed -- will retry in poll loop");
            }
        }

        // Loops ----------------------------------------------------------------
        cmd_timer_ = create_wall_timer(20ms, [this]() { tickCommand(); }, command_timer_group_);
        poll_timer_ = create_wall_timer(50ms, [this]() { tickPoll(); }, poll_callback_group_);
    }

private:
    rcl_interfaces::msg::SetParametersResult onMotionParameters(
        const std::vector<rclcpp::Parameter>& params) {
        rcl_interfaces::msg::SetParametersResult result;
        result.successful = true;
        if (!driver_) return result;

        auto cfg = driver_->config();
        for (const auto& p : params) {
            const auto& name = p.get_name();
            try {
                if (name == "accel_time_ms") {
                    cfg.accel_time_ms = p.as_int();
                } else if (name == "decel_time_ms") {
                    cfg.decel_time_ms = p.as_int();
                } else if (name == "max_rpm") {
                    cfg.max_rpm = p.as_int();
                } else if (name == "max_v_mps") {
                    cfg.max_v_mps = p.as_double();
                } else if (name == "max_omega_rps") {
                    cfg.max_omega_rps = p.as_double();
                } else {
                    continue;
                }
            } catch (const rclcpp::ParameterTypeException& exc) {
                result.successful = false;
                result.reason = name + ": " + exc.what();
                return result;
            }
        }

        if (cfg.accel_time_ms < 0 || cfg.decel_time_ms < 0 ||
            cfg.max_rpm <= 0 || cfg.max_v_mps <= 0.0 ||
            cfg.max_omega_rps <= 0.0) {
            result.successful = false;
            result.reason = "motion limits must be positive";
            return result;
        }

        std::lock_guard<std::mutex> lock(driver_mu_);
        bool ok = driver_->configureMotionLimits(
            cfg.accel_time_ms, cfg.decel_time_ms, cfg.max_rpm,
            cfg.max_v_mps, cfg.max_omega_rps);
        result.successful = ok;
        result.reason = ok ? "" : "failed to write acceleration/deceleration to ZLAC";
        if (ok) {
            RCLCPP_INFO(get_logger(),
                "motion limits updated: accel=%dms decel=%dms max_rpm=%d max_v=%.3f max_w=%.3f",
                cfg.accel_time_ms, cfg.decel_time_ms, cfg.max_rpm,
                cfg.max_v_mps, cfg.max_omega_rps);
        }
        return result;
    }

    void tickCommand() {
        // While the drive is intentionally disabled (push-for-mapping mode)
        // we don't write velocity commands; the encoders still report back
        // through tickPoll() so /odom keeps tracking the operator's pushes.
        if (!enabled_.load()) return;
        auto t = now();
        double raw_v = 0.0;
        double raw_w = 0.0;
        rclcpp::Time last_cmd_t;
        bool safety = false;
        {
            std::lock_guard<std::mutex> lock(command_mu_);
            raw_v = v_cmd_;
            raw_w = omega_cmd_;
            last_cmd_t = last_cmd_t_;
            safety = safety_stop_;
        }
        bool stale = (t - last_cmd_t) > rclcpp::Duration::from_nanoseconds(
            static_cast<int64_t>(cmd_timeout_ms_) * 1'000'000LL);
        double v = (stale || safety) ? 0.0 : raw_v;
        double w = (stale || safety) ? 0.0 : raw_w;
        std::lock_guard<std::mutex> lock(driver_mu_);
        if (enabled_.load() && driver_ && driver_->isConnected()) {
            driver_->setCmdVel(v, w);
        }
    }

    void tickPoll() {
        if (!driver_) return;
        std::lock_guard<std::mutex> lock(driver_mu_);
        auto t = now();
        double dt = (t - last_poll_t_).seconds();
        if (dt <= 0) dt = 0.05;
        last_poll_t_ = t;

        bool ok = driver_->poll();
        const bool enabled = enabled_.load();
        if (!enabled && manual_push_position_odom_) {
            driver_->updateOdometryFromPositionDeltas(dt);
        } else {
            driver_->updateOdometryFromDeltas(dt);
        }

        // /robot_pose
        geometry_msgs::msg::Pose2D p;
        p.x = driver_->odom_x();
        p.y = driver_->odom_y();
        p.theta = driver_->odom_theta();
        pub_pose_->publish(p);

        // /odom + TF
        nav_msgs::msg::Odometry od;
        od.header.stamp = t;
        od.header.frame_id = odom_frame_;
        od.child_frame_id  = base_frame_;
        od.pose.pose.position.x = p.x;
        od.pose.pose.position.y = p.y;
        tf2::Quaternion q; q.setRPY(0, 0, p.theta);
        od.pose.pose.orientation.x = q.x();
        od.pose.pose.orientation.y = q.y();
        od.pose.pose.orientation.z = q.z();
        od.pose.pose.orientation.w = q.w();
        // Publish SCALED velocities so downstream EKF / Nav2 / SLAM see
        // the same numbers we used for our pose integration.
        od.twist.twist.linear.x  = driver_->odom_v_mps();
        od.twist.twist.angular.z = driver_->odom_omega_rps();
        // Pose covariance: set so robot_localization knows when to trust
        // wheel odom vs IMU. tight for x/y/yaw, near-infinite for the
        // unobservable axes (z, roll, pitch).
        od.pose.covariance = std::array<double, 36>{
            0.01, 0.0,  0.0,  0.0,  0.0,  0.0,
            0.0,  0.01, 0.0,  0.0,  0.0,  0.0,
            0.0,  0.0,  1e6,  0.0,  0.0,  0.0,
            0.0,  0.0,  0.0,  1e6,  0.0,  0.0,
            0.0,  0.0,  0.0,  0.0,  1e6,  0.0,
            0.0,  0.0,  0.0,  0.0,  0.0,  0.05,
        };
        od.twist.covariance = std::array<double, 36>{
            0.01, 0.0,  0.0,  0.0,  0.0,  0.0,
            0.0,  1e6,  0.0,  0.0,  0.0,  0.0,
            0.0,  0.0,  1e6,  0.0,  0.0,  0.0,
            0.0,  0.0,  0.0,  1e6,  0.0,  0.0,
            0.0,  0.0,  0.0,  0.0,  1e6,  0.0,
            0.0,  0.0,  0.0,  0.0,  0.0,  0.05,
        };
        pub_odom_->publish(od);

        if (publish_tf_) {
            geometry_msgs::msg::TransformStamped tfm;
            tfm.header.stamp = t;
            tfm.header.frame_id = odom_frame_;
            tfm.child_frame_id  = base_frame_;
            tfm.transform.translation.x = p.x;
            tfm.transform.translation.y = p.y;
            tfm.transform.rotation = od.pose.pose.orientation;
            tf_.sendTransform(tfm);
        }

        // /battery_state from bus voltage (linear interpolation 22V..29.4V → 0..100%)
        agv_msgs::msg::BatteryState bat;
        bat.stamp = t;
        bat.voltage = driver_->state().bus_voltage_v;
        double range = std::max(0.1, battery_max_v_ - battery_min_v_);
        double soc = (bat.voltage - battery_min_v_) / range * 100.0;
        bat.soc = static_cast<float>(std::clamp(soc, 0.0, 100.0));
        bat.charging = false;
        bat.temperature = driver_->state().drv_temp_decic * 0.1f;
        pub_bat_->publish(bat);

        // Diagnostics
        if ((diag_div_++ % 10) == 0) {
            diagnostic_msgs::msg::DiagnosticArray da;
            da.header.stamp = t;
            diagnostic_msgs::msg::DiagnosticStatus s;
            s.name  = "zlac8015";
            s.hardware_id = driver_->config().device;
            const auto& st = driver_->state();
            bool any_fault = (st.fault_left | st.fault_right) != 0;
            s.level = !ok ? 2 : any_fault ? 1 : 0;
            s.message = !ok ? "comm fail" : any_fault ? "drive fault" : "ok";
            auto add = [&](const std::string& k, const std::string& v){
                diagnostic_msgs::msg::KeyValue kv; kv.key = k; kv.value = v;
                s.values.push_back(kv);
            };
            add("v_left_mps",  std::to_string(st.v_left_mps));
            add("v_right_mps", std::to_string(st.v_right_mps));
            add("cmd_v_mps", std::to_string(st.cmd_v_mps));
            add("cmd_omega_rps", std::to_string(st.cmd_omega_rps));
            double raw_v = 0.0;
            double raw_w = 0.0;
            rclcpp::Time last_cmd_t;
            bool safety_stop = false;
            {
                std::lock_guard<std::mutex> lock(command_mu_);
                raw_v = v_cmd_;
                raw_w = omega_cmd_;
                last_cmd_t = last_cmd_t_;
                safety_stop = safety_stop_;
            }
            const double last_cmd_age_s = (t - last_cmd_t).seconds();
            const bool cmd_stale = last_cmd_age_s >
                (static_cast<double>(cmd_timeout_ms_) * 0.001);
            add("raw_cmd_v_mps", std::to_string(raw_v));
            add("raw_cmd_omega_rps", std::to_string(raw_w));
            add("last_cmd_age_s", std::to_string(last_cmd_age_s));
            add("cmd_stale", cmd_stale ? "true" : "false");
            add("safety_stop", safety_stop ? "true" : "false");
            add("target_left_mps", std::to_string(st.target_left_mps));
            add("target_right_mps", std::to_string(st.target_right_mps));
            add("target_left_rpm", std::to_string(st.target_left_rpm));
            add("target_right_rpm", std::to_string(st.target_right_rpm));
            add("unclamped_left_rpm", std::to_string(st.unclamped_left_rpm));
            add("unclamped_right_rpm", std::to_string(st.unclamped_right_rpm));
            add("clamped_left", st.clamped_left ? "true" : "false");
            add("clamped_right", st.clamped_right ? "true" : "false");
            add("max_rpm", std::to_string(driver_->config().max_rpm));
            add("pos_left_counts",  std::to_string(st.pos_left_counts));
            add("pos_right_counts", std::to_string(st.pos_right_counts));
            add("odom_x",           std::to_string(driver_->odom_x()));
            add("odom_y",           std::to_string(driver_->odom_y()));
            add("odom_theta",       std::to_string(driver_->odom_theta()));
            add("odom_v_mps",       std::to_string(driver_->odom_v_mps()));
            add("odom_omega_rps",   std::to_string(driver_->odom_omega_rps()));
            add("enabled",          enabled ? "true" : "false");
            add("manual_push_position_odom",
                (!enabled && manual_push_position_odom_) ? "active" : "inactive");
            add("position_feedback_scale",
                std::to_string(driver_->config().position_feedback_scale));
            add("bus_voltage", std::to_string(st.bus_voltage_v));
            add("drv_temp_C",  std::to_string(st.drv_temp_decic * 0.1));
            add("fault_L",     std::to_string(st.fault_left));
            add("fault_R",     std::to_string(st.fault_right));
            add("comm_errors", std::to_string(0));
            da.status.push_back(s);
            pub_diag_->publish(da);
        }
    }

    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr sub_cmd_;
    rclcpp::Subscription<agv_msgs::msg::SafetyState>::SharedPtr sub_safety_;
    rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr      pub_odom_;
    rclcpp::Publisher<geometry_msgs::msg::Pose2D>::SharedPtr   pub_pose_;
    rclcpp::Publisher<agv_msgs::msg::BatteryState>::SharedPtr  pub_bat_;
    rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr pub_diag_;
    rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr srv_estop_, srv_clear_, srv_reset_odom_;
    rclcpp::Service<std_srvs::srv::SetBool>::SharedPtr srv_set_enable_;
    rclcpp::CallbackGroup::SharedPtr wheel_service_group_;
    rclcpp::CallbackGroup::SharedPtr command_input_group_;
    rclcpp::CallbackGroup::SharedPtr command_timer_group_;
    rclcpp::CallbackGroup::SharedPtr poll_callback_group_;
    rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr motion_param_cb_;
    rclcpp::TimerBase::SharedPtr cmd_timer_, poll_timer_;
    tf2_ros::TransformBroadcaster tf_;

    std::unique_ptr<ZlacDriver> driver_;
    std::atomic_bool enabled_{true};
    std::mutex driver_mu_;
    std::mutex command_mu_;
    bool   start_disabled_{true};
    bool   manual_push_position_odom_{true};
    bool   safety_stop_{false};
    double v_cmd_{0}, omega_cmd_{0};
    rclcpp::Time last_cmd_t_{0, 0, RCL_ROS_TIME};
    rclcpp::Time last_poll_t_{0, 0, RCL_ROS_TIME};
    int    cmd_timeout_ms_{500};
    bool   publish_tf_{true};
    double battery_min_v_{22.0}, battery_max_v_{29.4};
    std::string base_frame_, odom_frame_;
    int    diag_div_{0};
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    auto node = std::make_shared<ZlacWheelNode>();
    rclcpp::executors::MultiThreadedExecutor executor(rclcpp::ExecutorOptions(), 2);
    executor.add_node(node);
    executor.spin();
    rclcpp::shutdown();
    return 0;
}
