#pragma once

#include <QDateTime>
#include <QWidget>

#include "agv_msgs/msg/task.hpp"
#include "agv_msgs/msg/task_status.hpp"

class QLabel;
class QProgressBar;

namespace agv::ui {
class RosBridge;
class TouchButton;

class RunPage : public QWidget {
    Q_OBJECT
public:
    explicit RunPage(RosBridge* bridge, QWidget* parent = nullptr);

    void setActiveTask(const agv_msgs::msg::Task& task, const QString& target_name);

signals:
    void finished();

private slots:
    void refresh();
    void cancelCurrent();
    void continueCurrent();
    void exitCurrent();

private:
    void maybeRecordFinished(const agv_msgs::msg::TaskStatus& status, const QString& detail);
    void updateControlsForState(int state);

    RosBridge* bridge_;
    agv_msgs::msg::Task task_;
    QString target_name_;
    QDateTime started_at_;
    bool history_recorded_{false};
    QLabel* target_{nullptr};
    QLabel* state_{nullptr};
    QLabel* detail_{nullptr};
    QProgressBar* progress_{nullptr};
    TouchButton* cancel_{nullptr};
    TouchButton* continue_{nullptr};
    TouchButton* estop_{nullptr};
    TouchButton* exit_{nullptr};
};

} // namespace agv::ui
