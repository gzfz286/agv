#include "agv_ui/pages/SettingsPage.h"

#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/pages/ApiDebugPage.h"
#include "agv_ui/pages/HardwareConfigPage.h"
#include "agv_ui/pages/MapEditorPage.h"
#include "agv_ui/pages/NewMapPage.h"
#include "agv_ui/pages/TaskEditorPage.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QApplication>
#include <QDir>
#include <QFile>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QHostInfo>
#include <QLabel>
#include <QMessageBox>
#include <QNetworkInterface>
#include <QProcess>
#include <QScrollArea>
#include <QStringList>
#include <QTabWidget>
#include <QTimer>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QString readVersion() {
    QFile f("/opt/agv/VERSION");
    if (!f.open(QFile::ReadOnly)) {
        QFile f2("VERSION");
        if (!f2.open(QFile::ReadOnly)) return "P1.0";
        return QString::fromUtf8(f2.readAll().left(64)).trimmed();
    }
    return QString::fromUtf8(f.readAll().left(64)).trimmed();
}

QString primaryIp() {
    for (const auto& a : QNetworkInterface::allAddresses()) {
        if (a.protocol() == QAbstractSocket::IPv4Protocol && !a.isLoopback()) {
            return a.toString();
        }
    }
    return QString::fromUtf8("无");
}

QFrame* makeRowCard(const QString& key, const QString& val) {
    auto* card = new QFrame;
    card->setStyleSheet("background:#f8fafc; border-radius:8px;");
    auto* lay = new QHBoxLayout(card);
    lay->setContentsMargins(10, 8, 10, 8);
    auto* k = new QLabel(key);
    auto* v = new QLabel(val);
    k->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    v->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    v->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    lay->addWidget(k);
    lay->addWidget(v, 1);
    return card;
}
} // namespace

SettingsPage::SettingsPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QVBoxLayout(this);
    root->setContentsMargins(16, 14, 16, 14);
    root->setSpacing(10);

    auto* header = new QHBoxLayout;
    header->setSpacing(12);
    auto* btnBack = new TouchButton(QString::fromUtf8("返回主界面"), TouchButton::Ghost);
    btnBack->setIconText(QString::fromUtf8("←"));
    btnBack->setMinimumWidth(156);
    btnBack->setMinimumHeight(48);
    auto* title = new QLabel(QString::fromUtf8("设置"));
    title->setFont(fontTitle());
    title->setStyleSheet(QString("color:%1;").arg(kText.name()));
    auto* btnExitApp = new TouchButton(QString::fromUtf8("退出程序"), TouchButton::Danger);
    btnExitApp->setObjectName("settingsExitButton");
    btnExitApp->setIconText(QString::fromUtf8("X"));
    btnExitApp->setMinimumWidth(132);
    btnExitApp->setMinimumHeight(48);
    header->addWidget(btnBack);
    header->addWidget(title, 1);
    header->addWidget(btnExitApp);
    root->addLayout(header);

    auto* tabs = new QTabWidget;
    tabs->setDocumentMode(true);
    tabs->setStyleSheet(QString(
        "QTabWidget::pane { border:0; background:transparent; }"
        "QTabBar::tab { min-width:132px; min-height:48px; padding:0 14px;"
        " color:%1; background:#e2e8f0; border-radius:8px; margin-right:6px;"
        " font-size:17px; font-weight:600; }"
        "QTabBar::tab:selected { color:white; background:%2; }")
        .arg(kText.name(), kAccent.name()));

    hardware_page_ = new HardwareConfigPage(bridge_);
    map_editor_ = new MapEditorPage(bridge_);
    new_map_page_ = new NewMapPage(bridge_);
    task_editor_ = new TaskEditorPage(bridge_);
    api_debug_page_ = new ApiDebugPage;
    tabs->addTab(buildSystemTab(), QString::fromUtf8("⚙ 系统"));
    tabs->addTab(api_debug_page_, QString::fromUtf8("API调试"));
    tabs->addTab(hardware_page_, QString::fromUtf8("⚙ 硬件配置"));
    tabs->addTab(map_editor_, QString::fromUtf8("▧ 地图编辑"));
    tabs->addTab(new_map_page_, QString::fromUtf8("＋ 新建地图"));
    tabs->addTab(task_editor_, QString::fromUtf8("☑ 任务项"));
    root->addWidget(tabs, 1);

    connect(new_map_page_, &NewMapPage::mapSaved,
            map_editor_, &MapEditorPage::reloadMaps);
    connect(new_map_page_, &NewMapPage::mapSaved, this, [this]() {
        QTimer::singleShot(1500, map_editor_, &MapEditorPage::reloadMaps);
    });
    connect(tabs, &QTabWidget::currentChanged, this, [this, tabs](int index) {
        if (index == tabs->indexOf(map_editor_)) map_editor_->reloadMaps();
    });
    if (bridge_) {
        connect(bridge_, &RosBridge::diagnosticsModeChanged,
                this, &SettingsPage::updateDiagnosticsMode);
        connect(bridge_, &RosBridge::diagnosticsModeSetResult,
                this, &SettingsPage::onDiagnosticsModeSetResult);
        connect(bridge_, &RosBridge::dockAlignmentModeChanged,
                this, &SettingsPage::updateDockAlignmentMode);
        connect(bridge_, &RosBridge::dockAlignmentModeSetResult,
                this, &SettingsPage::onDockAlignmentModeSetResult);
        connect(bridge_, &RosBridge::tofCollisionEnabledChanged,
                this, &SettingsPage::updateTofCollisionEnabled);
        connect(bridge_, &RosBridge::tofCollisionSetResult,
                this, &SettingsPage::onTofCollisionSetResult);
        connect(bridge_, &RosBridge::phoneRemoteEnabledChanged,
                this, &SettingsPage::updatePhoneRemoteEnabled);
        connect(bridge_, &RosBridge::phoneRemoteSetResult,
                this, &SettingsPage::onPhoneRemoteSetResult);
        connect(bridge_, &RosBridge::visualDockingEnabledChanged,
                this, &SettingsPage::updateVisualDockingEnabled);
        connect(bridge_, &RosBridge::visualDockingSetResult,
                this, &SettingsPage::onVisualDockingSetResult);
        connect(bridge_, &RosBridge::depthObstacleModeChanged,
                this, &SettingsPage::updateDepthObstacleMode);
        connect(bridge_, &RosBridge::depthObstacleModeSetResult,
                this, &SettingsPage::onDepthObstacleModeSetResult);
    }
    connect(btnBack, &TouchButton::clicked, this, [this]() { emit backRequested(); });
    connect(btnExitApp, &TouchButton::clicked, this, []() {
        if (ConfirmDialog::ask(nullptr, QString::fromUtf8("退出"), QString::fromUtf8("确认退出 AGV 程序?"))) {
            qApp->quit();
        }
    });
}

QWidget* SettingsPage::buildSystemTab() {
    auto* page = new QWidget;
    auto* root = new QVBoxLayout(page);
    root->setContentsMargins(0, 8, 0, 0);
    root->setSpacing(0);

    auto* scroll = new QScrollArea;
    scroll->setObjectName("systemSettingsScroll");
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    scroll->setStyleSheet("QScrollArea#systemSettingsScroll { background:transparent; border:0; }");

    auto* content = new QWidget;
    content->setStyleSheet("background:transparent;");
    auto* grid = new QGridLayout(content);
    grid->setContentsMargins(0, 0, 0, 0);
    grid->setHorizontalSpacing(10);
    grid->setVerticalSpacing(0);
    auto* leftColumn = new QVBoxLayout;
    auto* rightColumn = new QVBoxLayout;
    leftColumn->setSpacing(8);
    rightColumn->setSpacing(8);
    leftColumn->setContentsMargins(0, 0, 0, 0);
    rightColumn->setContentsMargins(0, 0, 0, 0);
    grid->addLayout(leftColumn, 0, 0);
    grid->addLayout(rightColumn, 0, 1);
    grid->setColumnStretch(0, 1);
    grid->setColumnStretch(1, 1);
    scroll->setWidget(content);
    root->addWidget(scroll, 1);

    auto* infoCard = new QFrame;
    infoCard->setStyleSheet(qssCard());
    auto* infoLay = new QVBoxLayout(infoCard);
    infoLay->setContentsMargins(12, 10, 12, 10);
    infoLay->setSpacing(6);
    auto* hd = new QLabel(QString::fromUtf8("系统信息"));
    hd->setFont(fontHeadline());
    infoLay->addWidget(hd);
    infoLay->addWidget(makeRowCard(QString::fromUtf8("软件版本"), readVersion().split('\n').first()));
    infoLay->addWidget(makeRowCard(QString::fromUtf8("主机名"), QHostInfo::localHostName()));
    infoLay->addWidget(makeRowCard(QString::fromUtf8("IP 地址"), primaryIp()));
    infoLay->addWidget(makeRowCard(QString::fromUtf8("ROS 命名空间"), "/"));
    leftColumn->addWidget(infoCard);

    auto* speedCard = new QFrame;
    speedCard->setStyleSheet(qssCard());
    auto* speedLay = new QVBoxLayout(speedCard);
    speedLay->setContentsMargins(12, 10, 12, 10);
    speedLay->setSpacing(8);
    auto* speedHd = new QLabel(QString::fromUtf8("导航速度"));
    speedHd->setFont(fontHeadline());
    speedLay->addWidget(speedHd);
    auto* speedRow = new QHBoxLayout;
    auto* btnSlow = new TouchButton(QString::fromUtf8("低速"), TouchButton::Ghost);
    auto* btnStandard = new TouchButton(QString::fromUtf8("标准"), TouchButton::Primary);
    auto* btnFast = new TouchButton(QString::fromUtf8("快速"), TouchButton::Ghost);
    btnSlow->setIconText(QString::fromUtf8("−"));
    btnStandard->setIconText(QString::fromUtf8("●"));
    btnFast->setIconText(QString::fromUtf8("+"));
    for (auto* btn : {btnSlow, btnStandard, btnFast}) btn->setMinimumHeight(kButtonHBig);
    speedRow->addWidget(btnSlow, 1);
    speedRow->addWidget(btnStandard, 1);
    speedRow->addWidget(btnFast, 1);
    speedLay->addLayout(speedRow);
    leftColumn->addWidget(speedCard);
    rightColumn->addWidget(buildDockAlignmentModeCard());
    rightColumn->addWidget(buildVisualDockingCard());
    rightColumn->addWidget(buildPhoneRemoteCard());
    rightColumn->addWidget(buildTofCollisionCard());
    rightColumn->addWidget(buildDepthObstacleModeCard());
    rightColumn->addWidget(buildDiagnosticsModeCard());

    auto* sysCard = new QFrame;
    sysCard->setStyleSheet(qssCard());
    auto* sysLay = new QVBoxLayout(sysCard);
    sysLay->setContentsMargins(12, 10, 12, 10);
    sysLay->setSpacing(8);
    auto* sysHd = new QLabel(QString::fromUtf8("系统操作"));
    sysHd->setFont(fontHeadline());
    sysLay->addWidget(sysHd);
    auto* row = new QHBoxLayout;
    auto* btnRestart = new TouchButton(QString::fromUtf8("重启 UI"), TouchButton::Ghost);
    auto* btnExit = new TouchButton(QString::fromUtf8("退出程序"), TouchButton::Danger);
    btnRestart->setIconText(QString::fromUtf8("↻"));
    btnExit->setIconText(QString::fromUtf8("⏻"));
    btnRestart->setMinimumHeight(kButtonHBig);
    btnExit->setMinimumHeight(kButtonHBig);
    row->addWidget(btnRestart, 1);
    row->addWidget(btnExit, 1);
    sysLay->addLayout(row);
    leftColumn->addWidget(sysCard);
    leftColumn->addStretch(1);
    rightColumn->addStretch(1);

    connect(btnSlow, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("slow");
    });
    connect(btnStandard, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("standard");
    });
    connect(btnFast, &TouchButton::clicked, this, [this]() {
        if (bridge_) bridge_->requestNavigationSpeedProfile("fast");
    });
    connect(btnRestart, &TouchButton::clicked, this, []() {
        if (ConfirmDialog::ask(nullptr, QString::fromUtf8("重启"), QString::fromUtf8("确认重启 UI 程序?"))) {
            qApp->exit(42);
        }
    });
    connect(btnExit, &TouchButton::clicked, this, []() {
        if (ConfirmDialog::ask(nullptr, QString::fromUtf8("退出"), QString::fromUtf8("确认退出程序?"))) {
            qApp->quit();
        }
    });
    return page;
}

QWidget* SettingsPage::buildDockAlignmentModeCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("对接模式"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    dock_alignment_mode_label_ = new QLabel(QString::fromUtf8("测距 + 反光"));
    dock_alignment_mode_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    lay->addWidget(dock_alignment_mode_label_);

    auto* row = new QHBoxLayout;
    dock_alignment_laser_btn_ = new TouchButton(QString::fromUtf8("激光测距"), TouchButton::Ghost);
    dock_alignment_reflector_btn_ = new TouchButton(QString::fromUtf8("反光板"), TouchButton::Ghost);
    dock_alignment_hybrid_btn_ = new TouchButton(QString::fromUtf8("测距 + 反光"), TouchButton::Primary);
    dock_alignment_laser_btn_->setIconText(QString::fromUtf8("L"));
    dock_alignment_reflector_btn_->setIconText(QString::fromUtf8("R"));
    dock_alignment_hybrid_btn_->setIconText(QString::fromUtf8("H"));
    for (auto* btn : {dock_alignment_laser_btn_, dock_alignment_reflector_btn_, dock_alignment_hybrid_btn_}) {
        btn->setMinimumHeight(kButtonHBig);
    }
    row->addWidget(dock_alignment_laser_btn_, 1);
    row->addWidget(dock_alignment_reflector_btn_, 1);
    row->addWidget(dock_alignment_hybrid_btn_, 1);
    lay->addLayout(row);

    auto* hint = new QLabel(QString::fromUtf8("对接充电桩、物流柜和取放料台时使用；测距 + 反光模式由反光板识别目标，再用左右测距做末端平行和距离闭环。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(dock_alignment_laser_btn_, &TouchButton::clicked, this, [this]() {
        setDockAlignmentMode("laser_range");
    });
    connect(dock_alignment_reflector_btn_, &TouchButton::clicked, this, [this]() {
        setDockAlignmentMode("reflector");
    });
    connect(dock_alignment_hybrid_btn_, &TouchButton::clicked, this, [this]() {
        setDockAlignmentMode("hybrid");
    });
    updateDockAlignmentMode("hybrid");
    return card;
}

QWidget* SettingsPage::buildVisualDockingCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("视觉精定位"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    auto* row = new QHBoxLayout;
    visual_docking_label_ = new QLabel(QString::fromUtf8("已禁用"));
    visual_docking_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    visual_docking_toggle_btn_ = new TouchButton(QString::fromUtf8("启用视觉对接"), TouchButton::Ghost);
    visual_docking_toggle_btn_->setIconText(QString::fromUtf8("V"));
    visual_docking_toggle_btn_->setMinimumHeight(kButtonHBig);
    visual_docking_toggle_btn_->setMinimumWidth(168);
    row->addWidget(visual_docking_label_, 1);
    row->addWidget(visual_docking_toggle_btn_);
    lay->addLayout(row);

    auto* hint = new QLabel(QString::fromUtf8("用于取放样柜、充电桩等末端对接；未接入相机或标记检测器时保持禁用。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(visual_docking_toggle_btn_, &TouchButton::clicked,
            this, &SettingsPage::toggleVisualDocking);
    updateVisualDockingEnabled(false);
    return card;
}

QWidget* SettingsPage::buildPhoneRemoteCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("手机 WiFi 遥控"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    auto* row = new QHBoxLayout;
    phone_remote_label_ = new QLabel(QString::fromUtf8("已关闭"));
    phone_remote_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    phone_remote_toggle_btn_ = new TouchButton(QString::fromUtf8("开启遥控"), TouchButton::Ghost);
    phone_remote_toggle_btn_->setIconText(QString::fromUtf8("W"));
    phone_remote_toggle_btn_->setMinimumHeight(kButtonHBig);
    phone_remote_toggle_btn_->setMinimumWidth(168);
    row->addWidget(phone_remote_label_, 1);
    row->addWidget(phone_remote_toggle_btn_);
    lay->addLayout(row);

    auto* url = new QLabel(QString("http://%1:8088").arg(primaryIp()));
    url->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kAccent.name()));
    lay->addWidget(url);

    auto* hint = new QLabel(QString::fromUtf8("用手机连接同一 WiFi 后打开上方地址；关闭后手机页面不能控制车辆。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(phone_remote_toggle_btn_, &TouchButton::clicked,
            this, &SettingsPage::togglePhoneRemote);
    updatePhoneRemoteEnabled(false);
    return card;
}

QWidget* SettingsPage::buildTofCollisionCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("底盘 TOF 防撞"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    auto* row = new QHBoxLayout;
    tof_collision_label_ = new QLabel(QString::fromUtf8("已开启"));
    tof_collision_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    tof_collision_toggle_btn_ = new TouchButton(QString::fromUtf8("关闭防撞"), TouchButton::Ghost);
    tof_collision_toggle_btn_->setIconText(QString::fromUtf8("T"));
    tof_collision_toggle_btn_->setMinimumHeight(kButtonHBig);
    tof_collision_toggle_btn_->setMinimumWidth(168);
    row->addWidget(tof_collision_label_, 1);
    row->addWidget(tof_collision_toggle_btn_);
    lay->addLayout(row);

    auto* hint = new QLabel(QString::fromUtf8("仅用于底盘 TOF 现场调试；关闭后急停、硬件急停和硬件健康停车仍然生效。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(tof_collision_toggle_btn_, &TouchButton::clicked,
            this, &SettingsPage::toggleTofCollision);
    updateTofCollisionEnabled(true);
    return card;
}

QWidget* SettingsPage::buildDepthObstacleModeCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("深度相机避障"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    depth_obstacle_mode_label_ = new QLabel(QString::fromUtf8("速度避障"));
    depth_obstacle_mode_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    lay->addWidget(depth_obstacle_mode_label_);

    auto* row = new QHBoxLayout;
    depth_obstacle_off_btn_ = new TouchButton(QString::fromUtf8("关闭相机避障"), TouchButton::Ghost);
    depth_obstacle_simple_btn_ = new TouchButton(QString::fromUtf8("速度避障"), TouchButton::Primary);
    depth_obstacle_costmap_btn_ = new TouchButton(QString::fromUtf8("Local Costmap"), TouchButton::Ghost);
    depth_obstacle_off_btn_->setIconText(QString::fromUtf8("0"));
    depth_obstacle_simple_btn_->setIconText(QString::fromUtf8("S"));
    depth_obstacle_costmap_btn_->setIconText(QString::fromUtf8("C"));
    for (auto* btn : {depth_obstacle_off_btn_, depth_obstacle_simple_btn_, depth_obstacle_costmap_btn_}) {
        btn->setMinimumHeight(kButtonHBig);
    }
    row->addWidget(depth_obstacle_off_btn_, 1);
    row->addWidget(depth_obstacle_simple_btn_, 1);
    row->addWidget(depth_obstacle_costmap_btn_, 1);
    lay->addLayout(row);

    auto* hint = new QLabel(QString::fromUtf8("关闭相机避障：相机不参与导航避障；速度避障：只做近距离减速/停车；Local Costmap：点云接入 Nav2 局部代价地图。保存后需重启整个程序。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(depth_obstacle_off_btn_, &TouchButton::clicked, this, [this]() {
        setDepthObstacleMode("off");
    });
    connect(depth_obstacle_simple_btn_, &TouchButton::clicked, this, [this]() {
        setDepthObstacleMode("simple");
    });
    connect(depth_obstacle_costmap_btn_, &TouchButton::clicked, this, [this]() {
        setDepthObstacleMode("costmap");
    });
    updateDepthObstacleMode("simple");
    return card;
}

void SettingsPage::updateDockAlignmentMode(const QString& mode) {
    const QString normalized = mode.trimmed().toLower();
    dock_alignment_mode_ = (normalized == "laser_range" || normalized == "reflector" || normalized == "hybrid")
        ? normalized
        : QString::fromUtf8("hybrid");
    const bool laser = dock_alignment_mode_ == "laser_range";
    const bool reflector = dock_alignment_mode_ == "reflector";
    const bool hybrid = dock_alignment_mode_ == "hybrid";
    if (dock_alignment_mode_label_) {
        QString label = QString::fromUtf8("测距 + 反光");
        if (laser) label = QString::fromUtf8("激光测距");
        if (reflector) label = QString::fromUtf8("反光板");
        dock_alignment_mode_label_->setText(label);
    }
    if (dock_alignment_laser_btn_) {
        dock_alignment_laser_btn_->setVariant(laser ? TouchButton::Primary : TouchButton::Ghost);
        dock_alignment_laser_btn_->setEnabled(true);
    }
    if (dock_alignment_reflector_btn_) {
        dock_alignment_reflector_btn_->setVariant(reflector ? TouchButton::Primary : TouchButton::Ghost);
        dock_alignment_reflector_btn_->setEnabled(true);
    }
    if (dock_alignment_hybrid_btn_) {
        dock_alignment_hybrid_btn_->setVariant(hybrid ? TouchButton::Primary : TouchButton::Ghost);
        dock_alignment_hybrid_btn_->setEnabled(true);
    }
}

void SettingsPage::setDockAlignmentMode(const QString& mode) {
    if (dock_alignment_laser_btn_) dock_alignment_laser_btn_->setEnabled(false);
    if (dock_alignment_reflector_btn_) dock_alignment_reflector_btn_->setEnabled(false);
    if (dock_alignment_hybrid_btn_) dock_alignment_hybrid_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setDockAlignmentMode(mode);
    } else {
        updateDockAlignmentMode(dock_alignment_mode_);
    }
}

void SettingsPage::onDockAlignmentModeSetResult(bool success, const QString& /*message*/) {
    if (!success) {
        updateDockAlignmentMode(dock_alignment_mode_);
        return;
    }
    if (dock_alignment_laser_btn_) dock_alignment_laser_btn_->setEnabled(true);
    if (dock_alignment_reflector_btn_) dock_alignment_reflector_btn_->setEnabled(true);
    if (dock_alignment_hybrid_btn_) dock_alignment_hybrid_btn_->setEnabled(true);
}

void SettingsPage::updatePhoneRemoteEnabled(bool enabled) {
    phone_remote_enabled_ = enabled;
    if (phone_remote_label_) {
        phone_remote_label_->setText(phone_remote_enabled_
            ? QString::fromUtf8("已开启")
            : QString::fromUtf8("已关闭"));
    }
    if (phone_remote_toggle_btn_) {
        phone_remote_toggle_btn_->setText(phone_remote_enabled_
            ? QString::fromUtf8("关闭遥控")
            : QString::fromUtf8("开启遥控"));
        phone_remote_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::togglePhoneRemote() {
    if (phone_remote_toggle_btn_) phone_remote_toggle_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setPhoneRemoteEnabled(!phone_remote_enabled_);
    } else if (phone_remote_toggle_btn_) {
        phone_remote_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::onPhoneRemoteSetResult(bool success, const QString& /*message*/) {
    if (phone_remote_toggle_btn_) phone_remote_toggle_btn_->setEnabled(true);
    if (!success) updatePhoneRemoteEnabled(phone_remote_enabled_);
}

void SettingsPage::updateVisualDockingEnabled(bool enabled) {
    visual_docking_enabled_ = enabled;
    if (visual_docking_label_) {
        visual_docking_label_->setText(visual_docking_enabled_
            ? QString::fromUtf8("已启用")
            : QString::fromUtf8("已禁用"));
    }
    if (visual_docking_toggle_btn_) {
        visual_docking_toggle_btn_->setText(visual_docking_enabled_
            ? QString::fromUtf8("禁用视觉对接")
            : QString::fromUtf8("启用视觉对接"));
        visual_docking_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::toggleVisualDocking() {
    if (visual_docking_toggle_btn_) visual_docking_toggle_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setVisualDockingEnabled(!visual_docking_enabled_);
    } else if (visual_docking_toggle_btn_) {
        visual_docking_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::onVisualDockingSetResult(bool success, const QString& /*message*/) {
    if (visual_docking_toggle_btn_) visual_docking_toggle_btn_->setEnabled(true);
    if (!success) updateVisualDockingEnabled(visual_docking_enabled_);
}

QWidget* SettingsPage::buildDiagnosticsModeCard() {
    auto* card = new QFrame;
    card->setStyleSheet(qssCard());
    auto* lay = new QVBoxLayout(card);
    lay->setContentsMargins(12, 10, 12, 10);
    lay->setSpacing(6);

    auto* hd = new QLabel(QString::fromUtf8("运行诊断模式"));
    hd->setFont(fontHeadline());
    lay->addWidget(hd);

    auto* row = new QHBoxLayout;
    diagnostics_mode_label_ = new QLabel(QString::fromUtf8("生产模式"));
    diagnostics_mode_label_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;").arg(kText.name()));
    diagnostics_toggle_btn_ = new TouchButton(QString::fromUtf8("开启调试模式"), TouchButton::Ghost);
    diagnostics_toggle_btn_->setIconText(QString::fromUtf8("i"));
    diagnostics_toggle_btn_->setMinimumHeight(kButtonHBig);
    diagnostics_toggle_btn_->setMinimumWidth(168);
    row->addWidget(diagnostics_mode_label_, 1);
    row->addWidget(diagnostics_toggle_btn_);
    lay->addLayout(row);

    auto* hint = new QLabel(QString::fromUtf8("生产模式关闭导航调试采集，调试模式打开 TF、里程计、IMU 与日志采集。"));
    hint->setWordWrap(true);
    hint->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextDim.name()));
    lay->addWidget(hint);

    connect(diagnostics_toggle_btn_, &TouchButton::clicked,
            this, &SettingsPage::toggleDiagnosticsMode);
    updateDiagnosticsMode(QString::fromUtf8("production"));
    return card;
}

void SettingsPage::updateTofCollisionEnabled(bool enabled) {
    tof_collision_enabled_ = enabled;
    if (tof_collision_label_) {
        tof_collision_label_->setText(tof_collision_enabled_
            ? QString::fromUtf8("已开启")
            : QString::fromUtf8("已关闭"));
    }
    if (tof_collision_toggle_btn_) {
        tof_collision_toggle_btn_->setText(tof_collision_enabled_
            ? QString::fromUtf8("关闭防撞")
            : QString::fromUtf8("开启防撞"));
        tof_collision_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::toggleTofCollision() {
    if (tof_collision_toggle_btn_) tof_collision_toggle_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setTofCollisionEnabled(!tof_collision_enabled_);
    } else if (tof_collision_toggle_btn_) {
        tof_collision_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::onTofCollisionSetResult(bool success, const QString& /*message*/) {
    if (tof_collision_toggle_btn_) tof_collision_toggle_btn_->setEnabled(true);
    if (!success) updateTofCollisionEnabled(tof_collision_enabled_);
}

void SettingsPage::updateDepthObstacleMode(const QString& mode) {
    const QString normalized = mode.trimmed().toLower();
    depth_obstacle_mode_ = (normalized == "off" || normalized == "costmap")
        ? normalized
        : QString::fromUtf8("simple");
    const bool off = depth_obstacle_mode_ == "off";
    const bool simple = depth_obstacle_mode_ == "simple";
    const bool costmap = depth_obstacle_mode_ == "costmap";
    if (depth_obstacle_mode_label_) {
        QString label = QString::fromUtf8("速度避障");
        if (off) label = QString::fromUtf8("关闭相机避障");
        if (costmap) label = QString::fromUtf8("Local Costmap");
        depth_obstacle_mode_label_->setText(label);
    }
    if (depth_obstacle_off_btn_) {
        depth_obstacle_off_btn_->setVariant(off ? TouchButton::Primary : TouchButton::Ghost);
        depth_obstacle_off_btn_->setEnabled(true);
    }
    if (depth_obstacle_simple_btn_) {
        depth_obstacle_simple_btn_->setVariant(simple ? TouchButton::Primary : TouchButton::Ghost);
        depth_obstacle_simple_btn_->setEnabled(true);
    }
    if (depth_obstacle_costmap_btn_) {
        depth_obstacle_costmap_btn_->setVariant(costmap ? TouchButton::Primary : TouchButton::Ghost);
        depth_obstacle_costmap_btn_->setEnabled(true);
    }
}

void SettingsPage::setDepthObstacleMode(const QString& mode) {
    const QString normalized = mode.trimmed().toLower();
    const QString selected = (normalized == "off" || normalized == "costmap")
        ? normalized
        : QString::fromUtf8("simple");
    QString target = QString::fromUtf8("速度避障");
    if (selected == "off") target = QString::fromUtf8("关闭相机避障");
    if (selected == "costmap") target = QString::fromUtf8("Local Costmap");
    if (!ConfirmDialog::ask(this, QString::fromUtf8("切换避障模式"),
                            QString::fromUtf8("将下次启动模式保存为：%1。\n切换后需要重启整个程序才会生效。").arg(target))) {
        return;
    }
    if (depth_obstacle_off_btn_) depth_obstacle_off_btn_->setEnabled(false);
    if (depth_obstacle_simple_btn_) depth_obstacle_simple_btn_->setEnabled(false);
    if (depth_obstacle_costmap_btn_) depth_obstacle_costmap_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setDepthObstacleMode(selected);
    } else {
        updateDepthObstacleMode(depth_obstacle_mode_);
    }
}

void SettingsPage::onDepthObstacleModeSetResult(bool success, const QString& /*message*/) {
    if (depth_obstacle_off_btn_) depth_obstacle_off_btn_->setEnabled(true);
    if (depth_obstacle_simple_btn_) depth_obstacle_simple_btn_->setEnabled(true);
    if (depth_obstacle_costmap_btn_) depth_obstacle_costmap_btn_->setEnabled(true);
    if (!success) {
        updateDepthObstacleMode(depth_obstacle_mode_);
        return;
    }
    showDepthObstacleRestartDialog();
}

void SettingsPage::showDepthObstacleRestartDialog() {
    QMessageBox box(this);
    box.setIcon(QMessageBox::Information);
    box.setWindowTitle(QString::fromUtf8("需要重启"));
    box.setText(QString::fromUtf8("相机避障模式已保存，重启整个程序后生效。"));
    auto* restartButton = box.addButton(QString::fromUtf8("重启系统"), QMessageBox::AcceptRole);
    box.addButton(QString::fromUtf8("稍后重启"), QMessageBox::RejectRole);
    box.exec();
    if (box.clickedButton() == restartButton) {
        restartFullProgram();
    }
}

void SettingsPage::restartFullProgram() {
    const QString script = QDir::home().filePath("agv_ws/scripts/restart_agv_full_saved_mode.sh");
    if (!QProcess::startDetached(QString::fromUtf8("/bin/bash"), QStringList{script})) {
        QMessageBox::warning(this,
                             QString::fromUtf8("重启失败"),
                             QString::fromUtf8("无法启动重启脚本：%1").arg(script));
    }
}

void SettingsPage::updateDiagnosticsMode(const QString& mode) {
    const QString normalized = mode.trimmed().toLower();
    diagnostics_debug_enabled_ = normalized == QString::fromUtf8("debug");
    if (diagnostics_mode_label_) {
        diagnostics_mode_label_->setText(diagnostics_debug_enabled_
            ? QString::fromUtf8("调试模式")
            : QString::fromUtf8("生产模式"));
    }
    if (diagnostics_toggle_btn_) {
        diagnostics_toggle_btn_->setText(diagnostics_debug_enabled_
            ? QString::fromUtf8("切换生产模式")
            : QString::fromUtf8("开启调试模式"));
        diagnostics_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::toggleDiagnosticsMode() {
    if (diagnostics_toggle_btn_) diagnostics_toggle_btn_->setEnabled(false);
    if (bridge_) {
        bridge_->setDiagnosticsDebug(!diagnostics_debug_enabled_);
    } else if (diagnostics_toggle_btn_) {
        diagnostics_toggle_btn_->setEnabled(true);
    }
}

void SettingsPage::onDiagnosticsModeSetResult(bool success, const QString& /*message*/) {
    if (diagnostics_toggle_btn_) diagnostics_toggle_btn_->setEnabled(true);
    if (!success) updateDiagnosticsMode(diagnostics_debug_enabled_ ? QString::fromUtf8("debug") : QString::fromUtf8("production"));
}

} // namespace agv::ui
