#include "agv_ui/widgets/TopBar.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"

#include "agv_msgs/msg/robot_mode.hpp"

#include <QHBoxLayout>
#include <QLabel>
#include <QSizePolicy>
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

    lbl_notice_ = new QLabel;
    lbl_notice_->setFont(fontBody());
    lbl_notice_->setMaximumWidth(520);
    lbl_notice_->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
    lbl_notice_->setVisible(false);
    lay->addWidget(lbl_notice_, 0, Qt::AlignVCenter);

    lay->addStretch(1);

    lbl_battery_ = new QLabel("电量 —");
    lbl_battery_->setFont(fontBody());
    lbl_battery_->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(lbl_battery_);

    lbl_clock_ = new QLabel(QDateTime::currentDateTime().toString("HH:mm"));
    lbl_clock_->setFont(fontHeadline());
    lbl_clock_->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lay->addWidget(lbl_clock_);

    connect(&AppState::instance(), &AppState::changed, this, &TopBar::refresh);

    clock_timer_ = new QTimer(this);
    connect(clock_timer_, &QTimer::timeout, this, &TopBar::tickClock);
    clock_timer_->start(15 * 1000);

    notice_timer_ = new QTimer(this);
    notice_timer_->setSingleShot(true);
    connect(notice_timer_, &QTimer::timeout, this, &TopBar::clearNotification);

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

    auto bat = s.battery();
    QString battery_text;
    QString battery_style;
    if (bat.stamp.sec == 0 && bat.stamp.nanosec == 0) {
        battery_text = "电量 —";
        battery_style = QString("color:%1; background:transparent;").arg(kTextDim.name());
    } else {
        QColor c = bat.soc > 30 ? kBatteryOk : (bat.soc > 15 ? kBatteryLow : kBatteryCrit);
        battery_text = QString("电量 %1%  %2V")
            .arg(bat.soc, 0, 'f', 0)
            .arg(bat.voltage, 0, 'f', 1);
        battery_style = QString("color:%1; background:transparent;").arg(c.name());
    }
    if (battery_text != last_battery_text_) {
        lbl_battery_->setText(battery_text);
        last_battery_text_ = battery_text;
    }
    if (battery_style != last_battery_style_) {
        lbl_battery_->setStyleSheet(battery_style);
        last_battery_style_ = battery_style;
    }
}

void TopBar::showNotification(const QString& level, const QString& message) {
    if (!lbl_notice_) return;

    QColor fg = kInfo;
    QColor bg("#ecfeff");
    QColor border("#a5f3fc");
    if (level == "warn") {
        fg = kWarning;
        bg = QColor("#fffbeb");
        border = QColor("#fde68a");
    } else if (level == "error") {
        fg = kDanger;
        bg = QColor("#fef2f2");
        border = QColor("#fecaca");
    }

    lbl_notice_->setText(message);
    lbl_notice_->setToolTip(message);
    lbl_notice_->setStyleSheet(QString(
        "color:%1; background:%2; border:1px solid %3; border-radius:6px; padding:5px 10px;")
        .arg(fg.name(), bg.name(), border.name()));
    lbl_notice_->setVisible(true);
    if (notice_timer_) notice_timer_->start(4500);
}

void TopBar::clearNotification() {
    if (!lbl_notice_) return;
    lbl_notice_->clear();
    lbl_notice_->setToolTip(QString());
    lbl_notice_->setVisible(false);
}

} // namespace agv::ui
