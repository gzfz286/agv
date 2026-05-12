#pragma once

#include <QImage>
#include <QWidget>

#include "agv_ui/widgets/ScanOverlayTrail.h"

class QMouseEvent;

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

    void setGoalSelectionEnabled(bool enabled);
    bool goalSelectionEnabled() const { return goal_selection_; }
    void setScanOverlayEnabled(bool enabled);
    bool scanOverlayEnabled() const { return scan_overlay_enabled_; }
    void setNavigationGoal(double world_x, double world_y);
    void clearNavigationGoal();
    bool hasNavigationGoal() const { return navigation_goal_active_; }

signals:
    // Emitted when goal selection is enabled and the user taps the map.
    // Coordinates are in the map frame (meters).
    void goalSelected(double world_x, double world_y);

private slots:
    void onMapUpdated();
    void onPoseUpdated();
    void onScanUpdated();

protected:
    void paintEvent(QPaintEvent*) override;
    void mousePressEvent(QMouseEvent* event) override;

private:
    QImage rendered_;
    double map_resolution_{0.05};
    double map_origin_x_{0.0};
    double map_origin_y_{0.0};
    int    map_width_{0};
    int    map_height_{0};

    // Cached layout for px <-> world coordinate inversion. Updated at
    // the end of paintEvent so mousePressEvent can convert click pixels
    // back to map-frame coordinates.
    double cached_x_off_{0.0};
    double cached_y_off_{0.0};
    double cached_sx_{1.0};
    double cached_sy_{1.0};

    bool goal_selection_{false};
    bool scan_overlay_enabled_{true};
    bool navigation_goal_active_{false};
    double navigation_goal_x_{0.0};
    double navigation_goal_y_{0.0};
    // Effectively single-frame: paintEvent only renders the latest sample,
    // so prune anything older than 200 ms to keep the buffer tiny.
    ScanOverlayTrail scan_trail_{200};
};

} // namespace agv::ui
