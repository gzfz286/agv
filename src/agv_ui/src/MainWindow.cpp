#include "agv_ui/MainWindow.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"

#include "agv_ui/widgets/TopBar.h"
#include "agv_ui/widgets/SideNav.h"
#include "agv_ui/widgets/EStopBar.h"

#include "agv_ui/pages/HomePage.h"
#include "agv_ui/pages/TasksPage.h"
#include "agv_ui/pages/MapsPage.h"
#include "agv_ui/pages/ManualPage.h"
#include "agv_ui/pages/DebugPage.h"
#include "agv_ui/pages/SettingsPage.h"

#include <QStackedWidget>
#include <QHBoxLayout>
#include <QVBoxLayout>
#include <QWidget>
#include <QMenuBar>
#include <QStatusBar>

namespace agv::ui {

using namespace theme;

MainWindow::MainWindow(RosBridge* bridge, QWidget* parent)
    : QMainWindow(parent), bridge_(bridge) {

    setWindowTitle("AGV 配送机器人");
    setMinimumSize(kWindowMinW, kWindowMinH);
    setStyleSheet(QString("QMainWindow { background:%1; }").arg(kBg.name()));

    // Hide menubar / statusbar to look less like a desktop app
    if (menuBar()) menuBar()->hide();
    if (statusBar()) statusBar()->hide();

    auto* central = new QWidget;
    setCentralWidget(central);

    auto* root = new QVBoxLayout(central);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(0);

    top_ = new TopBar;
    root->addWidget(top_);

    auto* mid = new QHBoxLayout;
    mid->setContentsMargins(0, 0, 0, 0);
    mid->setSpacing(0);

    nav_ = new SideNav;
    nav_->addEntry("⌂", "首页");
    nav_->addEntry("☰", "任务");
    nav_->addEntry("▤", "地图");
    nav_->addEntry("✋", "手动");
    nav_->addEntry("◉", "调试");
    nav_->addEntry("⚙", "设置");
    mid->addWidget(nav_);

    stack_ = new QStackedWidget;
    pHome_     = new HomePage(bridge_);
    pTasks_    = new TasksPage(bridge_);
    pMaps_     = new MapsPage(bridge_);
    pManual_   = new ManualPage(bridge_);
    pDebug_    = new DebugPage(bridge_);
    pSettings_ = new SettingsPage(bridge_);
    stack_->addWidget(pHome_);
    stack_->addWidget(pTasks_);
    stack_->addWidget(pMaps_);
    stack_->addWidget(pManual_);
    stack_->addWidget(pDebug_);
    stack_->addWidget(pSettings_);
    mid->addWidget(stack_, 1);

    root->addLayout(mid, 1);

    estop_ = new EStopBar(bridge_);
    root->addWidget(estop_);

    connect(nav_, &SideNav::selected, this, &MainWindow::onNav);
}

void MainWindow::onNav(int idx) { stack_->setCurrentIndex(idx); }

} // namespace agv::ui
