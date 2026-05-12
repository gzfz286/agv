#pragma once

#include <QWidget>
class QListWidget;
class QLabel;

namespace agv::ui {
class RosBridge;
class StatusCard;

class TasksPage : public QWidget {
    Q_OBJECT
public:
    explicit TasksPage(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void onRefresh();
    void onStartSelected();
    void onCancelSelected();
    void onTaskListUpdated();
    void onSelectionChanged();

private:
    RosBridge*   bridge_;
    QListWidget* list_{nullptr};
    QLabel*      lbl_detail_{nullptr};
};

} // namespace agv::ui
