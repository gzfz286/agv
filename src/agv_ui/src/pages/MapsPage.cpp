#include "agv_ui/pages/MapsPage.h"
#include "agv_ui/widgets/TouchButton.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/MapCanvas.h"
#include "agv_ui/AppState.h"
#include "agv_ui/MapLibrary.h"
#include "agv_ui/Theme.h"
#include "agv_ui/RosBridge.h"

#include <QCheckBox>
#include <QDir>
#include <QFrame>
#include <QHBoxLayout>
#include <QInputDialog>
#include <QLabel>
#include <QTimer>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QString navSpeedProfileLabel(const QString& profile) {
    const QString normalized = profile.trimmed().toLower();
    if (normalized == "slow") return QString::fromUtf8("低速");
    if (normalized == "fast") return QString::fromUtf8("高速");
    return QString::fromUtf8("标准");
}
} // namespace

MapsPage::MapsPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {

    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(20, 20, 20, 20);
    root->setSpacing(kCardGap);

    // ---- Left: map canvas card ----
    auto* leftCard = new QFrame;
    leftCard->setStyleSheet(qssCard());
    auto* leftLay = new QVBoxLayout(leftCard);
    leftLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    leftLay->setSpacing(10);

    auto* hd = new QLabel("地图视图");
    hd->setFont(fontHeadline());
    leftLay->addWidget(hd);

    canvas_ = new MapCanvas;
    leftLay->addWidget(canvas_, 1);

    root->addWidget(leftCard, 3);

    // ---- Right: actions ----
    auto* rightCard = new QFrame;
    rightCard->setStyleSheet(qssCard());
    auto* rightLay = new QVBoxLayout(rightCard);
    rightLay->setContentsMargins(kCardPad, kCardPad, kCardPad, kCardPad);
    rightLay->setSpacing(12);

    auto* lblHd = new QLabel("地图管理 / 导航");
    lblHd->setFont(fontHeadline());
    rightLay->addWidget(lblHd);

    status_label_ = new QLabel("● 状态: 空闲");
    status_label_->setFont(fontCaption());
    status_label_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    rightLay->addWidget(status_label_);

    profile_label_ = new QLabel(QString::fromUtf8("当前挡位: 高速"));
    profile_label_->setFont(fontCaption());
    profile_label_->setStyleSheet(QString("color:%1;").arg(kText.name()));
    rightLay->addWidget(profile_label_);

    auto* lblTip = new QLabel(
        "建图: ▶ 开始建图 → 推车走完场地 → 💾 保存地图 → ■ 停止建图\n"
        "导航: 📁 加载地图 → 🧭 启动导航 → 在地图上点击目标位置");
    lblTip->setWordWrap(true);
    lblTip->setFont(fontCaption());
    lblTip->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    rightLay->addWidget(lblTip);

    auto* chkScanOverlay = new QCheckBox("显示雷达点");
    chkScanOverlay->setChecked(true);
    chkScanOverlay->setMinimumHeight(44);
    chkScanOverlay->setStyleSheet(QString(
        "QCheckBox{color:%1;font-size:18px;spacing:12px;}"
        "QCheckBox::indicator{width:26px;height:26px;}").arg(kText.name()));
    rightLay->addWidget(chkScanOverlay);

    auto* btnStart = new TouchButton("▶  开始建图", TouchButton::Success);
    auto* btnStop  = new TouchButton("■  停止建图", TouchButton::Warning);
    auto* btnSave  = new TouchButton("💾 保存地图",  TouchButton::Primary);
    auto* btnLoad  = new TouchButton("📁 加载地图",  TouchButton::Ghost);
    btnStartNav_   = new TouchButton("🧭 启动导航",  TouchButton::Primary);
    btnStopNav_    = new TouchButton("⏸ 停止导航",   TouchButton::Warning);
    btnStart->setMinimumHeight(kButtonHBig);
    btnStop->setMinimumHeight(kButtonHBig);
    btnSave->setMinimumHeight(kButtonHBig);
    btnLoad->setMinimumHeight(kButtonHBig);
    btnStartNav_->setMinimumHeight(kButtonHBig);
    btnStopNav_->setMinimumHeight(kButtonHBig);

    rightLay->addWidget(btnStart);
    rightLay->addWidget(btnStop);
    rightLay->addWidget(btnSave);
    rightLay->addWidget(btnLoad);

    auto* navHd = new QLabel("─── 导航 ───");
    navHd->setAlignment(Qt::AlignCenter);
    navHd->setFont(fontCaption());
    navHd->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    rightLay->addWidget(navHd);

    rightLay->addWidget(btnStartNav_);
    rightLay->addWidget(btnStopNav_);
    rightLay->addStretch(1);

    root->addWidget(rightCard, 2);

    connect(btnStart, &TouchButton::clicked, this, &MapsPage::onStartMapping);
    connect(btnStop,  &TouchButton::clicked, this, &MapsPage::onStopMapping);
    connect(btnSave,  &TouchButton::clicked, this, &MapsPage::onSaveMap);
    connect(btnLoad,  &TouchButton::clicked, this, &MapsPage::onLoadMap);
    connect(btnStartNav_, &TouchButton::clicked, this, &MapsPage::onStartNav);
    connect(btnStopNav_,  &TouchButton::clicked, this, &MapsPage::onStopNav);
    connect(bridge_, &RosBridge::navigationStartResult,
            this, &MapsPage::onNavigationStartResult);
    connect(bridge_, &RosBridge::navigationSpeedProfileChanged,
            this, &MapsPage::onNavigationSpeedProfileChanged);
    connect(chkScanOverlay, &QCheckBox::toggled, this, [this](bool enabled) {
        if (canvas_) canvas_->setScanOverlayEnabled(enabled);
    });

    // Map click -> nav goal (only fires when goal_selection_ is on)
    connect(canvas_, &MapCanvas::goalSelected, this, &MapsPage::onMapGoalSelected);

    // Refresh status label periodically based on whether /map is fresh.
    connect(&AppState::instance(), &AppState::mapUpdated, this, [this]() {
        last_map_time_ = QDateTime::currentDateTime();
    });
    auto* tick = new QTimer(this);
    connect(tick, &QTimer::timeout, this, &MapsPage::onMapTick);
    tick->start(1000);
}

void MapsPage::setStatus(const QString& text, const QString& color_hex) {
    if (!status_label_) return;
    status_label_->setText(text);
    status_label_->setStyleSheet(QString("color:%1;").arg(color_hex));
}

void MapsPage::onNavigationSpeedProfileChanged(const QString& profile) {
    if (!profile_label_) return;
    profile_label_->setText(
        QString::fromUtf8("当前挡位: %1").arg(navSpeedProfileLabel(profile)));
}

void MapsPage::onStartMapping() {
    if (!ConfirmDialog::ask(this, "开始建图",
        "进入建图模式? 请确保激光雷达正常工作并环境安全。"))
        return;
    mapping_active_ = true;
    setStatus("● 状态: 启动建图中...", "#2563eb");
    bridge_->requestStartMapping();
}

void MapsPage::onStopMapping() {
    if (!ConfirmDialog::ask(this, "停止建图", "确认停止建图?"))
        return;
    mapping_active_ = false;
    setStatus("● 状态: 停止中...", "#92400e");
    bridge_->requestStopMapping();
}

void MapsPage::onSaveMap() {
    bool ok = false;
    QString name = QInputDialog::getText(this, "保存地图",
        "地图名称:", QLineEdit::Normal, "map_001", &ok);
    if (ok && !name.isEmpty()) bridge_->requestSaveMap(name);
}

void MapsPage::onLoadMap() {
    const auto latest = newestMap(scanMapLibrary(QDir::home().filePath("agv_ws/maps")));
    if (!latest) {
        setStatus("No saved map found", "#dc2626");
        return;
    }
    const QString path = !latest->posegraph_path.isEmpty()
        ? latest->posegraph_path
        : latest->yaml_path;
    if (path.isEmpty()) {
        setStatus("Latest map has no loadable posegraph/yaml", "#dc2626");
        return;
    }
    bridge_->requestLoadMap(path);
    setStatus(QString("Loaded latest map: %1").arg(latest->display_name), "#16a34a");
}

void MapsPage::onStartNav() {
    if (!ConfirmDialog::ask(this, "启动导航",
        "启动 Nav2 导航栈? 请先加载地图,启动后点击地图上的位置即下发导航目标。"))
        return;
    nav_start_pending_ = true;
    nav_active_ = false;
    if (canvas_) {
        canvas_->setGoalSelectionEnabled(false);
        canvas_->clearNavigationGoal();
    }
    setStatus("● 状态: 启动导航中...", "#2563eb");
    bridge_->requestStartNavigation();
}

void MapsPage::onStopNav() {
    nav_start_pending_ = false;
    if (!ConfirmDialog::ask(this, "停止导航", "确认停止导航?"))
        return;
    nav_active_ = false;
    if (canvas_) {
        canvas_->setGoalSelectionEnabled(false);
        canvas_->clearNavigationGoal();
    }
    setStatus("● 状态: 停止导航中...", "#92400e");
    bridge_->requestStopNavigation();
}

void MapsPage::onNavigationStartResult(bool success, const QString& message) {
    nav_start_pending_ = false;
    nav_active_ = success;
    if (canvas_) canvas_->setGoalSelectionEnabled(success);
    if (success) {
        setStatus("Nav ready - click map to set goal", "#16a34a");
    } else {
        setStatus(QString("Nav start failed: %1").arg(message), "#dc2626");
    }
}

void MapsPage::onMapGoalSelected(double world_x, double world_y) {
    if (!nav_active_) {
        if (canvas_) {
            canvas_->setGoalSelectionEnabled(false);
            canvas_->clearNavigationGoal();
        }
        setStatus("Nav not active - press Start Navigation first", "#dc2626");
        return;
    }
    if (!bridge_->publishNavGoal(world_x, world_y)) {
        nav_active_ = false;
        if (canvas_) {
            canvas_->setGoalSelectionEnabled(false);
            canvas_->clearNavigationGoal();
        }
        setStatus("Nav target not sent - start navigation first", "#dc2626");
    }
}

void MapsPage::onMapTick() {
    QString prefix;
    QString color;
    const bool map_fresh = last_map_time_.isValid() &&
        last_map_time_.msecsTo(QDateTime::currentDateTime()) < 3000;

    if (nav_start_pending_) {
        prefix = "Nav starting...";
        color = "#2563eb";
    } else if (nav_active_) {
        prefix = map_fresh
            ? "● 导航中  (在地图上点击设定目标)"
            : "● 导航启动中...";
        color = "#16a34a";
    } else if (mapping_active_) {
        prefix = map_fresh
            ? "● 建图中  (地图实时更新)"
            : "● 建图启动中...";
        color = map_fresh ? "#16a34a" : "#2563eb";
    } else {
        prefix = "● 状态: 空闲（点击 ▶ 开始建图 或 🧭 启动导航）";
        color = kTextDim.name();
    }
    setStatus(prefix, color);
}

} // namespace agv::ui
