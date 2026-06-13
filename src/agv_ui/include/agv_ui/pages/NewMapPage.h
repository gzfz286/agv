#pragma once

#include <QString>
#include <QWidget>

#include "agv_ui/NavigationData.h"

class QLabel;
class QTimer;

namespace agv::ui {
class MapCanvas;
class RosBridge;
class TouchButton;

class NewMapPage : public QWidget {
    Q_OBJECT
public:
    explicit NewMapPage(RosBridge* bridge, QWidget* parent = nullptr);

signals:
    void mapSaved();

private slots:
    void startMapping();
    void stopMapping();
    void saveMap();
    void addNavigationPoint();
    void onMappingStartResult(bool success, const QString& message);
    void onMappingStopResult(bool success, const QString& message);
    void onMappingRequestTimeout();
    void onMapSaveResult(bool success, const QString& saved_path);

private:
    QString mapsDir() const;
    QString navYamlPathFor(const QString& map_id) const;
    void ensureEditingStartPoint();
    void refreshSummary();
    void setStatus(const QString& text, const QString& color_hex);
    void updateControlState();

    RosBridge* bridge_;
    MapNavigationData editing_data_;
    QString editing_nav_path_;
    MapCanvas* canvas_{nullptr};
    QLabel* status_{nullptr};
    QLabel* map_name_{nullptr};
    QLabel* point_count_{nullptr};
    TouchButton* start_btn_{nullptr};
    TouchButton* stop_btn_{nullptr};
    TouchButton* add_point_btn_{nullptr};
    TouchButton* save_btn_{nullptr};
    QTimer* mapping_request_timeout_{nullptr};
    bool mapping_active_{false};
    bool mapping_request_pending_{false};
    bool map_save_pending_{false};
};

} // namespace agv::ui
