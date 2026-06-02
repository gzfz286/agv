#pragma once

#include <QWidget>
#include <array>
#include <vector>

class QComboBox;
class QJsonObject;
class QLabel;
class QSpinBox;

namespace agv::ui {
class RosBridge;

class HardwareConfigPage : public QWidget {
    Q_OBJECT
public:
    explicit HardwareConfigPage(RosBridge* bridge, QWidget* parent = nullptr);

private:
    struct BayHardwareEditors {
        QSpinBox* motor_id{nullptr};
        QComboBox* motor_dir{nullptr};
        QSpinBox* motor_pulses{nullptr};
        QSpinBox* motor_speed{nullptr};
        QSpinBox* left_servo_id{nullptr};
        QSpinBox* right_servo_id{nullptr};
        QLabel* left_current_angle{nullptr};
        QLabel* right_current_angle{nullptr};
        QSpinBox* left_open_angle{nullptr};
        QSpinBox* left_close_angle{nullptr};
        QSpinBox* right_open_angle{nullptr};
        QSpinBox* right_close_angle{nullptr};
        QSpinBox* servo_speed{nullptr};
    };

    void buildUi();
    QWidget* makeBayCard(int index);
    void loadHardwareDefaults();
    void requestHardwareConfig();
    void saveHardwareConfig();
    void restoreHardwareDefaults();
    void restartLowerComputer();
    void requestServoCurrentAngles();
    void requestNextServoCurrentAngle();
    void updateServoCurrentAngleLabel(int servo_id, const QJsonObject& obj);
    void clearServoCurrentAngleLabels();
    void requestTofSnapshot();
    void updateTofDistanceLabels(const QJsonObject& obj);
    void setTofDistanceLabel(int index, int distance_mm, bool stale);
    void onMcuRpcResult(bool success, const QString& response_json, const QString& detail);
    void setStatus(const QString& text, bool warn = false);

    RosBridge* bridge_;
    QSpinBox* door_delay_ms_{nullptr};
    QSpinBox* tof_stop_mm_{nullptr};
    QLabel* status_{nullptr};
    std::array<BayHardwareEditors, 4> bay_editors_;
    std::array<QLabel*, 4> tof_distance_labels_{};
    std::vector<int> pending_servo_angle_ids_;
    int active_servo_angle_id_{0};
    bool servo_angle_read_had_error_{false};
    QString pending_rpc_action_;
};

} // namespace agv::ui
