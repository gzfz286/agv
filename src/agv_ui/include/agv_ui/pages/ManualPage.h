#pragma once

#include <QWidget>
#include <QString>
class QLabel;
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
    void sendDensoSlotRoll(int slot, const QString& direction);

    RosBridge* bridge_;
    Dir        held_{Dir::None};
    double     v_step_{0.20};       // m/s
    double     w_step_{0.60};       // rad/s
    QTimer*    repeat_timer_{nullptr};
    QLabel*    lbl_status_{nullptr};
};

} // namespace agv::ui
