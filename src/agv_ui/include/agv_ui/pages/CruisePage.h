#pragma once

#include <QWidget>

#include "agv_ui/NavigationData.h"

class QListWidget;

namespace agv::ui {
class RosBridge;

class CruisePage : public QWidget {
    Q_OBJECT
public:
    explicit CruisePage(RosBridge* bridge, QWidget* parent = nullptr);

    void setNavigationData(const MapNavigationData& data);

signals:
    void backRequested();
    void routeSelected(const QString& route_id);

private:
    void rebuild();

    RosBridge* bridge_;
    MapNavigationData data_;
    QListWidget* list_{nullptr};
};

} // namespace agv::ui
