#pragma once

#include <QWidget>
#include "sensor_msgs/msg/laser_scan.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"

namespace agv::ui {

class ScanCanvas : public QWidget {
    Q_OBJECT
public:
    explicit ScanCanvas(QWidget* parent = nullptr);

protected:
    void paintEvent(QPaintEvent*) override;
    void wheelEvent(QWheelEvent*) override;

private slots:
    void onScanUpdated();
    void onPoseChanged();

private:
    sensor_msgs::msg::LaserScan scan_;
    geometry_msgs::msg::Pose2D  pose_;
    bool   has_scan_{false};
    double ppm_{50.0};
};

} // namespace agv::ui
