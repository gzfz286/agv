#include "agv_ui/pages/MapEditorPage.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/NavigationData.h"
#include "agv_ui/widgets/ConfirmDialog.h"
#include "agv_ui/widgets/MapCanvas.h"
#include "agv_ui/widgets/TouchButton.h"

#include <QAbstractItemView>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QFrame>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QImage>
#include <QLabel>
#include <QListWidget>
#include <QIODevice>
#include <QPointF>
#include <QPixmap>
#include <QScrollArea>
#include <QSizePolicy>
#include <QSignalBlocker>
#include <QStringList>
#include <QSet>
#include <QVBoxLayout>
#include <algorithm>
#include <cmath>
#include <exception>
#include <limits>

#include <yaml-cpp/yaml.h>

namespace agv::ui {

using namespace theme;

namespace {
QFrame* makePanel(const QString& object_name) {
    auto* panel = new QFrame;
    panel->setObjectName(object_name);
    panel->setStyleSheet(QString(
        "QFrame#%1 { background:%2; border:1px solid %3; border-radius:10px; }"
        "QLabel { background:transparent; }")
        .arg(object_name, kBgSurface.name(), kBorder.name()));
    return panel;
}

QString selectedItemId(QListWidget* list) {
    if (!list) return {};
    const auto selected = list->selectedItems();
    if (selected.size() != 1) return {};
    return selected.first()->data(Qt::UserRole).toString();
}

SemanticRouteEdge* findRouteEdge(SemanticMapData& data, const QString& id) {
    for (auto& edge : data.route_edges) {
        if (edge.id == id) return &edge;
    }
    return nullptr;
}

bool idExists(const QVector<SemanticZone>& zones, const QString& id) {
    for (const auto& zone : zones) {
        if (zone.id == id) return true;
    }
    return false;
}

void removeReferencedEdges(SemanticMapData& data, const QSet<QString>& node_ids) {
    auto end = std::remove_if(data.route_edges.begin(), data.route_edges.end(),
        [&node_ids](const SemanticRouteEdge& edge) {
            return node_ids.contains(edge.from_id) || node_ids.contains(edge.to_id);
        });
    data.route_edges.erase(end, data.route_edges.end());
}

void removeZoneFromEdges(SemanticMapData& data, const QString& zone_id) {
    for (auto& edge : data.route_edges) {
        auto end = std::remove(edge.zone_ids.begin(), edge.zone_ids.end(), zone_id);
        edge.zone_ids.erase(end, edge.zone_ids.end());
    }
}

double pointToSegmentDistance(
    const QPointF& point,
    const QPointF& segment_start,
    const QPointF& segment_end) {
    const QPointF segment = segment_end - segment_start;
    const double length_sq = segment.x() * segment.x() + segment.y() * segment.y();
    if (length_sq <= 1e-9) {
        return std::hypot(point.x() - segment_start.x(), point.y() - segment_start.y());
    }
    const QPointF from_start = point - segment_start;
    const double t = std::clamp(
        (from_start.x() * segment.x() + from_start.y() * segment.y()) / length_sq,
        0.0,
        1.0);
    const QPointF projection = segment_start + segment * t;
    return std::hypot(point.x() - projection.x(), point.y() - projection.y());
}

struct StaticMapMetadata {
    QString image_path;
    double resolution{0.05};
    double origin_x{0.0};
    double origin_y{0.0};
};

StaticMapMetadata readStaticMapMetadata(const MapLibraryEntry& entry) {
    StaticMapMetadata meta;
    meta.image_path = entry.pgm_path;
    if (entry.yaml_path.isEmpty()) return meta;

    try {
        const QByteArray yaml_path = entry.yaml_path.toUtf8();
        const YAML::Node root = YAML::LoadFile(yaml_path.constData());
        if (root["resolution"]) meta.resolution = root["resolution"].as<double>();
        const YAML::Node origin = root["origin"];
        if (origin && origin.IsSequence() && origin.size() >= 2) {
            meta.origin_x = origin[0].as<double>();
            meta.origin_y = origin[1].as<double>();
        }
        if (root["image"]) {
            const QString image = QString::fromStdString(root["image"].as<std::string>());
            if (!image.isEmpty()) {
                QFileInfo image_info(image);
                meta.image_path = image_info.isAbsolute()
                    ? image_info.absoluteFilePath()
                    : QFileInfo(entry.yaml_path).dir().absoluteFilePath(image);
            }
        }
    } catch (const std::exception&) {
        // Keep safe defaults; the editor can still show the PGM if present.
    }
    return meta;
}
} // namespace

MapEditorPage::MapEditorPage(RosBridge* bridge, QWidget* parent)
    : QWidget(parent), bridge_(bridge) {
    auto* outer = new QVBoxLayout(this);
    outer->setContentsMargins(0, 0, 0, 0);
    outer->setSpacing(0);

    auto* pageScroll = new QScrollArea;
    pageScroll->setObjectName("mapEditorScroll");
    pageScroll->setWidgetResizable(true);
    pageScroll->setFrameShape(QFrame::NoFrame);
    pageScroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    pageScroll->setStyleSheet("QScrollArea#mapEditorScroll { background:transparent; border:0; }");

    auto* page = new QWidget;
    page->setStyleSheet("background:transparent;");
    auto* root = new QHBoxLayout(page);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(8);
    pageScroll->setWidget(page);
    outer->addWidget(pageScroll, 1);

    auto* libraryPanel = makePanel("mapLibraryPanel");
    libraryPanel->setMinimumWidth(210);
    libraryPanel->setMaximumWidth(260);
    auto* library = new QVBoxLayout(libraryPanel);
    library->setContentsMargins(8, 8, 8, 8);
    library->setSpacing(6);

    auto* libraryHeader = new QHBoxLayout;
    auto* libraryTitle = new QLabel(QString::fromUtf8("地图管理 / 地图列表"));
    libraryTitle->setFont(fontHeadline());
    libraryTitle->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
    status_ = new QLabel;
    status_->setFont(fontCaption());
    status_->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    status_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    libraryHeader->addWidget(libraryTitle);
    libraryHeader->addWidget(status_, 1);
    library->addLayout(libraryHeader);

    auto* scroll = new QScrollArea;
    scroll->setObjectName("mapLibraryScroll");
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setStyleSheet(QString(
        "QScrollArea#mapLibraryScroll { background:#f8fafc; border:1px solid %1; border-radius:8px; }")
        .arg(kBorder.name()));
    auto* body = new QWidget;
    body->setStyleSheet("background:#f8fafc;");
    cards_ = new QGridLayout(body);
    cards_->setSpacing(8);
    cards_->setContentsMargins(8, 8, 8, 8);
    scroll->setWidget(body);
    library->addWidget(scroll, 1);
    root->addWidget(libraryPanel, 0);

    auto* semanticPanel = makePanel("semanticRoutePanel");
    auto* semantic = new QVBoxLayout(semanticPanel);
    semantic->setContentsMargins(12, 10, 12, 12);
    semantic->setSpacing(8);
    auto* semanticHeader = new QHBoxLayout;
    auto* semanticTitle = new QLabel(QString::fromUtf8("路线 / 区域"));
    semanticTitle->setFont(fontHeadline());
    semanticTitle->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
    auto* zoomOut = new TouchButton(QString::fromUtf8("-"), TouchButton::Ghost);
    auto* zoomReset = new TouchButton(QString::fromUtf8("复位"), TouchButton::Ghost);
    auto* zoomIn = new TouchButton(QString::fromUtf8("+"), TouchButton::Ghost);
    for (auto* btn : {zoomOut, zoomReset, zoomIn}) {
        btn->setMinimumHeight(32);
        btn->setMaximumWidth(66);
    }
    semanticHeader->addWidget(semanticTitle);
    semanticHeader->addStretch(1);
    semanticHeader->addWidget(zoomOut);
    semanticHeader->addWidget(zoomReset);
    semanticHeader->addWidget(zoomIn);
    semantic->addLayout(semanticHeader);

    semantic_canvas_ = new MapCanvas;
    semantic_canvas_->setMinimumHeight(300);
    semantic_canvas_->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    semantic_canvas_->setGoalSelectionEnabled(false);
    semantic_canvas_->setScanOverlayEnabled(false);
    semantic->addWidget(semantic_canvas_, 4);
    connect(zoomOut, &TouchButton::clicked, semantic_canvas_, &MapCanvas::zoomOut);
    connect(zoomReset, &TouchButton::clicked, semantic_canvas_, &MapCanvas::resetView);
    connect(zoomIn, &TouchButton::clicked, semantic_canvas_, &MapCanvas::zoomIn);

    semantic_nodes_ = new QListWidget;
    semantic_edges_ = new QListWidget;
    semantic_zones_ = new QListWidget;
    semantic_nodes_->setSelectionMode(QAbstractItemView::ExtendedSelection);
    for (auto* list : {semantic_nodes_, semantic_edges_, semantic_zones_}) {
        list->setMinimumHeight(84);
        list->setStyleSheet(QString(
            "QListWidget { background:#f8fafc; border:1px solid %1; border-radius:8px; }"
            "QListWidget::item { padding:10px; color:%2; border-bottom:1px solid %3; }"
            "QListWidget::item:selected { background:%4; color:white; }")
            .arg(kBorder.name(), kText.name(), kBorderSoft.name(), kAccent.name()));
    }

    auto* routeLists = new QHBoxLayout;
    routeLists->setSpacing(8);
    auto* routeNodesPane = new QWidget;
    auto* routeNodesLayout = new QVBoxLayout(routeNodesPane);
    routeNodesLayout->setContentsMargins(0, 0, 0, 0);
    routeNodesLayout->setSpacing(4);
    routeNodesLayout->addWidget(new QLabel(QString::fromUtf8("路线点")));
    routeNodesLayout->addWidget(semantic_nodes_, 1);
    auto* routeEdgesPane = new QWidget;
    auto* routeEdgesLayout = new QVBoxLayout(routeEdgesPane);
    routeEdgesLayout->setContentsMargins(0, 0, 0, 0);
    routeEdgesLayout->setSpacing(4);
    routeEdgesLayout->addWidget(new QLabel(QString::fromUtf8("路线线段")));
    routeEdgesLayout->addWidget(semantic_edges_, 1);
    routeLists->addWidget(routeNodesPane, 1);
    routeLists->addWidget(routeEdgesPane, 1);
    semantic->addLayout(routeLists, 1);

    auto* semanticButtons = new QHBoxLayout;
    auto* addNode = new TouchButton(QString::fromUtf8("添加当前位置"), TouchButton::Primary);
    auto* connectNodes = new TouchButton(QString::fromUtf8("连接选中点"), TouchButton::Ghost);
    auto* saveSemantic = new TouchButton(QString::fromUtf8("保存路线"), TouchButton::Success);
    auto* reloadSemantic = new TouchButton(QString::fromUtf8("热加载"), TouchButton::Ghost);
    for (auto* btn : {addNode, connectNodes, saveSemantic}) {
        btn->setMinimumHeight(42);
        btn->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    }
    reloadSemantic->setMinimumHeight(42);
    reloadSemantic->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    semanticButtons->addWidget(addNode);
    semanticButtons->addWidget(connectNodes);
    semanticButtons->addWidget(saveSemantic);
    semanticButtons->addWidget(reloadSemantic);
    semantic->addLayout(semanticButtons);

    auto* edgeButtons = new QHBoxLayout;
    auto* toggleDirection = new TouchButton(QString::fromUtf8("单/双向"), TouchButton::Ghost);
    auto* toggleEnabled = new TouchButton(QString::fromUtf8("启停线段"), TouchButton::Ghost);
    auto* speedDown = new TouchButton(QString::fromUtf8("速度-"), TouchButton::Ghost);
    auto* speedUp = new TouchButton(QString::fromUtf8("速度+"), TouchButton::Ghost);
    for (auto* btn : {toggleDirection, toggleEnabled, speedDown, speedUp}) {
        btn->setMinimumHeight(38);
        btn->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
        edgeButtons->addWidget(btn);
    }
    semantic->addLayout(edgeButtons);

    semantic_status_ = new QLabel(QString::fromUtf8("启用已有地图后可编辑路线点、线段和区域"));
    semantic_status_->setWordWrap(true);
    semantic_status_->setFont(fontCaption());
    semantic_status_->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
    semantic->addWidget(semantic_status_);

    connect(addNode, &TouchButton::clicked, this, &MapEditorPage::addRouteNodeAtRobot);
    connect(connectNodes, &TouchButton::clicked, this, &MapEditorPage::connectSelectedRouteNodes);
    connect(saveSemantic, &TouchButton::clicked, this, &MapEditorPage::saveSemanticMap);
    connect(reloadSemantic, &TouchButton::clicked, this, &MapEditorPage::reloadSemanticMapRuntime);
    connect(toggleDirection, &TouchButton::clicked, this, &MapEditorPage::toggleSelectedEdgeDirection);
    connect(toggleEnabled, &TouchButton::clicked, this, &MapEditorPage::toggleSelectedEdgeEnabled);
    connect(speedDown, &TouchButton::clicked, this, &MapEditorPage::decreaseSelectedEdgeSpeed);
    connect(speedUp, &TouchButton::clicked, this, &MapEditorPage::increaseSelectedEdgeSpeed);
    connect(semantic_canvas_, &MapCanvas::mapTapped,
            this, &MapEditorPage::handleSemanticMapTap);
    connect(semantic_canvas_, &MapCanvas::goalSelected,
            this, &MapEditorPage::addZoneDraftPoint);
    connect(semantic_nodes_, &QListWidget::itemSelectionChanged,
            this, &MapEditorPage::syncSemanticSelectionFromLists);
    connect(semantic_edges_, &QListWidget::itemSelectionChanged,
            this, &MapEditorPage::syncSemanticSelectionFromLists);
    connect(semantic_zones_, &QListWidget::itemSelectionChanged,
            this, &MapEditorPage::syncSemanticSelectionFromLists);
    root->addWidget(semanticPanel, 1);

    auto* toolsPanel = makePanel("mapToolsPanel");
    toolsPanel->setMinimumWidth(168);
    toolsPanel->setMaximumWidth(190);
    auto* tools = new QVBoxLayout(toolsPanel);
    tools->setContentsMargins(8, 8, 8, 8);
    tools->setSpacing(6);
    auto* toolsTitle = new QLabel(QString::fromUtf8("区域工具"));
    toolsTitle->setFont(fontHeadline());
    toolsTitle->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
    tools->addWidget(toolsTitle);

    auto* drawForbidden = new TouchButton(QString::fromUtf8("画禁行区"), TouchButton::Danger);
    auto* drawSpeed = new TouchButton(QString::fromUtf8("画限速区"), TouchButton::Primary);
    auto* finishZone = new TouchButton(QString::fromUtf8("完成区域"), TouchButton::Success);
    auto* cancelZone = new TouchButton(QString::fromUtf8("取消区域"), TouchButton::Ghost);
    auto* deleteSelected = new TouchButton(QString::fromUtf8("删除选中"), TouchButton::Danger);
    for (auto* btn : {drawForbidden, drawSpeed, finishZone, cancelZone, deleteSelected}) {
        btn->setMinimumHeight(38);
        btn->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    }
    auto* toolGrid = new QGridLayout;
    toolGrid->setHorizontalSpacing(6);
    toolGrid->setVerticalSpacing(6);
    toolGrid->addWidget(drawForbidden, 0, 0);
    toolGrid->addWidget(drawSpeed, 0, 1);
    toolGrid->addWidget(finishZone, 1, 0);
    toolGrid->addWidget(cancelZone, 1, 1);
    toolGrid->addWidget(deleteSelected, 2, 0, 1, 2);
    tools->addLayout(toolGrid);
    tools->addWidget(new QLabel(QString::fromUtf8("区域列表")));
    tools->addWidget(semantic_zones_, 1);
    tools->addStretch(1);

    connect(drawForbidden, &TouchButton::clicked, this, &MapEditorPage::startForbiddenZoneDraft);
    connect(drawSpeed, &TouchButton::clicked, this, &MapEditorPage::startSpeedLimitZoneDraft);
    connect(finishZone, &TouchButton::clicked, this, &MapEditorPage::finishZoneDraft);
    connect(cancelZone, &TouchButton::clicked, this, &MapEditorPage::cancelZoneDraft);
    connect(deleteSelected, &TouchButton::clicked, this, &MapEditorPage::deleteSelectedSemanticItems);
    root->addWidget(toolsPanel, 0);

    reloadMaps();
}

QString MapEditorPage::mapsDir() const {
    return QDir::home().filePath("agv_ws/maps");
}

QString MapEditorPage::navYamlPathFor(const QString& map_id) const {
    return QDir(mapsDir()).filePath(map_id + ".nav.yaml");
}

QString MapEditorPage::semanticYamlPathFor(const QString& map_id) const {
    return QDir(mapsDir()).filePath(map_id + ".semantic.yaml");
}

QString MapEditorPage::activeSemanticMarkerPath() const {
    return QDir(mapsDir()).filePath(".active_semantic_map");
}

QString MapEditorPage::activeStaticMapMarkerPath() const {
    return QDir(mapsDir()).filePath(".active_static_map");
}

bool MapEditorPage::writeActiveSemanticMapMarker() {
    if (semantic_yaml_path_.isEmpty()) return false;
    QFileInfo info(activeSemanticMarkerPath());
    if (!info.dir().exists() && !info.dir().mkpath(".")) return false;
    QFile marker(activeSemanticMarkerPath());
    if (!marker.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text)) {
        return false;
    }
    marker.write(semantic_yaml_path_.toUtf8());
    marker.write("\n");
    return true;
}

bool MapEditorPage::writeActiveStaticMapMarker(const QString& map_yaml_path) {
    if (map_yaml_path.isEmpty()) return false;
    QFileInfo info(activeStaticMapMarkerPath());
    if (!info.dir().exists() && !info.dir().mkpath(".")) return false;
    QFile marker(activeStaticMapMarkerPath());
    if (!marker.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text)) {
        return false;
    }
    marker.write(map_yaml_path.toUtf8());
    marker.write("\n");
    return true;
}

void MapEditorPage::loadStaticMapPreview(const MapLibraryEntry& entry) {
    if (!semantic_canvas_) return;
    const StaticMapMetadata meta = readStaticMapMetadata(entry);
    const QImage image(meta.image_path);
    semantic_canvas_->setStaticMapImage(
        image,
        meta.resolution,
        meta.origin_x,
        meta.origin_y);
}

void MapEditorPage::loadSemanticMap(const MapLibraryEntry& entry) {
    semantic_yaml_path_ = semanticYamlPathFor(entry.map_id);
    zone_draft_points_.clear();
    route_edge_pick_mode_ = false;
    pending_edge_from_node_id_.clear();
    selected_route_node_id_.clear();
    selected_route_edge_id_.clear();
    selected_zone_id_.clear();
    semantic_data_ = SemanticMapData();
    semantic_data_.map_id = entry.map_id;
    QString error;
    if (QFile::exists(semantic_yaml_path_)) {
        if (auto loaded = loadSemanticMapData(semantic_yaml_path_, &error)) {
            semantic_data_ = *loaded;
            if (semantic_data_.map_id.isEmpty()) semantic_data_.map_id = entry.map_id;
        } else if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("语义地图读取失败: %1").arg(error));
        }
    }
    rebuildSemanticEditor();
}

void MapEditorPage::rebuildSemanticEditor() {
    if (semantic_nodes_) {
        const QSignalBlocker blocker(semantic_nodes_);
        semantic_nodes_->clear();
        for (const auto& node : semantic_data_.route_nodes) {
            auto* item = new QListWidgetItem(QString("%1  (%2, %3)")
                .arg(node.id)
                .arg(node.pose.x, 0, 'f', 2)
                .arg(node.pose.y, 0, 'f', 2));
            item->setData(Qt::UserRole, node.id);
            semantic_nodes_->addItem(item);
            item->setSelected(node.id == selected_route_node_id_);
        }
    }
    if (semantic_edges_) {
        const QSignalBlocker blocker(semantic_edges_);
        semantic_edges_->clear();
        for (const auto& edge : semantic_data_.route_edges) {
            const QString direction = edge.bidirectional
                ? QString::fromUtf8("双向")
                : QString::fromUtf8("单向");
            const QString state = edge.enabled
                ? QString::fromUtf8("启用")
                : QString::fromUtf8("停用");
            auto* item = new QListWidgetItem(QString("%1: %2 -> %3  %4m  %5  %6  %7m/s")
                .arg(edge.id, edge.from_id, edge.to_id)
                .arg(edge.distance_m, 0, 'f', 2)
                .arg(direction, state)
                .arg(edge.max_speed_mps, 0, 'f', 2));
            item->setData(Qt::UserRole, edge.id);
            semantic_edges_->addItem(item);
            item->setSelected(edge.id == selected_route_edge_id_);
        }
    }
    if (semantic_zones_) {
        const QSignalBlocker blocker(semantic_zones_);
        semantic_zones_->clear();
        for (const auto& zone : semantic_data_.zones) {
            const QString type = zone.type == "forbidden"
                ? QString::fromUtf8("禁行")
                : QString::fromUtf8("限速");
            auto* item = new QListWidgetItem(QString("%1: %2  %3点  %4m/s")
                .arg(zone.id, type)
                .arg(zone.polygon.size())
                .arg(zone.max_speed_mps, 0, 'f', 2));
            item->setData(Qt::UserRole, zone.id);
            semantic_zones_->addItem(item);
            item->setSelected(zone.id == selected_zone_id_);
        }
    }
    if (semantic_canvas_) {
        SemanticMapData display_data = semantic_data_;
        if (!zone_draft_points_.isEmpty()) {
            SemanticZone draft;
            draft.id = QString::fromUtf8("draft_zone");
            draft.type = zone_draft_type_;
            draft.max_speed_mps = zone_draft_type_ == "speed_limit" ? 0.10 : 0.0;
            draft.polygon = zone_draft_points_;
            display_data.zones.push_back(draft);
        }
        if (display_data.route_nodes.isEmpty() &&
            display_data.route_edges.isEmpty() &&
            display_data.zones.isEmpty()) {
            semantic_canvas_->clearSemanticMapOverlay();
        } else {
            semantic_canvas_->setSemanticMapOverlay(display_data);
        }
        refreshSemanticSelectionOverlay();
    }
    if (semantic_status_) {
        QString suffix;
        if (!zone_draft_points_.isEmpty()) {
            suffix = QString::fromUtf8("，正在绘制 %1 个顶点").arg(zone_draft_points_.size());
        }
        semantic_status_->setText(QString::fromUtf8("路线点 %1，线段 %2，区域 %3%4")
            .arg(semantic_data_.route_nodes.size())
            .arg(semantic_data_.route_edges.size())
            .arg(semantic_data_.zones.size())
            .arg(suffix));
    }
}

void MapEditorPage::reloadMaps() {
    maps_ = scanMapLibrary(mapsDir());
    if (status_) {
        status_->setText(QString::fromUtf8("已发现 %1 张地图").arg(maps_.size()));
    }
    rebuildMapCards();
}

void MapEditorPage::rebuildMapCards() {
    while (auto* item = cards_->takeAt(0)) {
        delete item->widget();
        delete item;
    }

    if (maps_.isEmpty()) {
        auto* empty = new QLabel(QString::fromUtf8("暂无地图"));
        empty->setAlignment(Qt::AlignCenter);
        empty->setMinimumHeight(180);
        empty->setFont(fontHeadline());
        empty->setStyleSheet(QString("color:%1; background:transparent;").arg(kTextMute.name()));
        cards_->addWidget(empty, 0, 0);
        cards_->setRowStretch(1, 1);
        return;
    }

    const int card_columns = 1;
    int row = 0;
    int col = 0;
    for (const auto& entry : maps_) {
        auto* card = new QFrame;
        card->setStyleSheet(QString(
            "QFrame { background:%1; border:1px solid %2; border-radius:8px; }"
            "QLabel { background:transparent; }")
            .arg(kBgSurface.name(), kBorderSoft.name()));
        auto* lay = new QVBoxLayout(card);
        lay->setContentsMargins(8, 8, 8, 8);
        lay->setSpacing(8);

        auto* img = new QLabel;
        img->setMinimumSize(128, 76);
        img->setAlignment(Qt::AlignCenter);
        const QImage thumb = loadMapThumbnail(entry, 180);
        if (!thumb.isNull()) {
            img->setPixmap(QPixmap::fromImage(thumb));
        } else {
            img->setText(QString::fromUtf8("地图缩略图"));
            img->setFont(fontCaption());
            img->setStyleSheet(QString("color:%1;").arg(kTextMute.name()));
        }
        img->setStyleSheet(img->styleSheet() + QString(
            "background:#f8fafc; border:1px solid %1; border-radius:6px;")
            .arg(kBorderSoft.name()));
        lay->addWidget(img);

        auto* name = new QLabel(entry.display_name);
        name->setWordWrap(true);
        name->setFont(fontBody());
        name->setStyleSheet(QString("color:%1; font-weight:700;").arg(kText.name()));
        lay->addWidget(name);

        auto* count = new QLabel(QString::fromUtf8("导航点: %1").arg(entry.nav_point_count));
        count->setFont(fontCaption());
        count->setStyleSheet(QString("color:%1;").arg(kTextDim.name()));
        lay->addWidget(count);

        auto* rowButtons = new QHBoxLayout;
        auto* use = new TouchButton(QString::fromUtf8("启用"), TouchButton::Primary);
        auto* remove = new TouchButton(QString::fromUtf8("删除"), TouchButton::Danger);
        use->setIconText(QString::fromUtf8("✓"));
        remove->setIconText(QString::fromUtf8("×"));
        for (auto* btn : {use, remove}) {
            btn->setMinimumHeight(40);
            btn->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
        }
        rowButtons->addWidget(use);
        rowButtons->addWidget(remove);
        lay->addLayout(rowButtons);

        connect(use, &TouchButton::clicked, this, [this, entry]() { activateMap(entry); });
        connect(remove, &TouchButton::clicked, this, [this, entry]() { deleteMap(entry); });

        cards_->addWidget(card, row, col);
        if (++col == card_columns) {
            col = 0;
            ++row;
        }
    }
    cards_->setRowStretch(row + 1, 1);
}

void MapEditorPage::refreshSemanticSelectionOverlay() {
    if (!semantic_canvas_) return;
    semantic_canvas_->setSemanticSelection(
        selected_route_node_id_,
        selected_route_edge_id_,
        selected_zone_id_);
}

void MapEditorPage::selectRouteNodeInList(const QString& node_id, bool extend_selection) {
    selected_route_node_id_ = node_id;
    selected_route_edge_id_.clear();
    selected_zone_id_.clear();
    if (semantic_edges_) {
        const QSignalBlocker blocker(semantic_edges_);
        semantic_edges_->clearSelection();
    }
    if (semantic_zones_) {
        const QSignalBlocker blocker(semantic_zones_);
        semantic_zones_->clearSelection();
    }
    if (semantic_nodes_) {
        const QSignalBlocker blocker(semantic_nodes_);
        if (!extend_selection) semantic_nodes_->clearSelection();
        for (int row = 0; row < semantic_nodes_->count(); ++row) {
            auto* item = semantic_nodes_->item(row);
            if (!item) continue;
            if (item->data(Qt::UserRole).toString() == node_id) {
                item->setSelected(true);
                semantic_nodes_->scrollToItem(item);
                break;
            }
        }
    }
    refreshSemanticSelectionOverlay();
}

void MapEditorPage::selectRouteEdgeInList(const QString& edge_id) {
    selected_route_node_id_.clear();
    selected_route_edge_id_ = edge_id;
    selected_zone_id_.clear();
    if (semantic_nodes_) {
        const QSignalBlocker blocker(semantic_nodes_);
        semantic_nodes_->clearSelection();
    }
    if (semantic_zones_) {
        const QSignalBlocker blocker(semantic_zones_);
        semantic_zones_->clearSelection();
    }
    if (semantic_edges_) {
        const QSignalBlocker blocker(semantic_edges_);
        semantic_edges_->clearSelection();
        for (int row = 0; row < semantic_edges_->count(); ++row) {
            auto* item = semantic_edges_->item(row);
            if (!item) continue;
            if (item->data(Qt::UserRole).toString() == edge_id) {
                item->setSelected(true);
                semantic_edges_->scrollToItem(item);
                break;
            }
        }
    }
    refreshSemanticSelectionOverlay();
}

void MapEditorPage::syncSemanticSelectionFromLists() {
    const QObject* source = sender();
    if (source == semantic_edges_) {
        selected_route_edge_id_ = selectedItemId(semantic_edges_);
        if (!selected_route_edge_id_.isEmpty()) {
            route_edge_pick_mode_ = false;
            pending_edge_from_node_id_.clear();
            selected_route_node_id_.clear();
            selected_zone_id_.clear();
            if (semantic_nodes_) {
                const QSignalBlocker blocker(semantic_nodes_);
                semantic_nodes_->clearSelection();
            }
            if (semantic_zones_) {
                const QSignalBlocker blocker(semantic_zones_);
                semantic_zones_->clearSelection();
            }
        }
    } else if (source == semantic_zones_) {
        selected_zone_id_ = selectedItemId(semantic_zones_);
        if (!selected_zone_id_.isEmpty()) {
            route_edge_pick_mode_ = false;
            pending_edge_from_node_id_.clear();
            selected_route_node_id_.clear();
            selected_route_edge_id_.clear();
            if (semantic_nodes_) {
                const QSignalBlocker blocker(semantic_nodes_);
                semantic_nodes_->clearSelection();
            }
            if (semantic_edges_) {
                const QSignalBlocker blocker(semantic_edges_);
                semantic_edges_->clearSelection();
            }
        }
    } else if (source == semantic_nodes_ && semantic_nodes_) {
        const auto selected = semantic_nodes_->selectedItems();
        selected_route_node_id_ = selected.size() == 1
            ? selected.first()->data(Qt::UserRole).toString()
            : QString();
        if (!selected_route_node_id_.isEmpty() || selected.size() > 1) {
            selected_route_edge_id_.clear();
            selected_zone_id_.clear();
            if (semantic_edges_) {
                const QSignalBlocker blocker(semantic_edges_);
                semantic_edges_->clearSelection();
            }
            if (semantic_zones_) {
                const QSignalBlocker blocker(semantic_zones_);
                semantic_zones_->clearSelection();
            }
        }
    }
    refreshSemanticSelectionOverlay();
}

QString MapEditorPage::selectNearestRouteNodeId(double world_x, double world_y) const {
    QString nearest_id;
    double nearest_distance = std::numeric_limits<double>::max();
    for (const auto& node : semantic_data_.route_nodes) {
        const double distance = std::hypot(node.pose.x - world_x, node.pose.y - world_y);
        const double threshold = std::max(0.35, node.position_tolerance_m + 0.25);
        if (distance <= threshold && distance < nearest_distance) {
            nearest_distance = distance;
            nearest_id = node.id;
        }
    }
    return nearest_id;
}

QString MapEditorPage::selectNearestRouteEdgeId(double world_x, double world_y) const {
    QString nearest_id;
    double nearest_distance = std::numeric_limits<double>::max();
    const QPointF tap(world_x, world_y);
    for (const auto& edge : semantic_data_.route_edges) {
        const auto* from = findSemanticRouteNode(semantic_data_, edge.from_id);
        const auto* to = findSemanticRouteNode(semantic_data_, edge.to_id);
        if (!from || !to) continue;
        const double distance = pointToSegmentDistance(
            tap,
            QPointF(from->pose.x, from->pose.y),
            QPointF(to->pose.x, to->pose.y));
        if (distance <= 0.35 && distance < nearest_distance) {
            nearest_distance = distance;
            nearest_id = edge.id;
        }
    }
    return nearest_id;
}

bool MapEditorPage::createRouteEdgeBetween(const QString& from_id, const QString& to_id) {
    if (from_id.isEmpty() || to_id.isEmpty() || from_id == to_id) return false;
    const auto* from = findSemanticRouteNode(semantic_data_, from_id);
    const auto* to = findSemanticRouteNode(semantic_data_, to_id);
    if (!from || !to) return false;

    SemanticRouteEdge edge;
    edge.id = QString("%1_to_%2").arg(from->id, to->id);
    const QString base_id = edge.id;
    int suffix = 2;
    auto edgeExists = [this](const QString& id) {
        for (const auto& existing : semantic_data_.route_edges) {
            if (existing.id == id) return true;
        }
        return false;
    };
    while (edgeExists(edge.id)) {
        edge.id = QString("%1_%2").arg(base_id).arg(suffix++);
    }

    edge.from_id = from->id;
    edge.to_id = to->id;
    edge.distance_m = poseDistance(from->pose, to->pose);
    edge.max_speed_mps = 0.20;
    edge.bidirectional = true;
    edge.enabled = true;
    semantic_data_.route_edges.push_back(edge);

    route_edge_pick_mode_ = false;
    pending_edge_from_node_id_.clear();
    selected_route_node_id_.clear();
    selected_route_edge_id_ = edge.id;
    selected_zone_id_.clear();
    rebuildSemanticEditor();
    selectRouteEdgeInList(edge.id);
    if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("已连接线段 %1").arg(edge.id));
    }
    return true;
}

void MapEditorPage::handleSemanticMapTap(double world_x, double world_y) {
    if (semantic_canvas_ && semantic_canvas_->goalSelectionEnabled()) {
        return;
    }
    if (semantic_data_.map_id.isEmpty()) {
        if (semantic_status_) semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        return;
    }

    const QString node_id = selectNearestRouteNodeId(world_x, world_y);
    if (route_edge_pick_mode_) {
        if (node_id.isEmpty()) {
            if (semantic_status_) semantic_status_->setText(QString::fromUtf8("请点选路线点，不是空白地图"));
            return;
        }
        if (pending_edge_from_node_id_.isEmpty()) {
            pending_edge_from_node_id_ = node_id;
            selectRouteNodeInList(node_id);
            if (semantic_status_) {
                semantic_status_->setText(QString::fromUtf8("已选择起点 %1，请点选终点").arg(node_id));
            }
            return;
        }
        if (pending_edge_from_node_id_ == node_id) {
            if (semantic_status_) semantic_status_->setText(QString::fromUtf8("终点不能与起点相同"));
            return;
        }
        const QString first_id = pending_edge_from_node_id_;
        createRouteEdgeBetween(first_id, node_id);
        return;
    }

    if (!node_id.isEmpty()) {
        selectRouteNodeInList(node_id);
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("已选路线点 %1").arg(node_id));
        }
        return;
    }

    const QString edge_id = selectNearestRouteEdgeId(world_x, world_y);
    if (!edge_id.isEmpty()) {
        selectRouteEdgeInList(edge_id);
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("已选路线线段 %1，可调整方向、启停、速度或删除").arg(edge_id));
        }
        return;
    }

    selected_route_node_id_.clear();
    selected_route_edge_id_.clear();
    selected_zone_id_.clear();
    refreshSemanticSelectionOverlay();
    if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("未点中路线点或线段"));
    }
}

void MapEditorPage::activateMap(const MapLibraryEntry& entry) {
    QString error;
    MapNavigationData data;
    if (!entry.nav_yaml_path.isEmpty()) {
        if (auto loaded = loadNavigationData(entry.nav_yaml_path, &error)) {
            data = *loaded;
        }
    }
    if (data.map_id.isEmpty()) {
        data.map_id = entry.map_id;
        data.display_name = entry.display_name;
    }
    const QString nav_path = entry.nav_yaml_path.isEmpty()
        ? navYamlPathFor(entry.map_id)
        : entry.nav_yaml_path;
    Q_UNUSED(nav_path);
    AppState::instance().setCurrentMap(entry, data);
    loadStaticMapPreview(entry);
    loadSemanticMap(entry);
    if (!entry.yaml_path.isEmpty()) {
        writeActiveStaticMapMarker(entry.yaml_path);
    }
    if (QFile::exists(semantic_yaml_path_)) {
        writeActiveSemanticMapMarker();
    }

    const QString map_path = !entry.posegraph_path.isEmpty() ? entry.posegraph_path : entry.yaml_path;
    if (!map_path.isEmpty() && bridge_) bridge_->requestLoadMap(map_path);
    if (status_) status_->setText(QString::fromUtf8("已启用: %1").arg(entry.display_name));
}

void MapEditorPage::addRouteNodeAtRobot() {
    if (semantic_data_.map_id.isEmpty()) {
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        }
        return;
    }

    const auto pose = AppState::instance().pose();
    SemanticRouteNode node;
    for (int i = semantic_data_.route_nodes.size() + 1; ; ++i) {
        node.id = QString("route_node_%1").arg(i, 2, 10, QChar('0'));
        if (!findSemanticRouteNode(semantic_data_, node.id)) break;
    }
    node.name = node.id;
    node.type = "waypoint";
    node.pose = pose;
    node.position_tolerance_m = 0.20;
    node.heading_tolerance_rad = 0.20;
    semantic_data_.route_nodes.push_back(node);
    selected_route_node_id_ = node.id;
    selected_route_edge_id_.clear();
    selected_zone_id_.clear();
    rebuildSemanticEditor();
    selectRouteNodeInList(node.id);
}

void MapEditorPage::connectSelectedRouteNodes() {
    if (!semantic_nodes_) return;

    const auto selected = semantic_nodes_->selectedItems();
    if (selected.size() != 2) {
        route_edge_pick_mode_ = true;
        pending_edge_from_node_id_.clear();
        selected_route_edge_id_.clear();
        selected_zone_id_.clear();
        refreshSemanticSelectionOverlay();
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("请在地图上依次点选两个路线点"));
        }
        return;
    }

    const QString from_id = selected[0]->data(Qt::UserRole).toString();
    const QString to_id = selected[1]->data(Qt::UserRole).toString();
    createRouteEdgeBetween(from_id, to_id);
}

void MapEditorPage::startForbiddenZoneDraft() {
    if (semantic_data_.map_id.isEmpty()) {
        if (semantic_status_) semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        return;
    }
    zone_draft_type_ = "forbidden";
    zone_draft_points_.clear();
    route_edge_pick_mode_ = false;
    pending_edge_from_node_id_.clear();
    if (semantic_canvas_) semantic_canvas_->setGoalSelectionEnabled(true);
    if (semantic_status_) semantic_status_->setText(QString::fromUtf8("点击地图绘制禁行区顶点"));
    rebuildSemanticEditor();
}

void MapEditorPage::startSpeedLimitZoneDraft() {
    if (semantic_data_.map_id.isEmpty()) {
        if (semantic_status_) semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        return;
    }
    zone_draft_type_ = "speed_limit";
    zone_draft_points_.clear();
    route_edge_pick_mode_ = false;
    pending_edge_from_node_id_.clear();
    if (semantic_canvas_) semantic_canvas_->setGoalSelectionEnabled(true);
    if (semantic_status_) semantic_status_->setText(QString::fromUtf8("点击地图绘制限速区顶点"));
    rebuildSemanticEditor();
}

void MapEditorPage::addZoneDraftPoint(double world_x, double world_y) {
    if (!semantic_canvas_ || !semantic_canvas_->goalSelectionEnabled()) return;
    zone_draft_points_.push_back(QPointF(world_x, world_y));
    rebuildSemanticEditor();
}

void MapEditorPage::finishZoneDraft() {
    if (zone_draft_points_.size() < 3) {
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("区域至少需要 3 个顶点"));
        }
        return;
    }

    SemanticZone zone;
    for (int i = semantic_data_.zones.size() + 1; ; ++i) {
        zone.id = QString("zone_%1").arg(i, 2, 10, QChar('0'));
        if (!idExists(semantic_data_.zones, zone.id)) break;
    }
    zone.type = zone_draft_type_;
    zone.max_speed_mps = zone.type == "speed_limit" ? 0.10 : 0.0;
    zone.polygon = zone_draft_points_;
    semantic_data_.zones.push_back(zone);

    zone_draft_points_.clear();
    if (semantic_canvas_) semantic_canvas_->setGoalSelectionEnabled(false);
    rebuildSemanticEditor();
}

void MapEditorPage::cancelZoneDraft() {
    zone_draft_points_.clear();
    if (semantic_canvas_) semantic_canvas_->setGoalSelectionEnabled(false);
    if (semantic_status_) semantic_status_->setText(QString::fromUtf8("已取消区域绘制"));
    rebuildSemanticEditor();
}

void MapEditorPage::deleteSelectedSemanticItems() {
    bool changed = false;
    QSet<QString> node_ids;
    if (semantic_nodes_) {
        for (auto* item : semantic_nodes_->selectedItems()) {
            node_ids.insert(item->data(Qt::UserRole).toString());
        }
    }
    if (!node_ids.isEmpty()) {
        auto end = std::remove_if(semantic_data_.route_nodes.begin(),
                                  semantic_data_.route_nodes.end(),
                                  [&node_ids](const SemanticRouteNode& node) {
                                      return node_ids.contains(node.id);
                                  });
        changed = end != semantic_data_.route_nodes.end();
        semantic_data_.route_nodes.erase(end, semantic_data_.route_nodes.end());
        removeReferencedEdges(semantic_data_, node_ids);
        if (node_ids.contains(selected_route_node_id_) ||
            node_ids.contains(pending_edge_from_node_id_)) {
            selected_route_node_id_.clear();
            pending_edge_from_node_id_.clear();
            route_edge_pick_mode_ = false;
        }
        selected_route_edge_id_.clear();
    }

    const QString edge_id = selectedItemId(semantic_edges_);
    if (!edge_id.isEmpty()) {
        auto end = std::remove_if(semantic_data_.route_edges.begin(),
                                  semantic_data_.route_edges.end(),
                                  [&edge_id](const SemanticRouteEdge& edge) {
                                      return edge.id == edge_id;
        });
        changed = changed || end != semantic_data_.route_edges.end();
        semantic_data_.route_edges.erase(end, semantic_data_.route_edges.end());
        if (selected_route_edge_id_ == edge_id) selected_route_edge_id_.clear();
    }

    const QString zone_id = selectedItemId(semantic_zones_);
    if (!zone_id.isEmpty()) {
        auto end = std::remove_if(semantic_data_.zones.begin(),
                                  semantic_data_.zones.end(),
                                  [&zone_id](const SemanticZone& zone) {
                                      return zone.id == zone_id;
                                  });
        changed = changed || end != semantic_data_.zones.end();
        semantic_data_.zones.erase(end, semantic_data_.zones.end());
        removeZoneFromEdges(semantic_data_, zone_id);
        if (selected_zone_id_ == zone_id) selected_zone_id_.clear();
    }

    if (!changed && semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("请选择要删除的路线点、线段或区域"));
    }
    rebuildSemanticEditor();
}

void MapEditorPage::toggleSelectedEdgeDirection() {
    const QString edge_id = selectedItemId(semantic_edges_);
    if (auto* edge_ptr = findRouteEdge(semantic_data_, edge_id)) {
        auto& edge = *edge_ptr;
        edge.bidirectional = !edge.bidirectional;
        rebuildSemanticEditor();
    } else if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("请选择一条路线线段"));
    }
}

void MapEditorPage::toggleSelectedEdgeEnabled() {
    const QString edge_id = selectedItemId(semantic_edges_);
    if (auto* edge_ptr = findRouteEdge(semantic_data_, edge_id)) {
        auto& edge = *edge_ptr;
        edge.enabled = !edge.enabled;
        rebuildSemanticEditor();
    } else if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("请选择一条路线线段"));
    }
}

void MapEditorPage::decreaseSelectedEdgeSpeed() {
    const QString edge_id = selectedItemId(semantic_edges_);
    if (auto* edge_ptr = findRouteEdge(semantic_data_, edge_id)) {
        auto& edge = *edge_ptr;
        edge.max_speed_mps = std::clamp(edge.max_speed_mps - 0.05, 0.05, 1.20);
        rebuildSemanticEditor();
    } else if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("请选择一条路线线段"));
    }
}

void MapEditorPage::increaseSelectedEdgeSpeed() {
    const QString edge_id = selectedItemId(semantic_edges_);
    if (auto* edge_ptr = findRouteEdge(semantic_data_, edge_id)) {
        auto& edge = *edge_ptr;
        edge.max_speed_mps = std::clamp(edge.max_speed_mps + 0.05, 0.05, 1.20);
        rebuildSemanticEditor();
    } else if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("请选择一条路线线段"));
    }
}

void MapEditorPage::saveSemanticMap() {
    if (semantic_yaml_path_.isEmpty()) {
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        }
        return;
    }

    QString error;
    if (saveSemanticMapData(semantic_yaml_path_, semantic_data_, &error)) {
        writeActiveSemanticMapMarker();
        if (semantic_status_) {
            semantic_status_->setText(QString::fromUtf8("已保存路线: %1").arg(semantic_yaml_path_));
        }
    } else if (semantic_status_) {
        semantic_status_->setText(QString::fromUtf8("保存失败: %1").arg(error));
    }
}

void MapEditorPage::reloadSemanticMapRuntime() {
    if (semantic_yaml_path_.isEmpty()) {
        if (semantic_status_) semantic_status_->setText(QString::fromUtf8("请先启用一张地图"));
        return;
    }
    if (!QFile::exists(semantic_yaml_path_)) {
        saveSemanticMap();
    } else {
        writeActiveSemanticMapMarker();
    }
    if (bridge_) bridge_->requestReloadSemanticMap();
}

void MapEditorPage::deleteMap(const MapLibraryEntry& entry) {
    if (!ConfirmDialog::ask(this, QString::fromUtf8("删除地图"),
        QString::fromUtf8("确认删除地图 %1 ?").arg(entry.display_name))) {
        return;
    }

    QStringList files;
    for (const auto& path : {
             entry.posegraph_path,
             entry.data_path,
             entry.yaml_path,
             entry.pgm_path,
             entry.nav_yaml_path,
             semanticYamlPathFor(entry.map_id),
         }) {
        if (!path.isEmpty()) files.push_back(path);
    }

    int removed = 0;
    for (const QString& path : files) {
        if (QFile::exists(path) && QFile::remove(path)) ++removed;
    }
    if (status_) {
        status_->setText(QString::fromUtf8("已删除 %1 个地图文件").arg(removed));
    }
    reloadMaps();
}

} // namespace agv::ui
