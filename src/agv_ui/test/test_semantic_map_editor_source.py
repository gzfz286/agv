from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_map_editor_exposes_semantic_route_editing_controls():
    header = read("src/agv_ui/include/agv_ui/pages/MapEditorPage.h")
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")

    assert '#include "agv_ui/NavigationData.h"' in header
    assert "class MapCanvas;" in header
    assert "class QListWidget;" in header
    assert "SemanticMapData semantic_data_" in header
    assert "MapCanvas* semantic_canvas_" in header
    assert "QListWidget* semantic_nodes_" in header
    assert "QListWidget* semantic_edges_" in header
    assert "QString semanticYamlPathFor(const QString& map_id) const;" in header
    assert "void loadStaticMapPreview(const MapLibraryEntry& entry);" in header
    assert "void addRouteNodeAtRobot();" in header
    assert "void connectSelectedRouteNodes();" in header
    assert "void saveSemanticMap();" in header

    assert "semanticYamlPathFor" in source
    assert "loadSemanticMapData" in source
    assert "readStaticMapMetadata" in source
    assert "setStaticMapImage(" in source
    assert "loadStaticMapPreview(entry)" in source
    assert "saveSemanticMapData" in source
    assert "SemanticMapData display_data = semantic_data_" in source
    assert "setSemanticMapOverlay(display_data)" in source
    assert "addRouteNodeAtRobot" in source
    assert "connectSelectedRouteNodes" in source
    assert "QAbstractItemView::ExtendedSelection" in source


def test_map_editor_creates_edges_from_two_selected_route_nodes():
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")

    assert "selectedItems()" in source
    assert "SemanticRouteEdge edge;" in source
    assert "edge.from_id = from->id;" in source
    assert "edge.to_id = to->id;" in source
    assert "edge.distance_m = poseDistance(from->pose, to->pose);" in source
    assert "edge.bidirectional = true;" in source


def test_map_editor_second_version_edits_zones_and_route_properties():
    header = read("src/agv_ui/include/agv_ui/pages/MapEditorPage.h")
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")

    assert "QListWidget* semantic_zones_" in header
    assert "QVector<QPointF> zone_draft_points_" in header
    assert "QString zone_draft_type_" in header
    for slot in (
        "startForbiddenZoneDraft",
        "startSpeedLimitZoneDraft",
        "addZoneDraftPoint",
        "finishZoneDraft",
        "cancelZoneDraft",
        "deleteSelectedSemanticItems",
        "toggleSelectedEdgeDirection",
        "toggleSelectedEdgeEnabled",
        "decreaseSelectedEdgeSpeed",
        "increaseSelectedEdgeSpeed",
        "reloadSemanticMapRuntime",
    ):
        assert f"void {slot}" in header

    assert "connect(semantic_canvas_, &MapCanvas::goalSelected" in source
    assert "semantic_canvas_->setGoalSelectionEnabled(true)" in source
    assert "zone_draft_points_.push_back(QPointF(world_x, world_y))" in source
    assert "SemanticZone draft;" in source
    assert "draft.polygon = zone_draft_points_" in source
    assert "SemanticZone zone;" in source
    assert "zone.polygon = zone_draft_points_" in source
    assert "semantic_zones_" in source
    assert "edge.bidirectional = !edge.bidirectional" in source
    assert "edge.enabled = !edge.enabled" in source
    assert "std::clamp(edge.max_speed_mps" in source
    assert "removeReferencedEdges" in source
    assert "removeZoneFromEdges" in source
    assert ".active_semantic_map" in source
    assert ".active_static_map" in source
    assert "writeActiveSemanticMapMarker" in source
    assert "writeActiveStaticMapMarker" in source
    assert "requestReloadSemanticMap()" in source


def test_map_editor_prioritizes_map_workspace_and_compacts_sidebars():
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")
    settings_source = read("src/agv_ui/src/pages/SettingsPage.cpp")

    assert 'pageScroll->setObjectName("mapEditorScroll")' in source
    assert "pageScroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff)" in source
    assert "libraryPanel->setMaximumWidth(260)" in source
    assert "toolsPanel->setMaximumWidth(190)" in source
    assert "root->addWidget(libraryPanel, 0)" in source
    assert "root->addWidget(semanticPanel, 1)" in source
    assert "root->addWidget(toolsPanel, 0)" in source
    assert "const int card_columns = 1" in source
    assert "semantic_canvas_->setMinimumHeight(300)" in source
    assert "list->setMinimumHeight(84)" in source
    assert "routeLists->addWidget(routeNodesPane, 1)" in source
    assert "routeLists->addWidget(routeEdgesPane, 1)" in source
    assert "toolGrid->addWidget(drawForbidden, 0, 0)" in source
    assert "toolGrid->addWidget(drawSpeed, 0, 1)" in source
    assert "empty->setMinimumHeight(180)" in source
    assert "img->setMinimumSize(128, 76)" in source
    assert "btnBack->setMinimumWidth(156)" in settings_source
    assert "btnBack->setMinimumHeight(48)" in settings_source
    assert "QTabBar::tab { min-width:132px; min-height:48px; padding:0 14px;" in settings_source
    for label in ("+", "-", "复位"):
        assert f'new TouchButton(QString::fromUtf8("{label}")' in source
    assert "&MapCanvas::zoomIn" in source
    assert "&MapCanvas::zoomOut" in source
    assert "&MapCanvas::resetView" in source


def test_map_editor_supports_touch_map_selection_and_link_mode():
    header = read("src/agv_ui/include/agv_ui/pages/MapEditorPage.h")
    source = read("src/agv_ui/src/pages/MapEditorPage.cpp")

    for method in (
        "handleSemanticMapTap",
        "createRouteEdgeBetween",
        "selectNearestRouteNodeId",
        "selectNearestRouteEdgeId",
        "selectRouteNodeInList",
        "selectRouteEdgeInList",
        "refreshSemanticSelectionOverlay",
        "syncSemanticSelectionFromLists",
    ):
        assert f"void {method}" in header or f"bool {method}" in header or f"QString {method}" in header

    assert "bool route_edge_pick_mode_" in header
    assert "QString pending_edge_from_node_id_" in header
    assert "QString selected_route_node_id_" in header
    assert "QString selected_route_edge_id_" in header
    assert "connect(semantic_canvas_, &MapCanvas::mapTapped" in source
    assert "请在地图上依次点选两个路线点" in source
    assert "pending_edge_from_node_id_" in source
    assert "createRouteEdgeBetween(first_id, node_id)" in source
    assert "selectNearestRouteEdgeId(world_x, world_y)" in source
    assert "selectRouteEdgeInList(edge_id)" in source
    assert "semantic_canvas_->setSemanticSelection" in source
