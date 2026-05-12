// Stub differential-drive wheel: subscribes /cmd_vel, integrates pose, and
// publishes /odom + /robot_pose + a TF odom->base_link.
#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "tf2_ros/transform_broadcaster.h"
#include "tf2/LinearMath/Quaternion.h"

#include <algorithm>
#include <cmath>

class StubWheel : public rclcpp::Node {
public:
    StubWheel() : Node("stub_wheel"), tf_(this) {
        declare_parameter<double>("wheel_base", 0.40);
        declare_parameter<double>("max_v_mps", 1.0);
        declare_parameter<double>("max_omega_rps", 1.5);
        declare_parameter<std::string>("base_frame", "base_link");
        declare_parameter<std::string>("odom_frame", "odom");

        wheel_base_  = get_parameter("wheel_base").as_double();
        max_v_       = get_parameter("max_v_mps").as_double();
        max_omega_   = get_parameter("max_omega_rps").as_double();
        base_frame_  = get_parameter("base_frame").as_string();
        odom_frame_  = get_parameter("odom_frame").as_string();

        sub_cmd_ = create_subscription<geometry_msgs::msg::Twist>(
            "cmd_vel", 10,
            [this](geometry_msgs::msg::Twist::SharedPtr m) {
                v_cmd_     = std::clamp(m->linear.x,  -max_v_,    max_v_);
                omega_cmd_ = std::clamp(m->angular.z, -max_omega_, max_omega_);
            });

        pub_odom_ = create_publisher<nav_msgs::msg::Odometry>("odom", 50);
        pub_pose_ = create_publisher<geometry_msgs::msg::Pose2D>("robot_pose", 10);

        last_ = now();
        timer_ = create_wall_timer(std::chrono::milliseconds(20),
            std::bind(&StubWheel::tick, this));
        RCLCPP_INFO(get_logger(),
            "stub_wheel: wheel_base=%.2fm, listening /cmd_vel, publishing /odom + /robot_pose",
            wheel_base_);
    }

private:
    void tick() {
        auto t = now();
        double dt = (t - last_).seconds();
        if (dt <= 0) dt = 0.02;
        last_ = t;

        // Integrate
        x_     += v_cmd_ * std::cos(theta_) * dt;
        y_     += v_cmd_ * std::sin(theta_) * dt;
        theta_ += omega_cmd_ * dt;
        if (theta_ >  M_PI) theta_ -= 2 * M_PI;
        if (theta_ < -M_PI) theta_ += 2 * M_PI;

        // Pose2D
        geometry_msgs::msg::Pose2D p;
        p.x = x_; p.y = y_; p.theta = theta_;
        pub_pose_->publish(p);

        // Odometry
        nav_msgs::msg::Odometry od;
        od.header.stamp = t;
        od.header.frame_id = odom_frame_;
        od.child_frame_id  = base_frame_;
        od.pose.pose.position.x = x_;
        od.pose.pose.position.y = y_;
        tf2::Quaternion q; q.setRPY(0, 0, theta_);
        od.pose.pose.orientation.x = q.x();
        od.pose.pose.orientation.y = q.y();
        od.pose.pose.orientation.z = q.z();
        od.pose.pose.orientation.w = q.w();
        od.twist.twist.linear.x  = v_cmd_;
        od.twist.twist.angular.z = omega_cmd_;
        pub_odom_->publish(od);

        // TF odom -> base_link
        geometry_msgs::msg::TransformStamped tfm;
        tfm.header.stamp = t;
        tfm.header.frame_id = odom_frame_;
        tfm.child_frame_id  = base_frame_;
        tfm.transform.translation.x = x_;
        tfm.transform.translation.y = y_;
        tfm.transform.rotation.x = q.x();
        tfm.transform.rotation.y = q.y();
        tfm.transform.rotation.z = q.z();
        tfm.transform.rotation.w = q.w();
        tf_.sendTransform(tfm);
    }

    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr sub_cmd_;
    rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr      pub_odom_;
    rclcpp::Publisher<geometry_msgs::msg::Pose2D>::SharedPtr   pub_pose_;
    rclcpp::TimerBase::SharedPtr timer_;
    tf2_ros::TransformBroadcaster tf_;

    double wheel_base_, max_v_, max_omega_;
    std::string base_frame_, odom_frame_;
    double v_cmd_{0}, omega_cmd_{0};
    double x_{0}, y_{0}, theta_{0};
    rclcpp::Time last_;
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<StubWheel>());
    rclcpp::shutdown();
    return 0;
}
