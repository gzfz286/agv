#include "agv_ui/widgets/ScanOverlayProjection.h"
#include "agv_ui/widgets/ScanOverlayTrail.h"

#include <gtest/gtest.h>

#include <cmath>
#include <limits>

#include "geometry_msgs/msg/pose2_d.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace {
constexpr double kPi = 3.14159265358979323846;
}

TEST(ScanOverlayProjection, ProjectsForwardLaserPointWithMountOffset) {
    geometry_msgs::msg::Pose2D pose;
    pose.x = 0.0;
    pose.y = 0.0;
    pose.theta = 0.0;

    sensor_msgs::msg::LaserScan scan;
    scan.angle_min = 0.0f;
    scan.angle_increment = 0.1f;
    scan.range_min = 0.05f;
    scan.range_max = 12.0f;
    scan.ranges = {1.0f};

    const auto pts = agv::ui::projectLaserScanToMap(pose, scan, 0.10, 0.0, 0.0);

    ASSERT_EQ(pts.size(), 1U);
    EXPECT_NEAR(pts[0].x, 1.10, 1e-6);
    EXPECT_NEAR(pts[0].y, 0.0, 1e-6);
}

TEST(ScanOverlayProjection, MergedBaseLinkScanUsesNoLegacyLaserOffset) {
    geometry_msgs::msg::Pose2D pose;
    pose.x = 0.0;
    pose.y = 0.0;
    pose.theta = 0.0;

    sensor_msgs::msg::LaserScan scan;
    scan.header.frame_id = "base_link";
    scan.angle_min = 0.0f;
    scan.angle_increment = 0.1f;
    scan.range_min = 0.05f;
    scan.range_max = 12.0f;
    scan.ranges = {1.0f};

    const auto pts = agv::ui::projectScanOverlayToMap(pose, scan);

    ASSERT_EQ(pts.size(), 1U);
    EXPECT_NEAR(pts[0].x, 1.0, 1e-6);
    EXPECT_NEAR(pts[0].y, 0.0, 1e-6);
}

TEST(ScanOverlayProjection, RotatesBasePoseIntoMapFrame) {
    geometry_msgs::msg::Pose2D pose;
    pose.x = 2.0;
    pose.y = 3.0;
    pose.theta = kPi / 2.0;

    sensor_msgs::msg::LaserScan scan;
    scan.angle_min = 0.0f;
    scan.angle_increment = 0.1f;
    scan.range_min = 0.05f;
    scan.range_max = 12.0f;
    scan.ranges = {1.0f};

    const auto pts = agv::ui::projectLaserScanToMap(pose, scan, 0.10, 0.0, 0.0);

    ASSERT_EQ(pts.size(), 1U);
    EXPECT_NEAR(pts[0].x, 2.0, 1e-6);
    EXPECT_NEAR(pts[0].y, 4.10, 1e-6);
}

TEST(ScanOverlayProjection, SkipsInvalidRanges) {
    geometry_msgs::msg::Pose2D pose;
    sensor_msgs::msg::LaserScan scan;
    scan.angle_min = 0.0f;
    scan.angle_increment = 0.1f;
    scan.range_min = 0.05f;
    scan.range_max = 12.0f;
    scan.ranges = {
        std::numeric_limits<float>::quiet_NaN(),
        0.01f,
        13.0f,
        1.0f,
    };

    const auto pts = agv::ui::projectLaserScanToMap(pose, scan, 0.10, 0.0, 0.0);

    ASSERT_EQ(pts.size(), 1U);
}

TEST(ScanOverlayTrail, KeepsRecentSamplesAndPrunesOldOnes) {
    agv::ui::ScanOverlayTrail trail(2000);
    trail.add(1000, {{1.0, 0.0}});
    trail.add(2500, {{2.0, 0.0}});

    trail.prune(2900);
    ASSERT_EQ(trail.samples().size(), 2U);

    trail.prune(3101);
    ASSERT_EQ(trail.samples().size(), 1U);
    EXPECT_NEAR(trail.samples().front().points.front().x, 2.0, 1e-6);
}
