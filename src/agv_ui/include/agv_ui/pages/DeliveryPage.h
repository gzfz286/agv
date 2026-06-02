#pragma once

#include <QWidget>

#include "agv_ui/NavigationData.h"

class QGridLayout;
class QLabel;

namespace agv::ui {
class RosBridge;

class DeliveryPage : public QWidget {
    Q_OBJECT
public:
    explicit DeliveryPage(RosBridge* bridge, QWidget* parent = nullptr);

    void setNavigationData(const MapNavigationData& data);

signals:
    void backRequested();
    void pointSelected(const QString& point_id);

private:
    void rebuild();

    RosBridge* bridge_;
    MapNavigationData data_;
    QGridLayout* grid_{nullptr};
    QLabel* empty_label_{nullptr};
};

} // namespace agv::ui
