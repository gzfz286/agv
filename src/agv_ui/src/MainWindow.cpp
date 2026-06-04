#include "agv_ui/MainWindow.h"

#include "agv_ui/AppState.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/Theme.h"
#include "agv_ui/pages/CruisePage.h"
#include "agv_ui/pages/DeliveryPage.h"
#include "agv_ui/pages/HistoryPage.h"
#include "agv_ui/pages/HomePage.h"
#include "agv_ui/pages/ManualPage.h"
#include "agv_ui/pages/RunPage.h"
#include "agv_ui/pages/SettingsPage.h"
#include "agv_ui/pages/StartCheckPage.h"
#include "agv_ui/widgets/EStopBar.h"
#include "agv_ui/widgets/PasswordDialog.h"
#include "agv_ui/widgets/TopBar.h"

#include <QDateTime>
#include <QDir>
#include <QMenuBar>
#include <QStackedWidget>
#include <QStatusBar>
#include <QVBoxLayout>
#include <QWidget>
#include <algorithm>

namespace agv::ui {

using namespace theme;

namespace {
enum PageIndex {
    PageHome = 0,
    PageDelivery,
    PageCruise,
    PageStartCheck,
    PageRun,
    PageHistory,
    PageManual,
    PageSettings
};
}

MainWindow::MainWindow(RosBridge* bridge, QWidget* parent)
    : QMainWindow(parent), bridge_(bridge) {
    setWindowTitle(QString::fromUtf8("AGV 配送机器人"));
    setMinimumSize(kWindowMinW, kWindowMinH);
    setStyleSheet(QString("QMainWindow { background:%1; }").arg(kBg.name()));

    if (menuBar()) menuBar()->hide();
    if (statusBar()) statusBar()->hide();

    auto* central = new QWidget;
    setCentralWidget(central);
    auto* root = new QVBoxLayout(central);
    root->setContentsMargins(0, 0, 0, 0);
    root->setSpacing(0);

    top_ = new TopBar;
    root->addWidget(top_);

    stack_ = new QStackedWidget;
    pHome_ = new HomePage(bridge_);
    pDelivery_ = new DeliveryPage(bridge_);
    pCruise_ = new CruisePage(bridge_);
    pStartCheck_ = new StartCheckPage(bridge_);
    pRun_ = new RunPage(bridge_);
    pHistory_ = new HistoryPage(bridge_);
    pManual_ = new ManualPage(bridge_);
    pSettings_ = new SettingsPage(bridge_);

    stack_->addWidget(pHome_);
    stack_->addWidget(pDelivery_);
    stack_->addWidget(pCruise_);
    stack_->addWidget(pStartCheck_);
    stack_->addWidget(pRun_);
    stack_->addWidget(pHistory_);
    stack_->addWidget(pManual_);
    stack_->addWidget(pSettings_);
    root->addWidget(stack_, 1);

    estop_ = new EStopBar(bridge_);
    root->addWidget(estop_);

    connect(pHome_, &HomePage::deliveryRequested, this, &MainWindow::showDelivery);
    connect(pHome_, &HomePage::cruiseRequested, this, &MainWindow::showCruise);
    connect(pHome_, &HomePage::manualRequested, this, &MainWindow::showManual);
    connect(pHome_, &HomePage::historyRequested, this, &MainWindow::showHistory);
    connect(pHome_, &HomePage::settingsRequested, this, &MainWindow::showSettings);
    connect(pDelivery_, &DeliveryPage::backRequested, this, &MainWindow::showHome);
    connect(pDelivery_, &DeliveryPage::pointSelected, this, &MainWindow::prepareDelivery);
    connect(pCruise_, &CruisePage::backRequested, this, &MainWindow::showHome);
    connect(pCruise_, &CruisePage::routeSelected, this, &MainWindow::prepareCruise);
    connect(pStartCheck_, &StartCheckPage::backRequested, this, &MainWindow::showHome);
    connect(pStartCheck_, &StartCheckPage::startAccepted, this, &MainWindow::startCheckedTask);
    connect(pHistory_, &HistoryPage::backRequested, this, &MainWindow::showHome);
    connect(pRun_, &RunPage::finished, this, &MainWindow::showHome);
    connect(pSettings_, &SettingsPage::backRequested, this, &MainWindow::showHome);
    connect(pManual_, &ManualPage::backRequested, this, &MainWindow::showHome);
    if (bridge_) {
        connect(bridge_, &RosBridge::notification, top_, &TopBar::showNotification);
    }

    loadLatestNavigationMap();
    showHome();
}

QString MainWindow::mapsDir() const {
    return QDir::home().filePath("agv_ws/maps");
}

QString MainWindow::timestampId() const {
    return QDateTime::currentDateTime().toString("yyyyMMdd_HHmmss");
}

bool MainWindow::loadLatestNavigationMap() {
    const auto maps = scanMapLibrary(mapsDir());
    const auto latest = newestMap(maps);
    if (!latest) {
        AppState::instance().clearCurrentMap();
        return false;
    }

    current_map_ = *latest;
    QString error;
    if (!current_map_.nav_yaml_path.isEmpty()) {
        if (auto loaded = loadNavigationData(current_map_.nav_yaml_path, &error)) {
            current_data_ = *loaded;
        } else {
            current_data_ = MapNavigationData();
        }
    } else {
        current_data_ = MapNavigationData();
    }

    if (current_data_.map_id.isEmpty()) current_data_.map_id = current_map_.map_id;
    if (current_data_.display_name.isEmpty()) current_data_.display_name = current_map_.display_name;
    if (!findNavPoint(current_data_, current_data_.start_point_id)) {
        current_data_.nav_points.prepend(ensureStartPoint(current_data_));
    }
    AppState::instance().setCurrentMap(current_map_, current_data_);

    const QString map_path = !current_map_.posegraph_path.isEmpty()
        ? current_map_.posegraph_path
        : current_map_.yaml_path;
    if (!map_path.isEmpty()) bridge_->requestLoadMap(map_path);
    return true;
}

void MainWindow::showHome() {
    AppState::instance().setLightRunMode(false);
    stack_->setCurrentIndex(PageHome);
}

void MainWindow::showDelivery() {
    loadLatestNavigationMap();
    pDelivery_->setNavigationData(current_data_);
    stack_->setCurrentIndex(PageDelivery);
}

void MainWindow::showCruise() {
    loadLatestNavigationMap();
    pCruise_->setNavigationData(current_data_);
    stack_->setCurrentIndex(PageCruise);
}

void MainWindow::showManual() {
    AppState::instance().setLightRunMode(false);
    stack_->setCurrentIndex(PageManual);
}

void MainWindow::showHistory() {
    pHistory_->reload();
    stack_->setCurrentIndex(PageHistory);
}

void MainWindow::showSettings() {
    if (!PasswordDialog::verify(this)) return;
    AppState::instance().setLightRunMode(false);
    stack_->setCurrentIndex(PageSettings);
}

void MainWindow::prepareDelivery(const QString& point_id) {
    const NavPoint* point = findNavPoint(current_data_, point_id);
    if (!point) return;
    const auto task = buildDeliveryTask(current_data_, *point, timestampId());
    pStartCheck_->setPendingTask(current_data_, task, point->name);
    stack_->setCurrentIndex(PageStartCheck);
}

void MainWindow::prepareCruise(const QString& route_id) {
    const auto it = std::find_if(
        current_data_.cruise_routes.begin(),
        current_data_.cruise_routes.end(),
        [&route_id](const CruiseRoute& route) { return route.id == route_id; });
    if (it == current_data_.cruise_routes.end()) return;
    QString error;
    auto task = buildCruiseTask(current_data_, *it, timestampId(), &error);
    if (!task) return;
    pStartCheck_->setPendingTask(current_data_, *task, it->name);
    stack_->setCurrentIndex(PageStartCheck);
}

void MainWindow::startCheckedTask(const agv_msgs::msg::Task& task, const QString& target_name) {
    AppState::instance().setLightRunMode(true);
    pRun_->setActiveTask(task, target_name);
    stack_->setCurrentIndex(PageRun);
    bridge_->requestStartNavigation();
    bridge_->startTask(task);
}

} // namespace agv::ui
