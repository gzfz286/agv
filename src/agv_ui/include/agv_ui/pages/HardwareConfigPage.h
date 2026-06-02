#pragma once

#include <QWidget>
#include <array>

class QCheckBox;
class QFrame;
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
    struct DensoCabinEditors {
        QSpinBox* rs485_drive_uart{nullptr};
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
        QSpinBox* tof_full_mm{nullptr};
        QSpinBox* tof_clear_mm{nullptr};
        QSpinBox* stable_samples{nullptr};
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
    void updateTofDistanceLabels(const QJsonObject& obj);
    void setTofDistanceLabel(int index, int distance_mm, bool stale);
    void onMcuRpcResult(bool success, const QString& response_json, const QString& detail);

    RosBridge* bridge_;
    DensoCabinEditors denso_;
    std::array<QLabel*, 4> tof_distance_labels_{};
    QString pending_rpc_action_;
};

} // namespace agv::ui
