#pragma once

#include <QMainWindow>
class QStackedWidget;

namespace agv::ui {
class RosBridge;
class TopBar;
class SideNav;
class EStopBar;
class HomePage;
class TasksPage;
class MapsPage;
class ManualPage;
class DebugPage;
class SettingsPage;

class MainWindow : public QMainWindow {
    Q_OBJECT
public:
    explicit MainWindow(RosBridge* bridge, QWidget* parent = nullptr);

private slots:
    void onNav(int idx);

private:
    RosBridge*   bridge_;
    TopBar*      top_{nullptr};
    SideNav*     nav_{nullptr};
    EStopBar*    estop_{nullptr};
    QStackedWidget* stack_{nullptr};

    HomePage*     pHome_{nullptr};
    TasksPage*    pTasks_{nullptr};
    MapsPage*     pMaps_{nullptr};
    ManualPage*   pManual_{nullptr};
    DebugPage*    pDebug_{nullptr};
    SettingsPage* pSettings_{nullptr};
};

} // namespace agv::ui
