#pragma once

#include <QWidget>

#include "agv_ui/NavigationData.h"
#include "agv_msgs/msg/task.hpp"

class QLabel;

namespace agv::ui {
class RosBridge;

class StartCheckPage : public QWidget {
    Q_OBJECT
public:
    explicit StartCheckPage(RosBridge* bridge, QWidget* parent = nullptr);

    void setPendingTask(const MapNavigationData& data,
                        const agv_msgs::msg::Task& task,
                        const QString& target_name);

signals:
    void backRequested();
    void startAccepted(const agv_msgs::msg::Task& task, const QString& target_name);
    void relocalizeAtStartRequested();

private slots:
    void refreshPose();
    void verifyStart();

private:
    RosBridge* bridge_;
    MapNavigationData data_;
    agv_msgs::msg::Task task_;
    QString target_name_;
    QLabel* status_{nullptr};
    QLabel* detail_{nullptr};
};

} // namespace agv::ui
