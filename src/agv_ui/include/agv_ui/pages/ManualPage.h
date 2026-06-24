#pragma once

#include <QWidget>
#include <QString>
#include <QJsonObject>
class QLabel;
class QComboBox;
class QSpinBox;
class QTimer;

namespace agv::ui {
class RosBridge;

class ManualPage : public QWidget {
    Q_OBJECT
public:
    explicit ManualPage(RosBridge* bridge, QWidget* parent = nullptr);

signals:
    void backRequested();

protected:
    // Engage / release the wheel servo when this page comes into / leaves
    // view. Whoever else needs the servo engaged (nav_orchestrator) keeps
    // it engaged via its own keep-alive, so a stray hide here doesn't
    // brake an active drive.
    void showEvent(QShowEvent* e) override;
    void hideEvent(QHideEvent* e) override;

private slots:
    void onSpeedChanged(int idx);
    void publishTwistTick();      // periodic re-publish while a key is held

private:
    enum class Dir { None, Forward, Backward, Left, Right };
    void  setHeldDir(Dir d);
    QWidget* buildDirectionPad();
    QWidget* buildDensoPanel();
    QWidget* buildSpeedSelector();
    QWidget* buildDensoSlotPanel(int slot);
    void ensureDensoHardwareEnabled();
    void sendDensoRpcAfterHardwareEnabled(const QString& device, const QString& op,
                                          int id = 0, const QJsonObject& params = {});
    void handleDensoEnableResult(const QString& request_json, bool success,
                                 const QString& response_json, const QString& detail);
    bool confirmDensoXyzHome(const QString& target);
    void sendDensoDoorCommand(int motor_id, const QString& op);
    void sendDensoDoorZero(int motor_id);
    void sendDensoAxisJog(int axis, const QString& op);
    void sendDensoXyzHome();
    void sendDensoAxisHome(int axis);
    void sendDensoAxisZero(int axis);
    void sendDensoSlotRoll(int slot, const QString& direction);
    void sendDensoSlotStop(int slot);
    void sendDensoPlatformRoll(const QString& direction);
    void sendDensoPlatformStop();
    void sendDensoElectricLatchJog(const QString& op);
    void sendDensoElectricLatchStop();
    void sendDensoCalibrateSlot(int slot);
    QString selectedDensoDoor() const;
    int selectedDensoSlot() const;
    void sendDensoDebugSequence(const QString& op);
    void sendDensoEmergencyStop();
    void sendDensoCalibrateYMid();
    void sendDensoCalibrateDoor(const QString& door);
    void updateDensoCabinState(const QString& summary);

    RosBridge* bridge_;
    Dir        held_{Dir::None};
    double     v_step_{0.20};       // m/s
    double     w_step_{0.60};       // rad/s
    QTimer*    repeat_timer_{nullptr};
    QLabel*    lbl_status_{nullptr};
    QComboBox* denso_door_select_{nullptr};
    QSpinBox*  denso_slot_select_{nullptr};
    QLabel*    denso_status_label_{nullptr};
    QString     pending_denso_enable_request_json_;
    QString     pending_denso_action_request_json_;
};

} // namespace agv::ui
