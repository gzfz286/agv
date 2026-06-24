#pragma once

#include <QDateTime>
#include <QWidget>

class QLabel;
class QString;

namespace agv::ui {
class RosBridge;
class MapCanvas;
class TouchButton;

class MapsPage : public QWidget {
    Q_OBJECT
public:
    explicit MapsPage(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void onStartMapping();
    void onStopMapping();
    void onSaveMap();
    void onLoadMap();
    void onStartNav();
    void onStopNav();
    void onNavigationStartResult(bool success, const QString& message);
    void onMapGoalSelected(double world_x, double world_y);
    void onNavigationSpeedProfileChanged(const QString& profile);
    void onMapTick();

private:
    void setStatus(const QString& text, const QString& color_hex);

    RosBridge*    bridge_;
    MapCanvas*    canvas_{nullptr};
    QLabel*       status_label_{nullptr};
    QLabel*       profile_label_{nullptr};
    TouchButton*  btnStartNav_{nullptr};
    TouchButton*  btnStopNav_{nullptr};
    QDateTime     last_map_time_;
    bool          mapping_active_{false};
    bool          nav_active_{false};
    bool          nav_start_pending_{false};
};

} // namespace agv::ui
