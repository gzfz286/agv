#include "agv_ui/widgets/TopBar.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"

#include "agv_msgs/msg/robot_mode.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QTimer>
#include <QDateTime>

namespace agv::ui {

using namespace theme;

namespace {
QString modeText(uint8_t m) {
    using R = agv_msgs::msg::RobotMode;
    switch (m) {
        case R::MODE_IDLE:       return "待命";
        case R::MODE_MAPPING:    return "建图中";
        case R::MODE_LOCALIZING: return "定位中";
        case R::MODE_DELIVERY:   return "配送中";
        case R::MODE_CRUISE:     return "巡航中";
        case R::MODE_CHARGING:   return "充电中";
        case R::MODE_ERROR:      return "错误";
    }
    return "未知";
}
QColor modeColor(uint8_t m) {
    using R = agv_msgs::msg::RobotMode;
    switch (m) {
        case R::MODE_IDLE:     return kTextMute;
        case R::MODE_DELIVERY:
        case R::MODE_CRUISE:   return kSuccess;
        case R::MODE_MAPPING:
        case R::MODE_LOCALIZING:return kInfo;
        case R::MODE_CHARGING: return kWarning;
        case R::MODE_ERROR:    return kDanger;
    }
    return kTextMute;
}
} // namespace

TopBar::TopBar(QWidget* parent) : QFrame(parent) {
    setFixedHeight(kTopBarH);
    setStyleSheet(QString("background:%1;").arg(kBg.name()));

    auto* lay = new QHBoxLayout(this);
    lay->setContentsMargins(24, 0, 24, 0);
    lay->setSpacing(20);

    lbl_title_ = new QLabel("AGV 配送机器人");
    lbl_title_->setFont(fontHeadline());
    lbl_title_->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lay->addWidget(lbl_title_);

    // Flat mode indicator: dot + text, no pill background
    lbl_mode_ = new QLabel("● 待命");
    lbl_mode_->setFont(fontBody());
    lbl_mode_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextMute.name()));
    lay->addWidget(lbl_mode_);

    lay->addStretch(1);

    lbl_ros_ = new QLabel("● ROS 未连接");
    lbl_ros_->setFont(fontCaption());
    lbl_ros_->setStyleSheet(QString("color:%1; background:transparent;").arg(kDanger.name()));
    lay->addWidget(lbl_ros_);

    lbl_battery_ = new QLabel("电量 —");
    lbl_battery_->setFont(fontBody());
    lbl_battery_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(lbl_battery_);

    lbl_clock_ = new QLabel(QDateTime::currentDateTime().toString("HH:mm"));
    lbl_clock_->setFont(fontHeadline());
    lbl_clock_->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lay->addWidget(lbl_clock_);

    connect(&AppState::instance(), &AppState::changed, this, &TopBar::refresh);
    connect(&AppState::instance(), &AppState::rosLinkChanged, this, &TopBar::refresh);

    clock_timer_ = new QTimer(this);
    connect(clock_timer_, &QTimer::timeout, this, &TopBar::tickClock);
    clock_timer_->start(15 * 1000);

    refresh();
}

void TopBar::tickClock() {
    lbl_clock_->setText(QDateTime::currentDateTime().toString("HH:mm"));
}

void TopBar::refresh() {
    auto& s = AppState::instance();
    auto m = s.mode().mode;
    lbl_mode_->setText(QString("● %1").arg(modeText(m)));
    lbl_mode_->setStyleSheet(QString("color:%1; background:transparent;").arg(modeColor(m).name()));

    bool ok = s.rosConnected();
    lbl_ros_->setText(ok ? "● ROS 已连接" : "● ROS 未连接");
    lbl_ros_->setStyleSheet(QString("color:%1; background:transparent;")
                            .arg(ok ? kSuccess.name() : kDanger.name()));

    auto bat = s.battery();
    if (bat.stamp.sec == 0 && bat.stamp.nanosec == 0) {
        lbl_battery_->setText("电量 —");
        lbl_battery_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    } else {
        QColor c = bat.soc > 30 ? kBatteryOk : (bat.soc > 15 ? kBatteryLow : kBatteryCrit);
        lbl_battery_->setText(QString("电量 %1%  %2V").arg(bat.soc, 0, 'f', 0).arg(bat.voltage, 0, 'f', 1));
        lbl_battery_->setStyleSheet(QString("color:%1; background:transparent;").arg(c.name()));
    }
}

} // namespace agv::ui
