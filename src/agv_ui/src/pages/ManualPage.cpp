#include "agv_ui/pages/ManualPage.h"
#include "agv_ui/widgets/HoldButton.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include "agv_msgs/msg/mcu_command.hpp"

#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QGridLayout>
#include <QHideEvent>
#include <QShowEvent>
#include <QLabel>
#include <QFrame>
#include <QButtonGroup>
#include <QPushButton>
#include <QTimer>
#include <QGraphicsDropShadowEffect>

namespace agv::ui {

using namespace theme;

namespace {

QFrame* card(QWidget* content_owner = nullptr) {
    auto* f = new QFrame(content_owner);
    f->setStyleSheet(qssCard());
    auto* shadow = new QGraphicsDropShadowEffect(f);
    shadow->setBlurRadius(18);
    shadow->setOffset(0, 2);
    shadow->setColor(QColor(15, 23, 42, 22));
    f->setGraphicsEffect(shadow);
    return f;
}

QLabel* sectionTitle(const QString& s) {
    auto* l = new QLabel(s);
    l->setFont(fontHeadline());
    l->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    return l;
}

} // namespace

ManualPage::ManualPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    // ===== Left: direction pad + speed selector =====
    auto* leftCard = card();
    auto* leftLay = new QVBoxLayout(leftCard);
    leftLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    leftLay->setSpacing(12);
    leftLay->addWidget(sectionTitle("方向控制"));
    leftLay->addWidget(buildSpeedSelector());
    leftLay->addWidget(buildDirectionPad(), 1);

    lbl_status_ = new QLabel("● 已停止");
    lbl_status_->setFont(fontBody());
    lbl_status_->setAlignment(Qt::AlignCenter);
    lbl_status_->setStyleSheet(QString("color:%1; background:transparent; padding:8px;")
                                .arg(kTextDim.name()));
    leftLay->addWidget(lbl_status_);

    root->addWidget(leftCard, 2);

    // ===== Right: 4 cargo panels =====
    auto* rightCard = card();
    auto* rightLay = new QVBoxLayout(rightCard);
    rightLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    rightLay->setSpacing(12);
    rightLay->addWidget(sectionTitle("仓体手动控制"));
    rightLay->addWidget(buildCargoPanel(), 1);
    root->addWidget(rightCard, 3);

    // Periodic re-publisher (10 Hz). cmd_vel is rate-limited at the wheel
    // driver, so we keep sending while a button is held to act as deadman.
    repeat_timer_ = new QTimer(this);
    repeat_timer_->setInterval(100);
    connect(repeat_timer_, &QTimer::timeout, this, &ManualPage::publishTwistTick);
}

void ManualPage::showEvent(QShowEvent* e) {
    QWidget::showEvent(e);
    if (bridge_) bridge_->setWheelEnable(true);
}

void ManualPage::hideEvent(QHideEvent* e) {
    QWidget::hideEvent(e);
    // Stop any held direction so cmd_vel goes to zero before we release.
    setHeldDir(Dir::None);
    if (bridge_) bridge_->setWheelEnable(false);
}

QWidget* ManualPage::buildSpeedSelector() {
    auto* row = new QFrame;
    row->setStyleSheet("background:transparent;");
    auto* lay = new QHBoxLayout(row);
    lay->setContentsMargins(0, 0, 0, 0);
    lay->setSpacing(8);

    auto* lbl = new QLabel("速度档位:");
    lbl->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(lbl);

    auto* group = new QButtonGroup(row);
    group->setExclusive(true);
    const struct { const char* text; double v; double w; } items[] = {
        {"低速",  0.10, 0.30},
        {"中速",  0.20, 0.60},
        {"高速",  0.40, 1.00},
    };
    for (int i = 0; i < 3; ++i) {
        auto* b = new QPushButton(items[i].text);
        b->setCheckable(true);
        b->setMinimumHeight(48);
        b->setMinimumWidth(80);
        b->setCursor(Qt::PointingHandCursor);
        b->setFocusPolicy(Qt::NoFocus);
        b->setStyleSheet(QString(
            "QPushButton { background:%1; color:%2; border:1px solid %3;"
            "              border-radius:10px; padding:6px 12px; font-weight:600; }"
            "QPushButton:checked { background:%4; color:white; border-color:%4; }"
            "QPushButton:hover:!checked { background:%5; }")
            .arg("#ffffff", kText.name(), kBorder.name(), kAccent.name(), kBgHover.name()));
        group->addButton(b, i);
        lay->addWidget(b);
        if (i == 1) b->setChecked(true);   // middle = default
    }
    connect(group, &QButtonGroup::idClicked, this, &ManualPage::onSpeedChanged);

    lay->addStretch(1);
    return row;
}

void ManualPage::onSpeedChanged(int idx) {
    switch (idx) {
        case 0: v_step_ = 0.10; w_step_ = 0.30; break;
        case 1: v_step_ = 0.20; w_step_ = 0.60; break;
        case 2: v_step_ = 0.40; w_step_ = 1.00; break;
    }
}

QWidget* ManualPage::buildDirectionPad() {
    auto* w = new QWidget;
    w->setStyleSheet("background:transparent;");
    auto* grid = new QGridLayout(w);
    grid->setSpacing(12);

    auto* up    = new HoldButton("前进",  HoldButton::Primary);
    auto* down  = new HoldButton("后退",  HoldButton::Primary);
    auto* left  = new HoldButton("左转",  HoldButton::Primary);
    auto* right = new HoldButton("右转",  HoldButton::Primary);
    up   ->setBigIcon("▲");
    down ->setBigIcon("▼");
    left ->setBigIcon("◀");
    right->setBigIcon("▶");

    // Center stop indicator (decorative)
    auto* center = new QLabel("●");
    center->setAlignment(Qt::AlignCenter);
    QFont cf; cf.setPointSize(28);
    center->setFont(cf);
    center->setStyleSheet(QString("color:%1; background:%2; "
        "border-radius:14px; min-width:96px; min-height:96px;")
        .arg(kTextMute.name(), QColor("#f1f5f9").name()));

    // 3x3 grid: only +/- shapes used
    grid->addWidget(up,    0, 1);
    grid->addWidget(left,  1, 0);
    grid->addWidget(center,1, 1);
    grid->addWidget(right, 1, 2);
    grid->addWidget(down,  2, 1);
    grid->setRowStretch(0, 1);
    grid->setRowStretch(1, 1);
    grid->setRowStretch(2, 1);

    connect(up,    &QPushButton::pressed,  this, [this](){ setHeldDir(Dir::Forward); });
    connect(up,    &QPushButton::released, this, [this](){ setHeldDir(Dir::None); });
    connect(down,  &QPushButton::pressed,  this, [this](){ setHeldDir(Dir::Backward); });
    connect(down,  &QPushButton::released, this, [this](){ setHeldDir(Dir::None); });
    connect(left,  &QPushButton::pressed,  this, [this](){ setHeldDir(Dir::Left); });
    connect(left,  &QPushButton::released, this, [this](){ setHeldDir(Dir::None); });
    connect(right, &QPushButton::pressed,  this, [this](){ setHeldDir(Dir::Right); });
    connect(right, &QPushButton::released, this, [this](){ setHeldDir(Dir::None); });

    return w;
}

void ManualPage::setHeldDir(Dir d) {
    held_ = d;
    if (d == Dir::None) {
        repeat_timer_->stop();
        if (bridge_) bridge_->publishCmdVel(0.0, 0.0);
        lbl_status_->setText("● 已停止");
        lbl_status_->setStyleSheet(QString("color:%1; background:transparent; padding:8px;")
                                    .arg(kTextDim.name()));
    } else {
        const char* name = "";
        switch (d) {
            case Dir::Forward:  name = "前进"; break;
            case Dir::Backward: name = "后退"; break;
            case Dir::Left:     name = "左转"; break;
            case Dir::Right:    name = "右转"; break;
            default: break;
        }
        lbl_status_->setText(QString("● %1 中").arg(name));
        lbl_status_->setStyleSheet(QString("color:%1; background:transparent; padding:8px;"
                                            " font-weight:600;").arg(kSuccess.name()));
        publishTwistTick();           // immediate first publish
        repeat_timer_->start();
    }
}

void ManualPage::publishTwistTick() {
    if (!bridge_) return;
    double v = 0.0, w = 0.0;
    switch (held_) {
        case Dir::Forward:  v =  v_step_; break;
        case Dir::Backward: v = -v_step_; break;
        case Dir::Left:     w =  w_step_; break;
        case Dir::Right:    w = -w_step_; break;
        case Dir::None:     break;
    }
    bridge_->publishCmdVel(v, w);
}

QWidget* ManualPage::buildCargoPanel() {
    auto* w = new QWidget;
    w->setStyleSheet("background:transparent;");
    auto* grid = new QGridLayout(w);
    grid->setSpacing(10);
    // 2x2 layout of 4 cargo bays
    grid->addWidget(buildSingleCargo(1), 0, 0);
    grid->addWidget(buildSingleCargo(2), 0, 1);
    grid->addWidget(buildSingleCargo(3), 1, 0);
    grid->addWidget(buildSingleCargo(4), 1, 1);
    return w;
}

QWidget* ManualPage::buildSingleCargo(int cargo_id) {
    auto* f = new QFrame;
    f->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));

    auto* lay = new QVBoxLayout(f);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* head = new QLabel(QString("仓 %1").arg(cargo_id));
    head->setFont(fontHeadline());
    head->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lay->addWidget(head);

    auto addBtn = [this, cargo_id, lay](const QString& text, const QString& icon,
                                         TouchButton::Variant v, int action) {
        auto* b = new TouchButton(icon + "  " + text, v);
        b->setMinimumHeight(48);
        connect(b, &TouchButton::clicked, this,
                [this, cargo_id, action](){ onCargoCommand(cargo_id, action); });
        lay->addWidget(b);
    };

    using A = agv_msgs::msg::McuCommand;
    addBtn("开门",  "⤒", TouchButton::Success, A::CMD_OPEN_DOOR);
    addBtn("关门",  "⤓", TouchButton::Primary, A::CMD_CLOSE_DOOR);
    addBtn("推送",  "→", TouchButton::Warning, A::CMD_PUSH);
    addBtn("回退",  "←", TouchButton::Warning, A::CMD_RETRACT);
    addBtn("停止",  "■", TouchButton::Ghost,   A::CMD_RESET);

    return f;
}

void ManualPage::onCargoCommand(int cargo_id, int action) {
    if (!bridge_) return;
    bridge_->publishMcuCommand(static_cast<uint8_t>(action), cargo_id);
}

} // namespace agv::ui
