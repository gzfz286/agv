#include "agv_wheel_zlac8015/zlac_driver.h"

#include <gtest/gtest.h>

namespace {

constexpr double kPi = 3.14159265358979323846;

agv::zlac::DriverConfig testConfig() {
    agv::zlac::DriverConfig cfg;
    cfg.wheel_radius_m = 0.1;
    cfg.wheel_base_m = 0.5;
    cfg.encoder_counts_per_rev = 1000;
    cfg.gear_ratio = 1.0;
    cfg.odom_distance_scale = 1.0;
    cfg.odom_yaw_scale = 1.0;
    return cfg;
}

}  // namespace

TEST(ZlacPositionOdometry, ForwardMotionUsesPositionDeltas) {
    const auto cfg = testConfig();

    constexpr double kDt = 0.1;
    const auto step = agv::zlac::ZlacDriver::positionDeltaToOdometryStep(
        0, 0, 1000, 1000, kDt, cfg);

    EXPECT_TRUE(step.valid);
    EXPECT_NEAR(step.distance_m, 2.0 * kPi * 0.1, 1e-9);
    EXPECT_NEAR(step.yaw_rad, 0.0, 1e-9);
    EXPECT_NEAR(step.linear_x_mps, 2.0 * kPi * 0.1 / kDt, 1e-9);
    EXPECT_NEAR(step.angular_z_rps, 0.0, 1e-9);
}

TEST(ZlacPositionOdometry, DifferentWheelDeltasTurnRobot) {
    const auto cfg = testConfig();

    const auto step = agv::zlac::ZlacDriver::positionDeltaToOdometryStep(
        0, 0, 1000, 0, 0.1, cfg);

    EXPECT_TRUE(step.valid);
    EXPECT_GT(step.distance_m, 0.0);
    EXPECT_LT(step.yaw_rad, 0.0);
    EXPECT_LT(step.angular_z_rps, 0.0);
}

TEST(ZlacPositionOdometry, PositionFeedbackScaleOnlyAffectsPositionDeltas) {
    auto cfg = testConfig();
    cfg.position_feedback_scale = 0.2;

    const auto step = agv::zlac::ZlacDriver::positionDeltaToOdometryStep(
        0, 0, 1000, 1000, 0.1, cfg);

    EXPECT_TRUE(step.valid);
    EXPECT_NEAR(step.distance_m, 2.0 * kPi * 0.1 * 0.2, 1e-9);
    EXPECT_NEAR(step.yaw_rad, 0.0, 1e-9);
}
