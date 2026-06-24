#pragma once

#include <QMainWindow>

#include "agv_ui/MapLibrary.h"
#include "agv_ui/NavigationData.h"
#include "agv_msgs/msg/task.hpp"

class QStackedWidget;

namespace agv::ui {
class CruisePage;
class DeliveryPage;
class EStopBar;
class HistoryPage;
class HomePage;
class ManualPage;
class RosBridge;
class RunPage;
class SettingsPage;
class StartCheckPage;
class TopBar;

class MainWindow : public QMainWindow {
    Q_OBJECT
public:
    explicit MainWindow(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void showHome();
    void showDelivery();
    void showCruise();
    void showManual();
    void showHistory();
    void showSettings();
    void prepareDelivery(const QString& point_id);
    void prepareCruise(const QString& route_id);
    void startCheckedTask(const agv_msgs::msg::Task& task, const QString& target_name);

private:
    bool loadLatestNavigationMap();
    void reloadLocalizationForStartCheck();
    QString mapsDir() const;
    QString timestampId() const;

    RosBridge* bridge_;
    TopBar* top_{nullptr};
    EStopBar* estop_{nullptr};
    QStackedWidget* stack_{nullptr};

    HomePage* pHome_{nullptr};
    DeliveryPage* pDelivery_{nullptr};
    CruisePage* pCruise_{nullptr};
    StartCheckPage* pStartCheck_{nullptr};
    RunPage* pRun_{nullptr};
    HistoryPage* pHistory_{nullptr};
    ManualPage* pManual_{nullptr};
    SettingsPage* pSettings_{nullptr};

    MapLibraryEntry current_map_;
    MapNavigationData current_data_;
};

} // namespace agv::ui
