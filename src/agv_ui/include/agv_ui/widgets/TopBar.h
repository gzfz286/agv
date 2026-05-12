#pragma once

#include <QFrame>
class QLabel;
class QTimer;

namespace agv::ui {

class TopBar : public QFrame {
    Q_OBJECT
public:
    explicit TopBar(QWidget* parent = nullptr);

private slots:
    void refresh();
    void tickClock();

private:
    QLabel* lbl_title_{nullptr};
    QLabel* lbl_mode_{nullptr};
    QLabel* lbl_ros_{nullptr};
    QLabel* lbl_battery_{nullptr};
    QLabel* lbl_clock_{nullptr};
    QTimer* clock_timer_{nullptr};
};

} // namespace agv::ui
