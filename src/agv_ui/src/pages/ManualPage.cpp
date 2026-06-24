#include "agv_ui/pages/ManualPage.h"
#include "agv_ui/widgets/HoldButton.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QGridLayout>
#include <QHideEvent>
#include <QShowEvent>
#include <QLabel>
#include <QFrame>
#include <QButtonGroup>
#include <QComboBox>
#include <QPushButton>
#include <QJsonDocument>
#include <QJsonObject>
#include <QScrollArea>
#include <QSpinBox>
#include <QStringList>
#include <QTimer>
#include <QMessageBox>
#include <QGraphicsDropShadowEffect>

namespace agv::ui {

using namespace theme;

namespace {

QString densoRpcRequestJson(
    const QString& device, const QString& op, int id = 0, const QJsonObject& params = {}) {
    QJsonObject body;
    const QStringList reserved = {"cmd", "device", "op", "id"};
    for (auto it = params.begin(); it != params.end(); ++it) {
        if (reserved.contains(it.key())) continue;
        body[it.key()] = it.value();
    }
    body["cmd"] = "rpc";
    body["device"] = device;
    body["op"] = op;
    if (id > 0) body["id"] = id;
    return QString::fromUtf8(QJsonDocument(body).toJson(QJsonDocument::Compact));
}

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

    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(12);

    auto* header = new QHBoxLayout;
    header->setSpacing(12);
    auto* btnBack = new TouchButton(QString::fromUtf8("返回主界面"), TouchButton::Ghost);
    btnBack->setIconText(QString::fromUtf8("←"));
    btnBack->setMinimumWidth(180);
    btnBack->setMinimumHeight(56);
    auto* title = new QLabel(QString::fromUtf8("手动控制"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    header->addWidget(btnBack);
    header->addWidget(title, 1);
    root->addLayout(header);

    auto* content = new QHBoxLayout;
    content->setSpacing(kCardGap);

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

    content->addWidget(leftCard, 2);

    // ===== Right: Denso cabin manual test panel =====
    auto* rightCard = card();
    auto* rightLay = new QVBoxLayout(rightCard);
    rightLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    rightLay->setSpacing(12);
    rightLay->addWidget(sectionTitle("电装箱体手动测试"));
    auto* densoScroll = new QScrollArea;
    densoScroll->setWidgetResizable(true);
    densoScroll->setFrameShape(QFrame::NoFrame);
    densoScroll->setStyleSheet("background:transparent;");
    densoScroll->viewport()->setStyleSheet("background:transparent;");
    densoScroll->setWidget(buildDensoPanel());
    rightLay->addWidget(densoScroll, 1);
    content->addWidget(rightCard, 3);
    root->addLayout(content, 1);

    // Periodic re-publisher (10 Hz). cmd_vel is rate-limited at the wheel
    // driver, so we keep sending while a button is held to act as deadman.
    repeat_timer_ = new QTimer(this);
    repeat_timer_->setInterval(100);
    connect(repeat_timer_, &QTimer::timeout, this, &ManualPage::publishTwistTick);
    connect(btnBack, &TouchButton::clicked, this, [this]() { emit backRequested(); });
    if (bridge_) {
        connect(bridge_, &RosBridge::densoCabinStateChanged,
                this, &ManualPage::updateDensoCabinState);
        connect(bridge_, &RosBridge::mcuRpcResultForRequest,
                this, &ManualPage::handleDensoEnableResult);
    }
}

void ManualPage::showEvent(QShowEvent* e) {
    QWidget::showEvent(e);
    if (bridge_) {
        bridge_->setWheelEnable(true);
    }
}

void ManualPage::hideEvent(QHideEvent* e) {
    QWidget::hideEvent(e);
    // Stop any held direction so cmd_vel goes to zero before we release.
    setHeldDir(Dir::None);
    if (bridge_) {
        bridge_->releaseManualCmdVel();
        bridge_->setWheelEnable(false);
    }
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
        {"高速",  0.72, 1.00},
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
        case 2: v_step_ = 0.72; w_step_ = 1.00; break;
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

QWidget* ManualPage::buildDensoPanel() {
    auto* w = new QWidget;
    w->setStyleSheet("background:transparent;");
    auto* lay = new QVBoxLayout(w);
    lay->setContentsMargins(0, 0, 0, 0);
    lay->setSpacing(10);

    auto* top = new QFrame;
    top->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));
    auto* topLay = new QGridLayout(top);
    topLay->setContentsMargins(12, 10, 12, 10);
    topLay->setSpacing(8);

    auto addTopButton = [this, topLay](int row, int col, const QString& text,
                                       TouchButton::Variant variant, auto handler) {
        auto* b = new TouchButton(text, variant);
        b->setMinimumHeight(44);
        connect(b, &TouchButton::clicked, this, handler);
        topLay->addWidget(b, row, col);
    };

    addTopButton(0, 0, "上门打开", TouchButton::Primary,
                 [this](){ sendDensoDoorCommand(1, "open"); });
    addTopButton(0, 1, "上门关闭", TouchButton::Primary,
                 [this](){ sendDensoDoorCommand(1, "close"); });
    addTopButton(0, 2, "下门打开", TouchButton::Primary,
                 [this](){ sendDensoDoorCommand(2, "open"); });
    addTopButton(0, 3, "下门关闭", TouchButton::Primary,
                 [this](){ sendDensoDoorCommand(2, "close"); });
    addTopButton(1, 0, "上门停止", TouchButton::Ghost,
                 [this](){ sendDensoDoorCommand(1, "stop"); });
    addTopButton(1, 1, "下门停止", TouchButton::Ghost,
                 [this](){ sendDensoDoorCommand(2, "stop"); });
    addTopButton(1, 2, "XYZ回原点", TouchButton::Warning,
                 [this](){
                     sendDensoXyzHome();
                 });
    addTopButton(1, 3, "TOF距离", TouchButton::Ghost,
                 [this](){
                     ensureDensoHardwareEnabled();
                     if (bridge_) bridge_->sendDensoRpc("sensor", "tof_read", 0);
                 });
    topLay->setColumnStretch(2, 1);
    topLay->setColumnStretch(3, 1);
    lay->addWidget(top);

    auto* debugBox = new QFrame;
    debugBox->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));
    auto* debugLay = new QGridLayout(debugBox);
    debugLay->setContentsMargins(12, 10, 12, 10);
    debugLay->setSpacing(8);

    auto* doorLabel = new QLabel(QString::fromUtf8("仓门"));
    doorLabel->setStyleSheet(QString("color:%1; background:transparent; font-weight:700;").arg(kText.name()));
    denso_door_select_ = new QComboBox;
    denso_door_select_->addItem(QString::fromUtf8("上门"), "upper");
    denso_door_select_->addItem(QString::fromUtf8("下门"), "lower");
    denso_door_select_->setMinimumHeight(42);

    auto* slotLabel = new QLabel(QString::fromUtf8("仓位"));
    slotLabel->setStyleSheet(QString("color:%1; background:transparent; font-weight:700;").arg(kText.name()));
    denso_slot_select_ = new QSpinBox;
    denso_slot_select_->setRange(1, 6);
    denso_slot_select_->setValue(1);
    denso_slot_select_->setMinimumHeight(42);

    auto addDebugButton = [this, debugLay](int row, int col, const QString& text,
                                           TouchButton::Variant variant, auto handler) {
        auto* b = new TouchButton(text, variant);
        b->setMinimumHeight(44);
        connect(b, &TouchButton::clicked, this, handler);
        debugLay->addWidget(b, row, col);
    };

    debugLay->addWidget(doorLabel, 0, 0);
    debugLay->addWidget(denso_door_select_, 0, 1);
    debugLay->addWidget(slotLabel, 0, 2);
    debugLay->addWidget(denso_slot_select_, 0, 3);
    addDebugButton(1, 0, QString::fromUtf8("取样"), TouchButton::Success,
                   [this](){ sendDensoDebugSequence("debug_pickup"); });
    addDebugButton(1, 1, QString::fromUtf8("放样"), TouchButton::Primary,
                   [this](){ sendDensoDebugSequence("debug_unload"); });
    addDebugButton(1, 2, QString::fromUtf8("急停"), TouchButton::Warning,
                   [this](){ sendDensoEmergencyStop(); });
    addDebugButton(1, 3, QString::fromUtf8("Y中位标定"), TouchButton::Ghost,
                   [this](){ sendDensoCalibrateYMid(); });
    addDebugButton(2, 0, QString::fromUtf8("上门标定"), TouchButton::Ghost,
                   [this](){ sendDensoCalibrateDoor("upper"); });
    addDebugButton(2, 1, QString::fromUtf8("下门标定"), TouchButton::Ghost,
                   [this](){ sendDensoCalibrateDoor("lower"); });
    denso_status_label_ = new QLabel(QString::fromUtf8("下位机状态: --"));
    denso_status_label_->setStyleSheet(QString("color:%1; background:transparent; padding:4px;").arg(kTextDim.name()));
    denso_status_label_->setWordWrap(true);
    debugLay->addWidget(denso_status_label_, 2, 2, 1, 2);
    lay->addWidget(debugBox);

    auto* latchBox = new QFrame;
    latchBox->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));
    auto* latchLay = new QGridLayout(latchBox);
    latchLay->setContentsMargins(12, 10, 12, 10);
    latchLay->setSpacing(8);
    auto addLatchButton = [this, latchLay](int row, int col, const QString& text,
                                           TouchButton::Variant variant, auto handler) {
        auto* b = new TouchButton(text, variant);
        b->setMinimumHeight(44);
        connect(b, &TouchButton::clicked, this, handler);
        latchLay->addWidget(b, row, col);
    };
    addLatchButton(0, 0, QString::fromUtf8("卡扣上升"), TouchButton::Success,
                   [this](){ sendDensoElectricLatchJog("up"); });
    addLatchButton(0, 1, QString::fromUtf8("卡扣缩回"), TouchButton::Primary,
                   [this](){ sendDensoElectricLatchJog("retract"); });
    addLatchButton(0, 2, QString::fromUtf8("卡扣停止"), TouchButton::Ghost,
                   [this](){ sendDensoElectricLatchStop(); });
    latchLay->setColumnStretch(0, 1);
    latchLay->setColumnStretch(1, 1);
    latchLay->setColumnStretch(2, 1);
    lay->addWidget(latchBox);

    auto* doorJogBox = new QFrame;
    doorJogBox->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));
    auto* doorJogLay = new QGridLayout(doorJogBox);
    doorJogLay->setContentsMargins(12, 10, 12, 10);
    doorJogLay->setSpacing(8);
    auto addDoorAction = [this, doorJogLay](int row, int col, const QString& text,
                                            int motor_id, const QString& op) {
        auto* b = new TouchButton(text, TouchButton::Primary);
        b->setMinimumHeight(42);
        connect(b, &TouchButton::clicked, this, [this, motor_id, op](){ sendDensoDoorCommand(motor_id, op); });
        doorJogLay->addWidget(b, row, col);
    };
    addDoorAction(0, 0, "上门开", 1, "open");
    addDoorAction(0, 1, "上门关", 1, "close");
    addDoorAction(0, 2, "下门开", 2, "open");
    addDoorAction(0, 3, "下门关", 2, "close");
    auto* upperZero = new TouchButton("上门设零", TouchButton::Ghost);
    auto* lowerZero = new TouchButton("下门设零", TouchButton::Ghost);
    upperZero->setMinimumHeight(42);
    lowerZero->setMinimumHeight(42);
    connect(upperZero, &TouchButton::clicked, this, [this](){ sendDensoDoorZero(1); });
    connect(lowerZero, &TouchButton::clicked, this, [this](){ sendDensoDoorZero(2); });
    doorJogLay->addWidget(upperZero, 1, 0, 1, 2);
    doorJogLay->addWidget(lowerZero, 1, 2, 1, 2);
    lay->addWidget(doorJogBox);

    auto* axisBox = new QFrame;
    axisBox->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));
    auto* axisLay = new QGridLayout(axisBox);
    axisLay->setContentsMargins(12, 10, 12, 10);
    axisLay->setSpacing(8);
    const QStringList axisNames = {"X", "Y", "ZZ"};
    for (int axis = 1; axis <= 3; ++axis) {
        auto* name = new QLabel(axisNames[axis - 1]);
        name->setStyleSheet(QString("color:%1; background:transparent; font-weight:700;").arg(kText.name()));
        auto* minus = new HoldButton("-", HoldButton::Primary);
        auto* plus = new HoldButton("+", HoldButton::Primary);
        auto* home = new TouchButton("回原", TouchButton::Warning);
        auto* zero = new TouchButton("设零", TouchButton::Ghost);
        for (auto* b : {minus, plus}) b->setMinimumHeight(42);
        home->setMinimumHeight(42);
        zero->setMinimumHeight(42);
        connect(minus, &QPushButton::pressed, this, [this, axis](){ sendDensoAxisJog(axis, "jog_reverse"); });
        connect(minus, &QPushButton::released, this, [this, axis](){ sendDensoAxisJog(axis, "jog_stop"); });
        connect(plus, &QPushButton::pressed, this, [this, axis](){ sendDensoAxisJog(axis, "jog_forward"); });
        connect(plus, &QPushButton::released, this, [this, axis](){ sendDensoAxisJog(axis, "jog_stop"); });
        connect(home, &TouchButton::clicked, this, [this, axis](){ sendDensoAxisHome(axis); });
        connect(zero, &TouchButton::clicked, this, [this, axis](){ sendDensoAxisZero(axis); });
        axisLay->addWidget(name, axis - 1, 0);
        axisLay->addWidget(minus, axis - 1, 1);
        axisLay->addWidget(plus, axis - 1, 2);
        axisLay->addWidget(home, axis - 1, 3);
        axisLay->addWidget(zero, axis - 1, 4);
    }
    lay->addWidget(axisBox);

    auto* grid = new QGridLayout;
    grid->setSpacing(10);
    for (int slot = 1; slot <= 6; ++slot) {
        const int row = (slot - 1) / 2;
        const int col = (slot - 1) % 2;
        grid->addWidget(buildDensoSlotPanel(slot), row, col);
    }
    lay->addLayout(grid, 1);
    return w;
}

QWidget* ManualPage::buildDensoSlotPanel(int slot) {
    auto* f = new QFrame;
    f->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:12px; }")
        .arg("#f8fafc", kBorder.name()));

    auto* lay = new QVBoxLayout(f);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    const QString slot_names[] = {
        "1仓", "2仓", "3仓", "4仓", "5仓", "6仓",
    };
    auto* head = new QLabel(slot_names[slot - 1]);
    head->setFont(fontHeadline());
    head->setStyleSheet(QString("color:%1; background:transparent;").arg(kText.name()));
    lay->addWidget(head);

    auto addBtn = [this, lay](const QString& text, TouchButton::Variant variant,
                              auto handler) {
        auto* b = new TouchButton(text, variant);
        b->setMinimumHeight(48);
        connect(b, &TouchButton::clicked, this, handler);
        lay->addWidget(b);
    };

    addBtn("XYZ到仓", TouchButton::Primary,
           [this, slot](){
               sendDensoRpcAfterHardwareEnabled("xyz", "move_slot", 0, QJsonObject{{"slot", slot}});
           });
    addBtn("入仓", TouchButton::Success,
           [this, slot](){ sendDensoSlotRoll(slot, "in"); });
    addBtn("出仓", TouchButton::Warning,
           [this, slot](){ sendDensoSlotRoll(slot, "out"); });
    addBtn("停止", TouchButton::Ghost,
           [this, slot](){ if (bridge_) bridge_->sendDensoRpc("slot", "stop", slot); });
    addBtn("标定仓位", TouchButton::Primary,
           [this, slot](){ sendDensoCalibrateSlot(slot); });

    auto addHoldRoll = [this, lay](const QString& text, HoldButton::Variant variant,
                                   auto on_press, auto on_release) {
        auto* b = new HoldButton(text, variant);
        b->setMinimumHeight(48);
        connect(b, &QPushButton::pressed, this, on_press);
        connect(b, &QPushButton::released, this, on_release);
        lay->addWidget(b);
    };
    addHoldRoll("按住入", HoldButton::Primary,
                [this, slot](){ sendDensoSlotRoll(slot, "in"); },
                [this, slot](){ sendDensoSlotStop(slot); });
    addHoldRoll("按住出", HoldButton::Primary,
                [this, slot](){ sendDensoSlotRoll(slot, "out"); },
                [this, slot](){ sendDensoSlotStop(slot); });

    return f;
}

void ManualPage::ensureDensoHardwareEnabled() {
    if (!bridge_) return;
    bridge_->requestMcuRpc(densoRpcRequestJson(
        "config", "set_denso_hw", 0, QJsonObject{{"enabled", 1}}));
}

void ManualPage::sendDensoRpcAfterHardwareEnabled(
    const QString& device, const QString& op, int id, const QJsonObject& params) {
    if (!bridge_) return;
    pending_denso_enable_request_json_ = densoRpcRequestJson(
        "config", "set_denso_hw", 0, QJsonObject{{"enabled", 1}});
    pending_denso_action_request_json_ = densoRpcRequestJson(device, op, id, params);
    if (denso_status_label_) {
        denso_status_label_->setText(QString::fromUtf8("下位机状态: 正在启用电装下位机..."));
    }
    emit bridge_->notification(
        "info", QString::fromUtf8("电装动作请求已发起: %1/%2").arg(device, op));
    bridge_->requestMcuRpc(pending_denso_enable_request_json_);
}

void ManualPage::handleDensoEnableResult(
    const QString& request_json, bool success, const QString& response_json, const QString& detail) {
    Q_UNUSED(response_json);
    if (pending_denso_enable_request_json_.isEmpty()
        || request_json != pending_denso_enable_request_json_) {
        return;
    }

    const QString action_json = pending_denso_action_request_json_;
    pending_denso_enable_request_json_.clear();
    pending_denso_action_request_json_.clear();

    if (!success || action_json.isEmpty()) {
        if (denso_status_label_) {
            denso_status_label_->setText(QString::fromUtf8("下位机状态: 启用失败 - ") + detail);
        }
        return;
    }
    bridge_->requestMcuRpc(action_json);
}

void ManualPage::sendDensoDoorCommand(int motor_id, const QString& op) {
    if (!bridge_) return;
    sendDensoRpcAfterHardwareEnabled("door", op, motor_id);
}

void ManualPage::sendDensoDoorZero(int motor_id) {
    if (!bridge_) return;
    bridge_->sendDensoRpc("door", "set_zero", motor_id);
}

void ManualPage::sendDensoAxisJog(int axis, const QString& op) {
    if (!bridge_) return;
    if (op == "jog_forward") {
        bridge_->sendDensoRpc("xyz", "jog_forward", axis);
    } else if (op == "jog_reverse") {
        bridge_->sendDensoRpc("xyz", "jog_reverse", axis);
    } else {
        bridge_->sendDensoRpc("xyz", "jog_stop", axis);
    }
}

bool ManualPage::confirmDensoXyzHome(const QString& target) {
    const auto choice = QMessageBox::warning(
        this,
        QString::fromUtf8("确认XYZ回原"),
        QString::fromUtf8("%1回原前请确认平台处于安全位置，继续可能发生撞机。是否继续？").arg(target),
        QMessageBox::Yes | QMessageBox::No,
        QMessageBox::No);
    return choice == QMessageBox::Yes;
}

void ManualPage::sendDensoXyzHome() {
    if (!bridge_) return;
    if (!confirmDensoXyzHome(QString::fromUtf8("XYZ"))) return;
    sendDensoRpcAfterHardwareEnabled("xyz", "home");
}

void ManualPage::sendDensoAxisHome(int axis) {
    if (!bridge_) return;
    QString target = QString::fromUtf8("XYZ");
    if (axis == 1) {
        target = QString::fromUtf8("X轴");
    } else if (axis == 2) {
        target = QString::fromUtf8("Y轴");
    } else if (axis == 3) {
        target = QString::fromUtf8("ZZ轴");
    }
    if (!confirmDensoXyzHome(target)) return;
    sendDensoRpcAfterHardwareEnabled("xyz", "home_axis", axis);
}

void ManualPage::sendDensoAxisZero(int axis) {
    if (!bridge_) return;
    bridge_->sendDensoRpc("xyz", "set_zero", axis);
}

void ManualPage::sendDensoSlotRoll(int slot, const QString& direction) {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    bridge_->sendDensoRpc("slot", "roll", slot, QJsonObject{{"direction", direction}});
}

void ManualPage::sendDensoSlotStop(int slot) {
    if (!bridge_) return;
    bridge_->sendDensoRpc("slot", "stop", slot);
}

void ManualPage::sendDensoPlatformRoll(const QString& direction) {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    bridge_->sendDensoRpc("slot", "platform_roll", 0, QJsonObject{{"direction", direction}});
}

void ManualPage::sendDensoPlatformStop() {
    if (!bridge_) return;
    bridge_->sendDensoRpc("slot", "stop", 0);
}

void ManualPage::sendDensoElectricLatchJog(const QString& op) {
    if (!bridge_) return;
    sendDensoRpcAfterHardwareEnabled("electric_latch", op, 0,
        QJsonObject{{"speed", 500}, {"duration_ms", 2000}});
}

void ManualPage::sendDensoElectricLatchStop() {
    if (!bridge_) return;
    bridge_->sendDensoRpc("electric_latch", "stop");
}

void ManualPage::sendDensoCalibrateSlot(int slot) {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    bridge_->sendDensoRpc("config", "calibrate_slot", slot);
}

QString ManualPage::selectedDensoDoor() const {
    if (!denso_door_select_) return "upper";
    const QString door = denso_door_select_->currentData().toString();
    return door.isEmpty() ? QString("upper") : door;
}

int ManualPage::selectedDensoSlot() const {
    if (!denso_slot_select_) return 1;
    return denso_slot_select_->value();
}

void ManualPage::sendDensoDebugSequence(const QString& op) {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    QJsonObject params;
    params["slot"] = selectedDensoSlot();
    params["door"] = selectedDensoDoor();
    params["delay_ms"] = 10000;
    bridge_->sendDensoRpc("sequence", op, 0, params);
}

void ManualPage::sendDensoEmergencyStop() {
    if (!bridge_) return;
    bridge_->sendDensoRpc("estop", "stop");
    bridge_->sendDensoRpc("sequence", "stop", 0, QJsonObject{{"clear_queue", 1}});
    bridge_->sendDensoRpc("xyz", "stop");
    bridge_->sendDensoRpc("slot", "stop", 0);
}

void ManualPage::sendDensoCalibrateYMid() {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    bridge_->sendDensoRpc("config", "calibrate_y_mid");
}

void ManualPage::sendDensoCalibrateDoor(const QString& door) {
    if (!bridge_) return;
    ensureDensoHardwareEnabled();
    bridge_->sendDensoRpc("config", "calibrate_door", 0, QJsonObject{{"door", door}});
}

void ManualPage::updateDensoCabinState(const QString& summary) {
    if (!denso_status_label_) return;
    denso_status_label_->setText(QString::fromUtf8("下位机状态: ") + summary);
}

} // namespace agv::ui
