#pragma once

#include <QWidget>

#include "agv_ui/NavigationData.h"

class QComboBox;
class QLabel;
class QListWidget;
class QSpinBox;

namespace agv::ui {
class RosBridge;

class TaskEditorPage : public QWidget {
    Q_OBJECT
public:
    explicit TaskEditorPage(RosBridge* bridge, QWidget* parent = nullptr);

public slots:
    void reloadFromState();

private slots:
    void selectPoint(int row);
    void addAction();
    void removeAction();
    void moveActionUp();
    void moveActionDown();
    void addPointToRoute();
    void removePointFromRoute();
    void moveRoutePointUp();
    void moveRoutePointDown();
    void save();

private:
    void rebuildPoints();
    void rebuildActions();
    void rebuildRoute();
    CruiseRoute& editableRoute();
    int selectedBayId() const;
    NavActionConfig makeAction(const QString& type) const;

    RosBridge* bridge_;
    MapNavigationData data_;
    QString nav_yaml_path_;
    QListWidget* points_{nullptr};
    QListWidget* route_points_{nullptr};
    QListWidget* actions_{nullptr};
    QComboBox* action_type_{nullptr};
    QSpinBox* action_bay_id_{nullptr};
    QLabel* point_empty_{nullptr};
    QLabel* route_empty_{nullptr};
    QLabel* action_empty_{nullptr};
    QLabel* action_title_{nullptr};
};

} // namespace agv::ui
