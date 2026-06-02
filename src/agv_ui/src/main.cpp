#include <QApplication>
#include <QStyleFactory>
#include <QCommandLineParser>
#include <QFile>
#include <QFontDatabase>
#include <QMetaType>

#include "agv_ui/MainWindow.h"
#include "agv_ui/RosBridge.h"
#include "agv_ui/AppState.h"

#include "agv_msgs/msg/battery_state.hpp"
#include "agv_msgs/msg/safety_state.hpp"
#include "agv_msgs/msg/robot_mode.hpp"
#include "agv_msgs/msg/task_status.hpp"
#include "agv_msgs/msg/task.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

#include <vector>

namespace {
void showDefaultFullscreen(agv::ui::MainWindow& w) {
    w.setWindowFlags(Qt::FramelessWindowHint);
    w.showFullScreen();
}
} // namespace

int main(int argc, char* argv[]) {
    QApplication app(argc, argv);
    app.setApplicationName("AGV UI");
    app.setOrganizationName("Property Robot");

    QCommandLineParser cli;
    cli.addHelpOption();
    QCommandLineOption optWindowed({"w","windowed"}, "Run windowed instead of fullscreen");
    QCommandLineOption optKiosk({"k","kiosk"}, "Kiosk mode (fullscreen, no decorations)");
    QCommandLineOption optGeom({"g","geometry"}, "Window geometry WxH+X+Y", "geom");
    cli.addOption(optWindowed);
    cli.addOption(optKiosk);
    cli.addOption(optGeom);
    // Pre-strip ROS args from argv so QCommandLineParser doesn't choke on them
    QStringList qtArgs;
    for (int i = 0; i < argc; ++i) {
        QString a = QString::fromLocal8Bit(argv[i]);
        if (a == "--ros-args") break;
        qtArgs << a;
    }
    cli.parse(qtArgs);
    if (cli.isSet("help")) { cli.showHelp(0); }

    // Register meta types so queued cross-thread signals work
    qRegisterMetaType<agv_msgs::msg::BatteryState>("agv_msgs::msg::BatteryState");
    qRegisterMetaType<agv_msgs::msg::SafetyState>("agv_msgs::msg::SafetyState");
    qRegisterMetaType<agv_msgs::msg::RobotMode>("agv_msgs::msg::RobotMode");
    qRegisterMetaType<agv_msgs::msg::TaskStatus>("agv_msgs::msg::TaskStatus");
    qRegisterMetaType<agv_msgs::msg::Task>("agv_msgs::msg::Task");
    qRegisterMetaType<std::vector<agv_msgs::msg::Task>>("std::vector<agv_msgs::msg::Task>");
    qRegisterMetaType<geometry_msgs::msg::Pose2D>("geometry_msgs::msg::Pose2D");
    qRegisterMetaType<sensor_msgs::msg::LaserScan>("sensor_msgs::msg::LaserScan");

    app.setStyle(QStyleFactory::create("Fusion"));

    auto* bridge = new agv::ui::RosBridge;
    bridge->start(argc, argv);

    agv::ui::MainWindow w(bridge);

    if (cli.isSet(optKiosk)) {
        showDefaultFullscreen(w);
    } else if (cli.isSet(optGeom)) {
        // parse WxH+X+Y
        auto g = cli.value(optGeom);
        int wpx = 1280, hpx = 800, x = 0, y = 0;
        std::sscanf(g.toUtf8().constData(), "%dx%d+%d+%d", &wpx, &hpx, &x, &y);
        w.resize(wpx, hpx);
        w.move(x, y);
        w.show();
    } else if (cli.isSet(optWindowed)) {
        w.resize(1280, 800);
        w.show();
    } else {
        showDefaultFullscreen(w);
    }

    int rc = app.exec();
    bridge->stop();
    delete bridge;
    return rc;
}
