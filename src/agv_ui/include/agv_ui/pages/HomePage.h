#pragma once

#include <QWidget>

namespace agv::ui {
class StatusCard;
class ActionCard;
class RosBridge;

class HomePage : public QWidget {
    Q_OBJECT
public:
    explicit HomePage(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void refresh();

private:
    RosBridge*  bridge_;
    StatusCard* card_battery_{nullptr};
    StatusCard* card_pose_{nullptr};
    StatusCard* card_speed_{nullptr};
    StatusCard* card_task_{nullptr};
    QWidget*    panel_quick_{nullptr};
};

} // namespace agv::ui
