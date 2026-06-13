#include "agv_ui/pages/NewMapPage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/MapCanvas.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QDateTime>
#include <QDir>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QInputDialog>
#include <QLabel>
#include <QLineEdit>
#include <QSizePolicy>
#include <QTimer>
#include <QVBoxLayout>

namespace agv::ui {

using namespace theme;

namespace {
QFrame* makeCard() {
    auto* card = new QFrame;
    card->setStyleSheet(QString(
        "QFrame { background:%1; border:1px solid %2; border-radius:10px; }"
        "QLabel { background:transparent; }")
        .arg(kBgSurface.name(), kBorder.name()));
    return card;
}

QLabel* makeSummaryLabel(const QString& text) {
    auto* label = new QLabel(text);
    label->setFont(fontBody());
    label->setStyleSheet(QString(
        "background:#f8fafc; border:1px solid %1; border-radius:8px;"
        " color:%2; padding:14px;")
        .arg(kBorderSoft.name(), kText.name()));
    return label;
}
} // namespace

NewMapPage::NewMapPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* root = new QHBoxLayout(this);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(16);

    auto* previewCard = makeCard();
    auto* previewLay = new QVBoxLayout(previewCard);
    previewLay->setContentsMargins(18, 16, 18, 18);
    previewLay->setSpacing(12);

    auto* head = new QHBoxLayout;
    auto* title = new QLabel(QString::fromUtf8("新建地图"));
    title->setFont(fontHeadline());
    title->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
    status_ = new QLabel(QString::fromUtf8("未建图"));
    status_->setFont(fontBody());
    status_->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    head->addWidget(title);
    head->addWidget(status_, 1);
    previewLay->addLayout(head);

    canvas_ = new MapCanvas;
    canvas_->setGoalSelectionEnabled(false);
    canvas_->setScanOverlayEnabled(true);
    previewLay->addWidget(canvas_, 1);
    root->addWidget(previewCard, 3);

    auto* controlCard = makeCard();
    auto* controls = new QVBoxLayout(controlCard);
    controls->setContentsMargins(18, 16, 18, 18);
    controls->setSpacing(14);

    auto* controlTitle = new QLabel(QString::fromUtf8("建图操作"));
    controlTitle->setFont(fontHeadline());
    controls->addWidget(controlTitle);

    map_name_ = makeSummaryLabel(QString::fromUtf8("地图名称: 未创建"));
    point_count_ = makeSummaryLabel(QString::fromUtf8("导航点数量: 0"));
    controls->addWidget(map_name_);
    controls->addWidget(point_count_);

    auto* grid = new QGridLayout;
    grid->setHorizontalSpacing(12);
    grid->setVerticalSpacing(12);
    start_btn_ = new TouchButton(QString::fromUtf8("开始建图"), TouchButton::Success);
    add_point_btn_ = new TouchButton(QString::fromUtf8("设置导航点"), TouchButton::Primary);
    save_btn_ = new TouchButton(QString::fromUtf8("保存地图"), TouchButton::Primary);
    stop_btn_ = new TouchButton(QString::fromUtf8("停止建图"), TouchButton::Warning);
    start_btn_->setIconText(QString::fromUtf8("▶"));
    add_point_btn_->setIconText(QString::fromUtf8("+"));
    save_btn_->setIconText(QString::fromUtf8("💾"));
    stop_btn_->setIconText(QString::fromUtf8("■"));
    for (auto* btn : {start_btn_, add_point_btn_, save_btn_, stop_btn_}) {
        btn->setMinimumHeight(72);
        btn->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    }
    grid->addWidget(start_btn_, 0, 0);
    grid->addWidget(add_point_btn_, 0, 1);
    grid->addWidget(save_btn_, 1, 0);
    grid->addWidget(stop_btn_, 1, 1);
    controls->addLayout(grid);
    controls->addStretch(1);
    root->addWidget(controlCard, 2);

    connect(start_btn_, &TouchButton::clicked, this, &NewMapPage::startMapping);
    connect(add_point_btn_, &TouchButton::clicked, this, &NewMapPage::addNavigationPoint);
    connect(save_btn_, &TouchButton::clicked, this, &NewMapPage::saveMap);
    connect(stop_btn_, &TouchButton::clicked, this, &NewMapPage::stopMapping);
    if (bridge_) {
        connect(bridge_, &RosBridge::mappingStartResult,
                this, &NewMapPage::onMappingStartResult);
        connect(bridge_, &RosBridge::mappingStopResult,
                this, &NewMapPage::onMappingStopResult);
        connect(bridge_, &RosBridge::mapSaveResult,
                this, &NewMapPage::onMapSaveResult);
    }
    mapping_request_timeout_ = new QTimer(this);
    mapping_request_timeout_->setSingleShot(true);
    connect(mapping_request_timeout_, &QTimer::timeout,
            this, &NewMapPage::onMappingRequestTimeout);

    refreshSummary();
}

QString NewMapPage::mapsDir() const {
    return QDir::home().filePath("agv_ws/maps");
}

QString NewMapPage::navYamlPathFor(const QString& map_id) const {
    return QDir(mapsDir()).filePath(map_id + ".nav.yaml");
}

void NewMapPage::setStatus(const QString& text, const QString& color_hex) {
    if (!status_) return;
    status_->setText(text);
    status_->setStyleSheet(QString("color:%1; background:transparent; font-weight:600;")
        .arg(color_hex));
}

void NewMapPage::refreshSummary() {
    const QString name = editing_data_.display_name.isEmpty()
        ? QString::fromUtf8("未创建")
        : editing_data_.display_name;
    if (map_name_) {
        map_name_->setText(QString::fromUtf8("地图名称: %1").arg(name));
    }
    if (point_count_) {
        point_count_->setText(QString::fromUtf8("导航点数量: %1")
            .arg(editing_data_.nav_points.size()));
    }
    if (canvas_) canvas_->update();
    updateControlState();
}

void NewMapPage::ensureEditingStartPoint() {
    editing_data_.start_point_id = "np_start";
    editing_data_.start_pose = AppState::instance().pose();
    bool found = false;
    for (auto& point : editing_data_.nav_points) {
        if (point.id == editing_data_.start_point_id) {
            point.name = QString::fromUtf8("起点");
            point.pose = editing_data_.start_pose;
            found = true;
            break;
        }
    }
    if (!found) {
        NavPoint start;
        start.id = editing_data_.start_point_id;
        start.name = QString::fromUtf8("起点");
        start.pose = editing_data_.start_pose;
        start.position_tolerance_m = editing_data_.start_tolerance_position_m;
        start.heading_tolerance_rad = editing_data_.start_tolerance_yaw_rad;
        editing_data_.nav_points.prepend(start);
    }
}

void NewMapPage::startMapping() {
    if (mapping_request_pending_) return;
    if (!ConfirmDialog::ask(this, QString::fromUtf8("开始建图"),
        QString::fromUtf8("确认进入推车建图模式?"))) {
        return;
    }
    AppState::instance().clearMap();
    mapping_request_pending_ = true;
    mapping_active_ = false;
    editing_data_ = MapNavigationData();
    editing_data_.map_id = QDateTime::currentDateTime().toString("map_yyyyMMdd_HHmmss");
    editing_data_.display_name = editing_data_.map_id;
    editing_nav_path_ = navYamlPathFor(editing_data_.map_id);
    ensureEditingStartPoint();
    setStatus(QString::fromUtf8("启动建图中"), kAccent.name());
    refreshSummary();
    updateControlState();
    mapping_request_timeout_->start(25000);
    if (bridge_) {
        bridge_->requestStartMapping();
    } else {
        onMappingStartResult(false, QString::fromUtf8("ROS 未连接"));
    }
}

void NewMapPage::stopMapping() {
    if (mapping_request_pending_) return;
    if (!ConfirmDialog::ask(this, QString::fromUtf8("停止建图"),
        QString::fromUtf8("确认停止当前建图?"))) {
        return;
    }
    mapping_request_pending_ = true;
    setStatus(QString::fromUtf8("停止建图中"), kWarning.name());
    refreshSummary();
    updateControlState();
    mapping_request_timeout_->start(25000);
    if (bridge_) {
        bridge_->requestStopMapping();
    } else {
        onMappingStopResult(false, QString::fromUtf8("ROS 未连接"));
    }
}

void NewMapPage::onMappingStartResult(bool success, const QString& message) {
    if (mapping_request_timeout_) mapping_request_timeout_->stop();
    mapping_request_pending_ = false;
    mapping_active_ = success;
    if (success) {
        setStatus(QString::fromUtf8("建图中"), kSuccess.name());
    } else {
        editing_data_ = MapNavigationData();
        editing_nav_path_.clear();
        setStatus(QString::fromUtf8("启动失败: %1").arg(message), kDanger.name());
    }
    refreshSummary();
}

void NewMapPage::onMappingStopResult(bool success, const QString& message) {
    if (mapping_request_timeout_) mapping_request_timeout_->stop();
    mapping_request_pending_ = false;
    if (success) {
        mapping_active_ = false;
        setStatus(QString::fromUtf8("已停止"), kWarning.name());
    } else {
        setStatus(QString::fromUtf8("停止失败: %1").arg(message), kDanger.name());
    }
    refreshSummary();
}

void NewMapPage::onMappingRequestTimeout() {
    mapping_request_pending_ = false;
    setStatus(QString::fromUtf8("建图服务响应超时，请稍后重试"), kDanger.name());
    refreshSummary();
    updateControlState();
}

void NewMapPage::updateControlState() {
    const bool has_map = !editing_data_.map_id.isEmpty();
    const bool idle = !mapping_request_pending_ && !map_save_pending_;
    if (start_btn_) start_btn_->setEnabled(idle && !mapping_active_);
    if (stop_btn_) stop_btn_->setEnabled(idle && mapping_active_);
    if (add_point_btn_) add_point_btn_->setEnabled(idle && has_map);
    if (save_btn_) save_btn_->setEnabled(idle && has_map);
}

void NewMapPage::addNavigationPoint() {
    if (editing_data_.map_id.isEmpty()) {
        setStatus(QString::fromUtf8("请先开始建图"), kWarning.name());
        return;
    }
    bool ok = false;
    const QString name = QInputDialog::getText(
        this,
        QString::fromUtf8("导航点命名"),
        QString::fromUtf8("导航点名称:"),
        QLineEdit::Normal,
        QString::fromUtf8("导航点%1").arg(editing_data_.nav_points.size() + 1),
        &ok);
    if (!ok || name.isEmpty()) return;

    NavPoint point;
    point.id = QString("np_%1").arg(QDateTime::currentMSecsSinceEpoch());
    point.name = name;
    point.pose = AppState::instance().pose();
    editing_data_.nav_points.push_back(point);
    setStatus(QString::fromUtf8("已添加导航点: %1").arg(name), kAccent.name());
    refreshSummary();
}

void NewMapPage::saveMap() {
    if (editing_data_.map_id.isEmpty()) {
        setStatus(QString::fromUtf8("请先开始建图"), kWarning.name());
        return;
    }
    bool ok = false;
    const QString name = QInputDialog::getText(
        this,
        QString::fromUtf8("保存地图"),
        QString::fromUtf8("地图名称:"),
        QLineEdit::Normal,
        editing_data_.display_name,
        &ok);
    if (!ok || name.isEmpty()) return;

    editing_data_.map_id = name;
    editing_data_.display_name = name;
    editing_nav_path_ = navYamlPathFor(name);
    ensureEditingStartPoint();

    QString error;
    if (saveNavigationData(editing_nav_path_, editing_data_, &error)) {
        map_save_pending_ = true;
        setStatus(QString::fromUtf8("保存地图中..."), kAccent.name());
        refreshSummary();
        if (bridge_) {
            bridge_->requestSaveMap(name);
        } else {
            onMapSaveResult(false, QString::fromUtf8("ROS 未连接"));
        }
    } else {
        setStatus(QString::fromUtf8("保存导航点失败: %1").arg(error), kDanger.name());
    }
}

void NewMapPage::onMapSaveResult(bool success, const QString& saved_path) {
    if (!map_save_pending_) return;
    map_save_pending_ = false;
    if (success) {
        setStatus(QString::fromUtf8("地图已保存: %1").arg(saved_path), kSuccess.name());
        emit mapSaved();
    } else {
        setStatus(QString::fromUtf8("保存地图失败，请重试"), kDanger.name());
    }
    refreshSummary();
}

} // namespace agv::ui
