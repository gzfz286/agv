from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]


def test_waiting_for_first_map_still_draws_blue_robot_icon():
    source = (ROOT / "src/agv_ui/src/widgets/MapCanvas.cpp").read_text(
        encoding="utf-8"
    )
    waiting_branch = re.search(
        r"if \(rendered_\.isNull\(\)\) \{(.*?)\n    \}",
        source,
        re.S,
    )
    assert waiting_branch, "missing no-map paint branch"

    assert "drawRobotPoseArrow" in waiting_branch.group(1)
    assert 'QColor("#2563eb")' in source


def test_map_canvas_can_overlay_semantic_routes_and_zones():
    header = (ROOT / "src/agv_ui/include/agv_ui/widgets/MapCanvas.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/widgets/MapCanvas.cpp").read_text(
        encoding="utf-8"
    )

    assert '#include "agv_ui/NavigationData.h"' in header
    assert "void setStaticMapImage(" in header
    assert "static_map_active_" in header
    assert "void MapCanvas::setStaticMapImage(" in source
    assert "if (static_map_active_)" in source
    assert "void setSemanticMapOverlay(const SemanticMapData& data);" in header
    assert "void clearSemanticMapOverlay();" in header
    assert "bool hasSemanticMapOverlay() const" in header
    assert "semantic_overlay_" in header
    assert "semantic_overlay_" in source
    assert "route_edges" in source
    assert "route_nodes" in source
    assert "zones" in source
    assert "p.drawLine(QPointF(worldXtoPx(from->pose.x)" in source


def test_map_canvas_supports_zoom_buttons_and_touch_pan_without_breaking_coordinates():
    header = (ROOT / "src/agv_ui/include/agv_ui/widgets/MapCanvas.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/widgets/MapCanvas.cpp").read_text(
        encoding="utf-8"
    )

    for method in ("zoomIn", "zoomOut", "resetView"):
        assert f"void {method}();" in header
        assert f"void MapCanvas::{method}()" in source

    assert "bool event(QEvent* event) override;" in header
    assert "void panBy(const QPointF& delta);" in header
    assert "bool widgetToWorld(" in header
    assert "zoom_scale_" in header
    assert "pan_offset_px_" in header
    assert "QEvent::TouchBegin" in source
    assert "QEvent::TouchUpdate" in source
    assert "QEvent::TouchEnd" in source
    assert "setAttribute(Qt::WA_AcceptTouchEvents, true)" in source
    assert "zoom_scale_" in source
    assert "pan_offset_px_" in source
    assert "cached_x_off_" in source
    assert "emit goalSelected(world.x(), world.y())" in source


def test_map_canvas_emits_map_taps_and_highlights_selected_semantic_items():
    header = (ROOT / "src/agv_ui/include/agv_ui/widgets/MapCanvas.h").read_text(
        encoding="utf-8"
    )
    source = (ROOT / "src/agv_ui/src/widgets/MapCanvas.cpp").read_text(
        encoding="utf-8"
    )

    assert "void mapTapped(double world_x, double world_y);" in header
    assert "void setSemanticSelection(" in header
    assert "selected_route_node_id_" in header
    assert "selected_route_edge_id_" in header
    assert "void MapCanvas::setSemanticSelection(" in source
    assert "emit mapTapped(world.x(), world.y());" in source
    assert "if (goal_selection_) {" in source
    assert "edge.id == selected_route_edge_id_" in source
    assert "node.id == selected_route_node_id_" in source
