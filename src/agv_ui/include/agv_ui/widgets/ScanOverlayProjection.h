#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>

#include "geometry_msgs/msg/pose2_d.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace agv::ui {

struct ScanOverlayPoint {
    double x{0.0};
    double y{0.0};
};

inline std::vector<ScanOverlayPoint> projectLaserScanToMap(
    const geometry_msgs::msg::Pose2D& base_pose,
    const sensor_msgs::msg::LaserScan& scan,
    double laser_x_m,
    double laser_y_m,
    double laser_yaw_rad,
    std::size_t max_points = 720) {

    std::vector<ScanOverlayPoint> points;
    if (scan.ranges.empty() || scan.angle_increment == 0.0f) {
        return points;
    }

    const std::size_t stride =
        std::max<std::size_t>(1, scan.ranges.size() / std::max<std::size_t>(1, max_points));
    points.reserve((scan.ranges.size() + stride - 1) / stride);

    const double cb = std::cos(base_pose.theta);
    const double sb = std::sin(base_pose.theta);
    const double cl = std::cos(laser_yaw_rad);
    const double sl = std::sin(laser_yaw_rad);

    for (std::size_t i = 0; i < scan.ranges.size(); i += stride) {
        const double range = scan.ranges[i];
        if (!std::isfinite(range) ||
            range < static_cast<double>(scan.range_min) ||
            range > static_cast<double>(scan.range_max)) {
            continue;
        }

        const double a = static_cast<double>(scan.angle_min) +
            static_cast<double>(i) * static_cast<double>(scan.angle_increment);
        const double lx = range * std::cos(a);
        const double ly = range * std::sin(a);

        const double bx = laser_x_m + cl * lx - sl * ly;
        const double by = laser_y_m + sl * lx + cl * ly;

        points.push_back({
            base_pose.x + cb * bx - sb * by,
            base_pose.y + sb * bx + cb * by,
        });
    }
    return points;
}

inline std::vector<ScanOverlayPoint> projectScanOverlayToMap(
    const geometry_msgs::msg::Pose2D& base_pose,
    const sensor_msgs::msg::LaserScan& scan,
    std::size_t max_points = 720) {
    if (scan.header.frame_id == "base_link") {
        return projectLaserScanToMap(base_pose, scan, 0.0, 0.0, 0.0, max_points);
    }
    return projectLaserScanToMap(base_pose, scan, 0.10, 0.0, 0.0, max_points);
}

} // namespace agv::ui
