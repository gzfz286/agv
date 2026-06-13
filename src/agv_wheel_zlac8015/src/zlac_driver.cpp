#include "agv_wheel_zlac8015/zlac_driver.h"

#include <algorithm>
#include <cmath>

namespace agv::zlac {

ZlacDriver::ZlacDriver(const DriverConfig& cfg) : cfg_(cfg), bus_(port_) {
    bus_.setSlaveAddress(cfg.slave_address);
}

ZlacDriver::~ZlacDriver() {
    if (port_.isOpen()) {
        // Best effort: stop motors before closing
        bus_.writeSingle(reg::CONTROL_WORD, ctrl::STOP);
    }
    port_.close();
}

bool ZlacDriver::connect() {
    return port_.open(cfg_.device, cfg_.baud, cfg_.read_timeout_ms);
}

void ZlacDriver::disconnect() { port_.close(); }

bool ZlacDriver::initVelocityMode() {
    // PDF section 3.1: velocity-mode initialization sequence.
    // 1) mode = velocity
    if (!bus_.writeSingle(reg::RUN_MODE, mode::VELOCITY)) return false;
    // 2) accel/decel times (per side). Use writeMulti for atomic-ish set.
    uint16_t a = static_cast<uint16_t>(std::clamp(cfg_.accel_time_ms, 0, 32767));
    uint16_t d = static_cast<uint16_t>(std::clamp(cfg_.decel_time_ms, 0, 32767));
    if (!bus_.writeSingle(reg::ACC_TIME_L, a)) return false;
    if (!bus_.writeSingle(reg::ACC_TIME_R, a)) return false;
    if (!bus_.writeSingle(reg::DEC_TIME_L, d)) return false;
    if (!bus_.writeSingle(reg::DEC_TIME_R, d)) return false;
    // 3) clear any latched alarm
    bus_.writeSingle(reg::CONTROL_WORD, ctrl::CLEAR_ALARM);
    // 4) enable
    if (!bus_.writeSingle(reg::CONTROL_WORD, ctrl::ENABLE)) return false;
    return true;
}

bool ZlacDriver::configureMotionLimits(int accel_time_ms, int decel_time_ms,
                                       int max_rpm, double max_v_mps,
                                       double max_omega_rps) {
    cfg_.accel_time_ms = std::clamp(accel_time_ms, 0, 32767);
    cfg_.decel_time_ms = std::clamp(decel_time_ms, 0, 32767);
    cfg_.max_rpm = std::clamp(max_rpm, 0, 3000);
    cfg_.max_v_mps = std::max(0.0, max_v_mps);
    cfg_.max_omega_rps = std::max(0.0, max_omega_rps);

    if (!port_.isOpen()) return true;

    uint16_t a = static_cast<uint16_t>(cfg_.accel_time_ms);
    uint16_t d = static_cast<uint16_t>(cfg_.decel_time_ms);
    if (!bus_.writeSingle(reg::ACC_TIME_L, a)) return false;
    if (!bus_.writeSingle(reg::ACC_TIME_R, a)) return false;
    if (!bus_.writeSingle(reg::DEC_TIME_L, d)) return false;
    if (!bus_.writeSingle(reg::DEC_TIME_R, d)) return false;
    return true;
}

int ZlacDriver::rpmFromMps(double v_mps, double wheel_radius_m, double gear_ratio) {
    if (wheel_radius_m <= 0) return 0;
    double wheel_rps = v_mps / (2.0 * M_PI * wheel_radius_m);  // wheel rev / sec
    double motor_rpm = wheel_rps * 60.0 * gear_ratio;
    return static_cast<int>(std::lround(motor_rpm));
}

double ZlacDriver::countsToMeters(int64_t counts, int counts_per_rev,
                                  double wheel_radius_m, double gear_ratio) {
    if (counts_per_rev <= 0 || gear_ratio <= 0) return 0.0;
    double wheel_revs = static_cast<double>(counts) / counts_per_rev / gear_ratio;
    return wheel_revs * 2.0 * M_PI * wheel_radius_m;
}

OdometryStep ZlacDriver::positionDeltaToOdometryStep(
    int64_t prev_left_counts, int64_t prev_right_counts,
    int64_t left_counts, int64_t right_counts,
    double dt, const DriverConfig& cfg) {
    OdometryStep step;
    if (dt <= 0.0 || dt > 0.5 || cfg.wheel_base_m <= 0.0 ||
        cfg.encoder_counts_per_rev <= 0 || cfg.gear_ratio <= 0.0) {
        return step;
    }

    const int64_t delta_left = left_counts - prev_left_counts;
    const int64_t delta_right = right_counts - prev_right_counts;
    const double left_m = countsToMeters(
        delta_left, cfg.encoder_counts_per_rev,
        cfg.wheel_radius_m, cfg.gear_ratio) *
        cfg.odom_distance_scale * cfg.position_feedback_scale;
    const double right_m = countsToMeters(
        delta_right, cfg.encoder_counts_per_rev,
        cfg.wheel_radius_m, cfg.gear_ratio) *
        cfg.odom_distance_scale * cfg.position_feedback_scale;

    step.valid = true;
    step.distance_m = 0.5 * (left_m + right_m);
    step.yaw_rad = ((right_m - left_m) / cfg.wheel_base_m) * cfg.odom_yaw_scale;
    step.linear_x_mps = step.distance_m / dt;
    step.angular_z_rps = step.yaw_rad / dt;
    return step;
}

bool ZlacDriver::setWheelVelocities(double v_left_mps, double v_right_mps) {
    int rpm_l = rpmFromMps(v_left_mps,  cfg_.wheel_radius_m, cfg_.gear_ratio);
    int rpm_r = rpmFromMps(v_right_mps, cfg_.wheel_radius_m, cfg_.gear_ratio);
    if (cfg_.left_invert)  rpm_l = -rpm_l;
    if (cfg_.right_invert) rpm_r = -rpm_r;
    const int unclamped_l = rpm_l;
    const int unclamped_r = rpm_r;
    rpm_l = std::clamp(unclamped_l, -cfg_.max_rpm, cfg_.max_rpm);
    rpm_r = std::clamp(unclamped_r, -cfg_.max_rpm, cfg_.max_rpm);

    state_.target_left_mps = v_left_mps;
    state_.target_right_mps = v_right_mps;
    state_.unclamped_left_rpm = unclamped_l;
    state_.unclamped_right_rpm = unclamped_r;
    state_.target_left_rpm = rpm_l;
    state_.target_right_rpm = rpm_r;
    state_.clamped_left = (rpm_l != unclamped_l);
    state_.clamped_right = (rpm_r != unclamped_r);

    // Write left+right in a single multi-write so the drive sees them atomically.
    std::vector<uint16_t> v{
        static_cast<uint16_t>(static_cast<int16_t>(rpm_l)),
        static_cast<uint16_t>(static_cast<int16_t>(rpm_r))
    };
    return bus_.writeMulti(reg::TARGET_VEL_L, v);
}

bool ZlacDriver::setCmdVel(double v_mps, double omega_rps) {
    v_mps     = std::clamp(v_mps,     -cfg_.max_v_mps,     cfg_.max_v_mps);
    omega_rps = std::clamp(omega_rps, -cfg_.max_omega_rps, cfg_.max_omega_rps);
    state_.cmd_v_mps = v_mps;
    state_.cmd_omega_rps = omega_rps;
    double half_b = cfg_.wheel_base_m * 0.5;
    double v_l = v_mps - omega_rps * half_b;
    double v_r = v_mps + omega_rps * half_b;
    return setWheelVelocities(v_l, v_r);
}

bool ZlacDriver::emergencyStop() {
    return bus_.writeSingle(reg::CONTROL_WORD, ctrl::QUICK_STOP);
}

bool ZlacDriver::clearAlarm() {
    return bus_.writeSingle(reg::CONTROL_WORD, ctrl::CLEAR_ALARM);
}

bool ZlacDriver::stop() {
    return bus_.writeSingle(reg::CONTROL_WORD, ctrl::STOP);
}

bool ZlacDriver::poll() {
    // Block 1: vel feedback (0x20AB-0x20AC)
    std::vector<uint16_t> v;
    bool ok = bus_.read(reg::VEL_FB_L, 2, v);
    if (ok) {
        // Driver returns 0.1 RPM signed; convert to m/s at hub
        double rpm_l = toI16(v[0]) * 0.1;
        double rpm_r = toI16(v[1]) * 0.1;
        if (cfg_.left_invert)  rpm_l = -rpm_l;
        if (cfg_.right_invert) rpm_r = -rpm_r;
        // wheel angular vel (rad/s) at hub = rpm * 2pi / 60 / gear
        double w_l = rpm_l * 2.0 * M_PI / 60.0 / cfg_.gear_ratio;
        double w_r = rpm_r * 2.0 * M_PI / 60.0 / cfg_.gear_ratio;
        state_.v_left_mps  = w_l * cfg_.wheel_radius_m;
        state_.v_right_mps = w_r * cfg_.wheel_radius_m;
        state_.v_mps     = 0.5 * (state_.v_left_mps + state_.v_right_mps);
        state_.omega_rps = (state_.v_right_mps - state_.v_left_mps) / cfg_.wheel_base_m;
    }

    // Block 2: positions (0x20A7-0x20AA, 4 regs)
    std::vector<uint16_t> p;
    if (bus_.read(reg::POS_FB_L_HI, 4, p)) {
        int32_t pl = to32(p[0], p[1]);
        int32_t pr = to32(p[2], p[3]);
        if (cfg_.left_invert)  pl = -pl;
        if (cfg_.right_invert) pr = -pr;
        state_.pos_left_counts  = pl;
        state_.pos_right_counts = pr;
    } else { ok = false; }

    // Block 3: bus voltage (0x20A1)
    std::vector<uint16_t> u;
    if (bus_.read(reg::BUS_VOLTAGE, 1, u)) {
        state_.bus_voltage_v = u[0] * 0.01;
    }

    // Block 4: faults (0x20A5, 0x20A6) + temperature (0x20B0)
    std::vector<uint16_t> f;
    if (bus_.read(reg::FAULT_L, 2, f)) {
        state_.fault_left  = f[0];
        state_.fault_right = f[1];
    }
    std::vector<uint16_t> t;
    if (bus_.read(reg::DRV_TEMP, 1, t)) {
        state_.drv_temp_decic = static_cast<int16_t>(t[0]);
    }

    state_.online = ok;
    return ok;
}

void ZlacDriver::resetOdometry() {
    odom_x_ = odom_y_ = odom_theta_ = 0.0;
    odom_v_mps_ = odom_omega_rps_ = 0.0;
    has_prev_pos_ = false;
    prev_pos_left_ = prev_pos_right_ = 0;
}

void ZlacDriver::updateOdometryFromDeltas(double dt) {
    // Integrate from velocity feedback (RPM register 0x20AB/AC, scale 0.1
    // RPM per LSB) instead of encoder-count deltas. Reasoning: the ZLAC's
    // position registers (0x20A7-AA) report in firmware-specific units
    // that differ between revisions; on this rig the count-based path
    // over-reported rotation by ~4-5x. Velocity feedback is firmware-
    // independent (same scale on every ZLAC8015D), so this matches the
    // legacy /opt/agv-new agv_base_rs485 RPM-based integration that the
    // user already calibrated. encoder_counts_per_rev / gear_ratio are
    // no longer used for odometry — kept in config for any future
    // position-control mode.
    //
    // Still keep the encoder positions latched in state_ so external
    // consumers (diagnostics) can monitor cumulative wheel revolutions.
    if (!has_prev_pos_) {
        prev_pos_left_  = state_.pos_left_counts;
        prev_pos_right_ = state_.pos_right_counts;
        has_prev_pos_   = true;
    } else {
        prev_pos_left_  = state_.pos_left_counts;
        prev_pos_right_ = state_.pos_right_counts;
    }

    if (dt <= 0.0 || dt > 0.5) {
        odom_v_mps_ = 0.0;
        odom_omega_rps_ = 0.0;
        return;
    }
    // Soft scale factors compensate for wheel slip / minor calibration drift
    // without touching the physical kinematic constants. Defaults are 1.0
    // (no-op); tune in zlac_wheel.yaml.
    double ds  = state_.v_mps     * cfg_.odom_distance_scale * dt;
    double dth = state_.omega_rps * cfg_.odom_yaw_scale      * dt;
    odom_v_mps_ = state_.v_mps * cfg_.odom_distance_scale;
    odom_omega_rps_ = state_.omega_rps * cfg_.odom_yaw_scale;
    double th_mid = odom_theta_ + 0.5 * dth;
    odom_x_     += ds * std::cos(th_mid);
    odom_y_     += ds * std::sin(th_mid);
    odom_theta_ += dth;
    if (odom_theta_ >  M_PI) odom_theta_ -= 2.0 * M_PI;
    if (odom_theta_ < -M_PI) odom_theta_ += 2.0 * M_PI;
}

void ZlacDriver::updateOdometryFromPositionDeltas(double dt) {
    if (!has_prev_pos_) {
        prev_pos_left_  = state_.pos_left_counts;
        prev_pos_right_ = state_.pos_right_counts;
        has_prev_pos_   = true;
        odom_v_mps_ = 0.0;
        odom_omega_rps_ = 0.0;
        return;
    }

    const auto step = positionDeltaToOdometryStep(
        prev_pos_left_, prev_pos_right_,
        state_.pos_left_counts, state_.pos_right_counts,
        dt, cfg_);
    prev_pos_left_  = state_.pos_left_counts;
    prev_pos_right_ = state_.pos_right_counts;

    if (!step.valid) {
        odom_v_mps_ = 0.0;
        odom_omega_rps_ = 0.0;
        return;
    }

    odom_v_mps_ = step.linear_x_mps;
    odom_omega_rps_ = step.angular_z_rps;
    const double th_mid = odom_theta_ + 0.5 * step.yaw_rad;
    odom_x_     += step.distance_m * std::cos(th_mid);
    odom_y_     += step.distance_m * std::sin(th_mid);
    odom_theta_ += step.yaw_rad;
    if (odom_theta_ >  M_PI) odom_theta_ -= 2.0 * M_PI;
    if (odom_theta_ < -M_PI) odom_theta_ += 2.0 * M_PI;
}

} // namespace agv::zlac
