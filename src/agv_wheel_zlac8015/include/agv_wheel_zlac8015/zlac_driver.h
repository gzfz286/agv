#pragma once

#include "agv_wheel_zlac8015/modbus_rtu.h"

#include <cstdint>
#include <string>
#include <vector>

namespace agv::zlac {

// ----- ZLAC8015D RS485 register map (Modbus holding regs) -----
// All from the official protocol PDF V1.00 (2024-12-12). Register addresses
// are byte-aligned 16-bit each. Multi-register fields (positions) are
// big-endian 32-bit.
namespace reg {
inline constexpr uint16_t BUS_VOLTAGE          = 0x20A1;  // 0.01 V

inline constexpr uint16_t RUN_MODE             = 0x200D;
inline constexpr uint16_t CONTROL_WORD         = 0x200E;
inline constexpr uint16_t SYNC_FLAG            = 0x200F;

inline constexpr uint16_t ACC_TIME_L           = 0x2080;  // ms
inline constexpr uint16_t ACC_TIME_R           = 0x2081;
inline constexpr uint16_t DEC_TIME_L           = 0x2082;
inline constexpr uint16_t DEC_TIME_R           = 0x2083;

inline constexpr uint16_t TARGET_VEL_L         = 0x2088;  // RPM, signed (-3000..3000)
inline constexpr uint16_t TARGET_VEL_R         = 0x2089;

inline constexpr uint16_t POS_FB_L_HI          = 0x20A7;  // counts (32-bit)
inline constexpr uint16_t POS_FB_L_LO          = 0x20A8;
inline constexpr uint16_t POS_FB_R_HI          = 0x20A9;
inline constexpr uint16_t POS_FB_R_LO          = 0x20AA;

inline constexpr uint16_t VEL_FB_L             = 0x20AB;  // 0.1 RPM signed
inline constexpr uint16_t VEL_FB_R             = 0x20AC;

inline constexpr uint16_t FAULT_L              = 0x20A5;
inline constexpr uint16_t FAULT_R              = 0x20A6;
inline constexpr uint16_t DRV_TEMP             = 0x20B0;  // 0.1 C signed
}

namespace ctrl {
inline constexpr uint16_t QUICK_STOP   = 0x0005;
inline constexpr uint16_t CLEAR_ALARM  = 0x0006;
inline constexpr uint16_t STOP         = 0x0007;
inline constexpr uint16_t ENABLE       = 0x0008;
}

namespace mode {
inline constexpr uint16_t POSITION_REL = 1;
inline constexpr uint16_t POSITION_ABS = 2;
inline constexpr uint16_t VELOCITY     = 3;
inline constexpr uint16_t TORQUE       = 4;
}

struct DriverConfig {
    std::string device         = "/dev/ttyUSB0";
    int         baud           = 115200;
    uint8_t     slave_address  = 1;
    int         read_timeout_ms = 80;

    // Mechanical
    double wheel_radius_m      = 0.0825;       // typ. 6.5" wheel ≈ 0.0825 m
    double wheel_base_m        = 0.40;         // axle-to-axle distance
    int    encoder_counts_per_rev = 4096;      // 1024 line × 4 (default)
    double gear_ratio          = 1.0;          // direct-drive hub motor

    // True if the right wheel rotates opposite to the left for forward motion
    // (typical mounting -- the protocol accepts ±RPM, we negate per side here).
    bool   left_invert         = false;
    bool   right_invert        = true;

    int    accel_time_ms       = 500;
    int    decel_time_ms       = 500;
    int    max_rpm             = 200;          // safety clamp
    double max_v_mps           = 1.0;
    double max_omega_rps       = 1.5;

    // Soft odometry trim factors. Multiply v_mps and omega_rps respectively
    // before integrating into x/y/theta and before publishing /odom twist.
    // Default 1.0 = no trim. Use these to absorb residual slip / wheel-base
    // misalignment without changing the kinematic constants above.
    //   E.g. drove 1 m, odom reported 0.92 m -> distance_scale = 1/0.92 = 1.087
    //        rotated 180°, odom reported 160° -> yaw_scale = 180/160 = 1.125
    double odom_distance_scale = 1.0;
    double odom_yaw_scale      = 1.0;
    double position_feedback_scale = 1.0;
};

struct DriverState {
    double v_left_mps   = 0.0;        // measured linear velocity (left wheel)
    double v_right_mps  = 0.0;
    double v_mps        = 0.0;        // robot linear vel
    double omega_rps    = 0.0;        // robot angular vel
    double cmd_v_mps    = 0.0;        // latest clamped cmd_vel linear target
    double cmd_omega_rps = 0.0;       // latest clamped cmd_vel angular target
    double target_left_mps  = 0.0;    // latest wheel target before RPM clamp
    double target_right_mps = 0.0;
    int    target_left_rpm  = 0;      // actual signed RPM sent to drive
    int    target_right_rpm = 0;
    int    unclamped_left_rpm  = 0;   // signed RPM before max_rpm clamp
    int    unclamped_right_rpm = 0;
    bool   clamped_left  = false;
    bool   clamped_right = false;
    int64_t pos_left_counts  = 0;
    int64_t pos_right_counts = 0;
    double  bus_voltage_v    = 0.0;
    int     drv_temp_decic   = 0;     // 0.1 C
    uint16_t fault_left  = 0;
    uint16_t fault_right = 0;
    bool    online          = false;
};

struct OdometryStep {
    bool   valid = false;
    double distance_m = 0.0;
    double yaw_rad = 0.0;
    double linear_x_mps = 0.0;
    double angular_z_rps = 0.0;
};

class ZlacDriver {
public:
    explicit ZlacDriver(const DriverConfig& cfg);
    ~ZlacDriver();

    bool connect();
    void disconnect();
    bool isConnected() const { return port_.isOpen(); }

    // Bring drive into ready velocity-control state.
    bool initVelocityMode();

    // Update motion shaping limits at runtime. Accel/decel are written to
    // the drive when the serial port is open; speed clamps take effect on
    // the next cmd_vel write.
    bool configureMotionLimits(int accel_time_ms, int decel_time_ms,
                               int max_rpm, double max_v_mps,
                               double max_omega_rps);

    // Set wheel velocities expressed at the wheel hubs (m/s, signed forward).
    bool setWheelVelocities(double v_left_mps, double v_right_mps);

    // Translate cmd_vel (linear x, angular z) into wheel velocities.
    bool setCmdVel(double v_mps, double omega_rps);

    bool emergencyStop();
    bool clearAlarm();
    bool stop();

    // Poll feedback (vel + pos + bus voltage). Updates state_.
    bool poll();

    const DriverState& state() const { return state_; }
    const DriverConfig& config() const { return cfg_; }

    // Helpers
    static double countsToMeters(int64_t counts, int counts_per_rev,
                                 double wheel_radius_m, double gear_ratio);
    static int    rpmFromMps(double v_mps, double wheel_radius_m, double gear_ratio);
    static OdometryStep positionDeltaToOdometryStep(
        int64_t prev_left_counts, int64_t prev_right_counts,
        int64_t left_counts, int64_t right_counts,
        double dt, const DriverConfig& cfg);

    // Accumulated odometry in robot frame
    void resetOdometry();
    void updateOdometryFromDeltas(double dt);
    void updateOdometryFromPositionDeltas(double dt);
    double odom_x()     const { return odom_x_; }
    double odom_y()     const { return odom_y_; }
    double odom_theta() const { return odom_theta_; }
    double odom_v_mps() const { return odom_v_mps_; }
    double odom_omega_rps() const { return odom_omega_rps_; }

private:
    static int16_t  toI16(uint16_t r) { return static_cast<int16_t>(r); }
    static int32_t  to32 (uint16_t hi, uint16_t lo) {
        return static_cast<int32_t>((static_cast<uint32_t>(hi) << 16) | lo);
    }

    DriverConfig cfg_;
    SerialPort   port_;
    ModbusRtu    bus_;
    DriverState  state_;

    int64_t prev_pos_left_  = 0;
    int64_t prev_pos_right_ = 0;
    bool    has_prev_pos_   = false;

    double  odom_x_     = 0.0;
    double  odom_y_     = 0.0;
    double  odom_theta_ = 0.0;
    double  odom_v_mps_ = 0.0;
    double  odom_omega_rps_ = 0.0;
};

} // namespace agv::zlac
