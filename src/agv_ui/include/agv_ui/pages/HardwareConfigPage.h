#pragma once

#include <QWidget>
#include <QJsonObject>
#include <QList>
#include <array>

class QCheckBox;
class QFrame;
class QLabel;
class QSpinBox;

namespace agv::ui {
class RosBridge;

class HardwareConfigPage : public QWidget {
    Q_OBJECT
public:
    explicit HardwareConfigPage(RosBridge* bridge, QWidget* parent = nullptr);

private:
    struct DensoCabinEditors {
        QSpinBox* rs485_drive_uart{nullptr};
        QSpinBox* rs485_door_uart{nullptr};
        QSpinBox* rs485_tof_uart{nullptr};
        QSpinBox* door_upper_addr{nullptr};
        QSpinBox* door_lower_addr{nullptr};
        QSpinBox* xyz_x_addr{nullptr};
        QSpinBox* xyz_y_addr{nullptr};
        QSpinBox* xyz_z1_addr{nullptr};
        QSpinBox* xyz_z2_addr{nullptr};
        QSpinBox* tof_cabin_end_addr{nullptr};
        QSpinBox* bldc_speed_mv{nullptr};
        QSpinBox* tof_present_mm{nullptr};
        QSpinBox* tof_present_left_tol_mm{nullptr};
        QSpinBox* tof_present_right_tol_mm{nullptr};
        QSpinBox* tof_full_mm{nullptr};
        QSpinBox* tof_clear_mm{nullptr};
        QSpinBox* stable_samples{nullptr};
        std::array<QSpinBox*, 7> laser_addr{};
        std::array<QSpinBox*, 7> laser_present_mm{};
        std::array<QSpinBox*, 7> laser_present_left_tol_mm{};
        std::array<QSpinBox*, 7> laser_present_right_tol_mm{};
        std::array<QSpinBox*, 7> laser_clear_mm{};
        std::array<QSpinBox*, 6> slot_to_platform_present_mm{};
        std::array<QSpinBox*, 6> slot_to_platform_present_left_tol_mm{};
        std::array<QSpinBox*, 6> slot_to_platform_present_right_tol_mm{};
        std::array<std::array<QSpinBox*, 4>, 2> door_positions{};
        std::array<QSpinBox*, 2> door_open_positions{};
        std::array<std::array<QSpinBox*, 4>, 6> slot_positions{};
        struct DoorMotionEditors {
            QSpinBox* open_position{nullptr};
            QSpinBox* open_turns{nullptr};
            QSpinBox* open_pulses{nullptr};
            QSpinBox* close_turns{nullptr};
            QSpinBox* close_pulses{nullptr};
            QSpinBox* speed{nullptr};
            QSpinBox* accel{nullptr};
            QSpinBox* decel{nullptr};
            QSpinBox* timeout_ticks{nullptr};
        };
        std::array<DoorMotionEditors, 2> door_motion{};
        QSpinBox* xyz_home_speed{nullptr};
        std::array<QSpinBox*, 3> xyz_jog_speed{};
        QSpinBox* xyz_home_timeout_ticks{nullptr};
        QSpinBox* xyz_move_timeout_ticks{nullptr};
        QSpinBox* xyz_position_tolerance{nullptr};
        QSpinBox* xyz_speed_zero_threshold{nullptr};
        QSpinBox* z_lift_pulses{nullptr};
        QSpinBox* y_mid_position{nullptr};
        QSpinBox* y_plus_position{nullptr};
        QSpinBox* y_minus_position{nullptr};
        QSpinBox* conveyor_to_platform_timeout_ticks{nullptr};
        QSpinBox* platform_to_slot_timeout_ticks{nullptr};
        QSpinBox* slot_to_platform_timeout_ticks{nullptr};
        QSpinBox* platform_to_conveyor_timeout_ticks{nullptr};
        QSpinBox* electric_latch_action_ticks{nullptr};
        std::array<QCheckBox*, 4> home_polarity{};
        std::array<QCheckBox*, 4> roller_dir_invert{};
    };

    QFrame* makeHardwareConfigCard();
    void loadHardwareDefaults();
    void requestHardwareConfig();
    void saveHardwareConfig();
    void restoreHardwareDefaults();
    void restartLowerComputer();
    void requestTofSnapshot();
    bool beginMcuRpcAction(const QString& action);
    void sendHardwareMcuRpc(const QJsonObject& root);
    void sendNextHardwareSaveChunk();
    void notifyHardwareConfigSaving();
    static int doorOpenPositionFromEditors(const DensoCabinEditors::DoorMotionEditors& editors);
    static void setDoorOpenPositionEditors(DensoCabinEditors::DoorMotionEditors& editors, int position);
    void setHardwareConfigStatus(const QString& text, bool warning = false);
    void updateTofDistanceLabels(const QJsonObject& obj);
    void setTofDistanceLabel(int index, int distance_mm, bool stale);
    void onMcuRpcResult(const QString& request_json, bool success,
                        const QString& response_json, const QString& detail);

    RosBridge* bridge_;
    DensoCabinEditors denso_;
    std::array<int, 7> laser_addr_cache_{{7, 1, 2, 3, 4, 5, 6}};
    QLabel* mcu_rpc_status_label_{nullptr};
    std::array<QLabel*, 7> tof_distance_labels_{};
    QList<QJsonObject> pending_save_chunks_;
    int pending_save_chunk_total_{0};
    QString pending_rpc_action_;
    QString pending_rpc_request_json_;
};

} // namespace agv::ui
