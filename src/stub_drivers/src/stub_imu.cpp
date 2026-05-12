#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"

class StubImu : public rclcpp::Node {
public:
    StubImu() : Node("stub_imu") {
        declare_parameter<std::string>("frame_id", "imu_link");
        frame_id_ = get_parameter("frame_id").as_string();
        pub_ = create_publisher<sensor_msgs::msg::Imu>("imu/data", 50);
        timer_ = create_wall_timer(std::chrono::milliseconds(10),
            std::bind(&StubImu::tick, this));
        RCLCPP_INFO(get_logger(), "stub_imu @ 100 Hz on /imu/data");
    }
private:
    void tick() {
        sensor_msgs::msg::Imu m;
        m.header.stamp = now();
        m.header.frame_id = frame_id_;
        m.linear_acceleration.z = 9.81;
        m.orientation.w = 1.0;
        m.orientation_covariance[0]         = 0.01;
        m.angular_velocity_covariance[0]    = 0.01;
        m.linear_acceleration_covariance[0] = 0.01;
        pub_->publish(m);
    }
    rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr pub_;
    rclcpp::TimerBase::SharedPtr timer_;
    std::string frame_id_;
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<StubImu>());
    rclcpp::shutdown();
    return 0;
}
