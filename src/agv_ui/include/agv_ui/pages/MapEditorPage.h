#pragma once

#include <QPointF>
#include <QString>
#include <QVector>
#include <QWidget>

#include "agv_ui/MapLibrary.h"
#include "agv_ui/NavigationData.h"

class QGridLayout;
class QLabel;
class QListWidget;

namespace agv::ui {
class MapCanvas;
class RosBridge;

class MapEditorPage : public QWidget {
    Q_OBJECT
public:
    explicit MapEditorPage(RosBridge* bridge, QWidget* parent = nullptr);

public slots:
    void reloadMaps();

private:
    void rebuildMapCards();
    void loadStaticMapPreview(const MapLibraryEntry& entry);
    void loadSemanticMap(const MapLibraryEntry& entry);
    void rebuildSemanticEditor();
    void activateMap(const MapLibraryEntry& entry);
    void deleteMap(const MapLibraryEntry& entry);
    QString mapsDir() const;
    QString navYamlPathFor(const QString& map_id) const;
    QString semanticYamlPathFor(const QString& map_id) const;
    QString activeSemanticMarkerPath() const;
    QString activeStaticMapMarkerPath() const;
    bool writeActiveSemanticMapMarker();
    bool writeActiveStaticMapMarker(const QString& map_yaml_path);
    bool createRouteEdgeBetween(const QString& from_id, const QString& to_id);
    QString selectNearestRouteNodeId(double world_x, double world_y) const;
    QString selectNearestRouteEdgeId(double world_x, double world_y) const;
    void selectRouteNodeInList(const QString& node_id, bool extend_selection = false);
    void selectRouteEdgeInList(const QString& edge_id);
    void refreshSemanticSelectionOverlay();
    void syncSemanticSelectionFromLists();

private slots:
    void addRouteNodeAtRobot();
    void connectSelectedRouteNodes();
    void handleSemanticMapTap(double world_x, double world_y);
    void startForbiddenZoneDraft();
    void startSpeedLimitZoneDraft();
    void addZoneDraftPoint(double world_x, double world_y);
    void finishZoneDraft();
    void cancelZoneDraft();
    void deleteSelectedSemanticItems();
    void toggleSelectedEdgeDirection();
    void toggleSelectedEdgeEnabled();
    void decreaseSelectedEdgeSpeed();
    void increaseSelectedEdgeSpeed();
    void saveSemanticMap();
    void reloadSemanticMapRuntime();

private:
    RosBridge* bridge_;
    QVector<MapLibraryEntry> maps_;
    SemanticMapData semantic_data_;
    QString semantic_yaml_path_;
    QVector<QPointF> zone_draft_points_;
    QString zone_draft_type_{"forbidden"};
    bool route_edge_pick_mode_{false};
    QString pending_edge_from_node_id_;
    QString selected_route_node_id_;
    QString selected_route_edge_id_;
    QString selected_zone_id_;
    QGridLayout* cards_{nullptr};
    QLabel* status_{nullptr};
    MapCanvas* semantic_canvas_{nullptr};
    QListWidget* semantic_nodes_{nullptr};
    QListWidget* semantic_edges_{nullptr};
    QListWidget* semantic_zones_{nullptr};
    QLabel* semantic_status_{nullptr};
};

} // namespace agv::ui
