#include "agv_ui/pages/HomePage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QPixmap>
#include <QSize>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QFrame* makePanel(QWidget* child) {
    auto* frame = new QFrame;
    frame->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(frame);
    lay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    lay->addWidget(child);
    return frame;
}

TouchButton* makeModeButton(
    const QString& icon,
    const QString& title,
    const QString& subtitle,
    TouchButton::Variant variant) {
    auto* btn = new TouchButton(title + "\n" + subtitle, variant);
    btn->setIconText(icon);
    btn->setMinimumHeight(138);
    btn->setMinimumWidth(316);
    btn->setStyleSheet(btn->styleSheet() + QString(
        "QPushButton { text-align:left; padding-left:26px; font-size:20px; }"));
    return btn;
}
} // namespace

HomePage::HomePage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(28, 22, 28, 22);
    root->setSpacing(24);

    auto* leftPanel = new QFrame;
    leftPanel->setStyleSheet(QString(
        "background:%1; border-radius:8px;").arg(kBgSurface.name()));
    auto* left = new QVBoxLayout(leftPanel);
    left->setContentsMargins(28, 26, 28, 26);
    left->setSpacing(18);

    auto* title = new QLabel(QString::fromUtf8("AGV 任务主界面"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    left->addWidget(title);

    const auto map = AppState::instance().currentMapEntry();
    const QString mapName = map ? map->display_name : QString::fromUtf8("等待地图");
    auto* sub = new QLabel(QString::fromUtf8("当前导航地图: %1").arg(mapName));
    sub->setFont(fontBody());
    sub->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    left->addWidget(sub);

    auto* robot = new QLabel;
    robot->setAlignment(Qt::AlignCenter);
    robot->setMinimumHeight(320);
    robot->setStyleSheet(QString(
        "background:#f8fafc; color:%1; border-radius:8px; border:1px solid %2;")
        .arg(kAccent.name(), kBorderSoft.name()));
    const QPixmap robotPixmap(":/assets/agv-t300-logistics.png");
    if (!robotPixmap.isNull()) {
        robot->setPixmap(robotPixmap.scaled(
            QSize(340, 360), Qt::KeepAspectRatio, Qt::SmoothTransformation));
    } else {
        robot->setText(QString::fromUtf8("AGV T300"));
        robot->setFont(fontTitle());
    }
    left->addWidget(robot, 1);

    auto* hint = new QLabel(QString::fromUtf8("预览界面时可进入各页面查看布局；未启动后台时不会执行导航或建图。"));
    hint->setWordWrap(true);
    hint->setFont(fontCaption());
    hint->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    left->addWidget(hint);
    root->addWidget(leftPanel, 3);

    auto* gridWidget = new QWidget;
    auto* grid = new QGridLayout(gridWidget);
    grid->setSpacing(18);
    grid->setContentsMargins(0, 0, 0, 0);
    grid->setColumnStretch(0, 0);
    grid->setColumnStretch(1, 1);
    grid->setColumnStretch(2, 0);

    auto* btnCruise = makeModeButton(QString::fromUtf8("↺"), QString::fromUtf8("巡航"),
                                     QString::fromUtf8("路线巡检"), TouchButton::Primary);
    auto* btnDelivery = makeModeButton(QString::fromUtf8("▣"), QString::fromUtf8("配送"),
                                       QString::fromUtf8("选择目标点"), TouchButton::Success);
    auto* btnManual = makeModeButton(QString::fromUtf8("✋"), QString::fromUtf8("手动"),
                                     QString::fromUtf8("保留原页面"), TouchButton::Ghost);
    auto* btnHistory = makeModeButton(QString::fromUtf8("◷"), QString::fromUtf8("历史"),
                                      QString::fromUtf8("查看记录"), TouchButton::Ghost);
    auto* btnSettings = makeModeButton(QString::fromUtf8("⚙"), QString::fromUtf8("设置"),
                                       QString::fromUtf8("地图与任务"), TouchButton::Ghost);

    grid->addWidget(btnCruise, 0, 0);
    grid->addWidget(btnDelivery, 1, 0);
    grid->addWidget(btnManual, 0, 2, Qt::AlignRight);
    grid->addWidget(btnHistory, 1, 2, Qt::AlignRight);
    grid->addWidget(btnSettings, 2, 2, Qt::AlignRight);

    root->addWidget(makePanel(gridWidget), 4);

    connect(btnDelivery, &TouchButton::clicked, this, [this]() { emit deliveryRequested(); });
    connect(btnCruise, &TouchButton::clicked, this, [this]() { emit cruiseRequested(); });
    connect(btnManual, &TouchButton::clicked, this, [this]() { emit manualRequested(); });
    connect(btnHistory, &TouchButton::clicked, this, [this]() { emit historyRequested(); });
    connect(btnSettings, &TouchButton::clicked, this, [this]() { emit settingsRequested(); });
}

} // namespace agv::ui
