#pragma once

#include <cstdint>

#include <QElapsedTimer>
#include <QImage>
#include <QPointF>
#include <QString>
#include <QWidget>
#include <optional>

#include "agv_ui/NavigationData.h"
#include "agv_ui/widgets/ScanOverlayTrail.h"

class QMouseEvent;
class QShowEvent;
class QEvent;

namespace agv::ui {

// Renders the latest nav_msgs/OccupancyGrid (typically from slam_toolbox
// or map_server) as a grayscale bitmap, with the robot pose overlaid as an
// arrow. When goal-selection mode is enabled, taps on the canvas convert
// the pixel coordinate back to map-frame world coordinates and fire a
// goalSelected(world_x, world_y) signal.
class MapCanvas : public QWidget {
    Q_OBJECT
public:
    explicit MapCanvas(QWidget* parent = nullptr);

    void zoomIn();
    void zoomOut();
    void resetView();
    void setGoalSelectionEnabled(bool enabled);
    bool goalSelectionEnabled() const { return goal_selection_; }
    void setScanOverlayEnabled(bool enabled);
    bool scanOverlayEnabled() const { return scan_overlay_enabled_; }
    void setNavigationGoal(double world_x, double world_y);
    void clearNavigationGoal();
    bool hasNavigationGoal() const { return navigation_goal_active_; }
    void setStaticMapImage(
        const QImage& image,
        double resolution_m,
        double origin_x,
        double origin_y);
    void setSemanticMapOverlay(const SemanticMapData& data);
    void clearSemanticMapOverlay();
    bool hasSemanticMapOverlay() const { return semantic_overlay_.has_value(); }
    void setSemanticSelection(
        const QString& node_id,
        const QString& edge_id,
        const QString& zone_id = {});

signals:
    // Emitted when goal selection is enabled and the user taps the map.
    // Coordinates are in the map frame (meters).
    void goalSelected(double world_x, double world_y);
    // Emitted for deliberate map taps; drag/pan gestures do not emit it.
    void mapTapped(double world_x, double world_y);

private slots:
    void onMapUpdated();
    void onPoseUpdated();
    void onScanUpdated();

protected:
    bool event(QEvent* event) override;
    void paintEvent(QPaintEvent*) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void showEvent(QShowEvent* event) override;

private:
    bool updatesEnabled() const;
    void zoomBy(double factor, const QPointF& focus);
    void panBy(const QPointF& delta);
    bool widgetToWorld(const QPointF& widget_pos, QPointF* world) const;
    void finishClickOrPan(const QPointF& widget_pos);
    void resetViewTransform();

    QImage rendered_;
    double map_resolution_{0.05};
    double map_origin_x_{0.0};
    double map_origin_y_{0.0};
    int    map_width_{0};
    int    map_height_{0};
    bool static_map_active_{false};

    // Cached layout for px <-> world coordinate inversion. Updated at
    // the end of paintEvent so mousePressEvent can convert click pixels
    // back to map-frame coordinates.
    double cached_x_off_{0.0};
    double cached_y_off_{0.0};
    double cached_sx_{1.0};
    double cached_sy_{1.0};
    double zoom_scale_{1.0};
    QPointF pan_offset_px_;
    QPointF pointer_press_pos_;
    QPointF pointer_last_pos_;
    bool pointer_active_{false};
    bool pointer_moved_{false};

    bool goal_selection_{false};
    bool scan_overlay_enabled_{true};
    bool navigation_goal_active_{false};
    double navigation_goal_x_{0.0};
    double navigation_goal_y_{0.0};
    std::optional<SemanticMapData> semantic_overlay_;
    QString selected_route_node_id_;
    QString selected_route_edge_id_;
    QString selected_zone_id_;
    // Keep the latest scan visible across small scheduling gaps. paintEvent
    // still draws only the newest sample, so the retained deque stays tiny.
    static constexpr std::int64_t kScanOverlayKeepMs = 1200;
    ScanOverlayTrail scan_trail_{kScanOverlayKeepMs};
    QElapsedTimer map_render_timer_;
    QElapsedTimer scan_render_timer_;
    QElapsedTimer pose_render_timer_;
};

} // namespace agv::ui
