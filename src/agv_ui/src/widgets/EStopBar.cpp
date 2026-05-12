#include "agv_ui/widgets/EStopBar.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"
#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"

#include <QHBoxLayout>
#include <QLabel>

namespace agv::ui {

using namespace theme;

EStopBar::EStopBar(RosBridge* bridge, QWidget* parent)
    : QFrame(parent), bridge_(bridge) {
    setFixedHeight(kEStopBarH);
    setStyleSheet(QString("background:%1;").arg(kBg.name()));

    auto* lay = new QHBoxLayout(this);
    lay->setContentsMargins(24, 12, 24, 12);
    lay->setSpacing(16);

    lbl_state_ = new QLabel("● 安全状态：正常");
    lbl_state_->setFont(fontBody());
    lbl_state_->setStyleSheet(QString("color:%1; background:transparent;").arg(kSuccess.name()));
    lay->addWidget(lbl_state_, 1);

    auto* btnClear = new TouchButton("解除急停", TouchButton::Ghost);
    btnClear->setFixedWidth(160);
    btnClear->setMinimumHeight(60);
    connect(btnClear, &TouchButton::clicked,
            bridge_, &RosBridge::requestClearEStop);
    lay->addWidget(btnClear);

    auto* btn = new TouchButton("⛔  紧急停止", TouchButton::Danger);
    btn->setFixedWidth(260);
    btn->setMinimumHeight(60);
    QFont f; f.setPointSize(18); f.setBold(true);
    btn->setFont(f);
    connect(btn, &TouchButton::clicked, this, &EStopBar::onPressed);
    lay->addWidget(btn);

    connect(&AppState::instance(), &AppState::changed, this, &EStopBar::refresh);
    refresh();
}

void EStopBar::onPressed() {
    if (bridge_) bridge_->requestEStop();
}

void EStopBar::refresh() {
    auto s = AppState::instance().safety();
    QString txt = "● 安全状态：正常";
    QColor  c   = kSuccess;
    if (s.emergency_stop)  { txt = "● 急停已触发"; c = kDanger; }
    else if (s.bumper)     { txt = "● 防撞触发";   c = kWarning; }
    lbl_state_->setText(txt);
    lbl_state_->setStyleSheet(QString("color:%1; background:transparent;").arg(c.name()));
}

} // namespace agv::ui
