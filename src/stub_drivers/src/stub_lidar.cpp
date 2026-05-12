// Synthetic 360-point laser scan @ 10 Hz. Replace with real driver in P1.
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include <algorithm>
#include <cmath>

using namespace std::chrono_literals;

class StubLidar : public rclcpp::Node {
public:
    StubLidar() : Node("stub_lidar") {
        declare_parameter<int>("points", 360);
        declare_parameter<double>("rate_hz", 10.0);
        declare_parameter<std::string>("frame_id", "laser");
        points_   = get_parameter("points").as_int();
        frame_id_ = get_parameter("frame_id").as_string();
        double r  = get_parameter("rate_hz").as_double();

        pub_ = create_publisher<sensor_msgs::msg::LaserScan>(
            "scan", rclcpp::SensorDataQoS());
        timer_ = create_wall_timer(
            std::chrono::milliseconds(int(1000.0 / r)),
            std::bind(&StubLidar::tick, this));

        RCLCPP_INFO(get_logger(), "stub_lidar: %d points @ %.1f Hz on /scan",
                    points_, r);
    }
private:
    void tick() {
        sensor_msgs::msg::LaserScan s;
        s.header.stamp = now();
        s.header.frame_id = frame_id_;
        s.angle_min = -M_PI;
        s.angle_max =  M_PI;
        s.angle_increment = 2.0 * M_PI / points_;
        s.range_min = 0.1f;
        s.range_max = 12.0f;
        s.ranges.resize(points_);
        s.intensities.assign(points_, 200.0f);

        const double phase = frame_++ * 0.05;
        for (int i = 0; i < points_; ++i) {
            double a = -M_PI + i * s.angle_increment;
            double dx = std::cos(a), dy = std::sin(a);
            double tx = std::abs(dx) > 1e-6 ? 4.0 / std::abs(dx) : 1e9;
            double ty = std::abs(dy) > 1e-6 ? 3.0 / std::abs(dy) : 1e9;
            double r  = std::min(tx, ty);
            double da = std::fabs(std::remainder(a - phase, 2.0 * M_PI));
            if (da < 0.3) r = std::min(r, 2.0 + 0.3 * std::cos(da * 5.0));
            s.ranges[i] = std::clamp(static_cast<float>(r), s.range_min, s.range_max);
        }
        pub_->publish(s);
    }

    rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr pub_;
    rclcpp::TimerBase::SharedPtr timer_;
    int points_{360};
    int frame_{0};
    std::string frame_id_;
};

int main(int argc, char** argv) {
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<StubLidar>());
    rclcpp::shutdown();
    return 0;
}
