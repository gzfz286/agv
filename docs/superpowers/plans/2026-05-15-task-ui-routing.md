# Task UI Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the touch-first delivery/cruise/manual UI workflow with password-protected settings, map navigation metadata, start-point checking, lightweight navigation run display, task action editing, and history records.

**Architecture:** Keep the existing `agv_slam`, `agv_nav`, `agv_task`, and `ManualPage` control paths intact. Add focused Qt/C++ data modules in `agv_ui` for `.nav.yaml`, map-library scanning, task generation, start checking, and history; then layer new pages on top of those modules. Extend `agv_task` only for missing arrival actions and wait-confirmation control.

**Tech Stack:** ROS 2 Humble, Qt6 Widgets, C++17, yaml-cpp, `agv_msgs`, Nav2 `NavigateToPose`, pytest source-contract tests, gtest for pure C++ UI logic.

---

## File Structure

Create these focused UI logic files:

- `src/agv_ui/include/agv_ui/NavigationData.h` and `src/agv_ui/src/NavigationData.cpp`: `.nav.yaml` schema, YAML load/save, start-point checking, delivery/cruise task generation.
- `src/agv_ui/include/agv_ui/MapLibrary.h` and `src/agv_ui/src/MapLibrary.cpp`: scan `~/agv_ws/maps`, group `.posegraph/.data/.yaml/.pgm/.nav.yaml`, choose newest map, build thumbnails.
- `src/agv_ui/include/agv_ui/TaskHistory.h` and `src/agv_ui/src/TaskHistory.cpp`: JSONL history append/read.
- `src/agv_ui/include/agv_ui/widgets/PasswordDialog.h` and `src/agv_ui/src/widgets/PasswordDialog.cpp`: numeric password dialog for settings.
- `src/agv_ui/include/agv_ui/pages/DeliveryPage.h` and `src/agv_ui/src/pages/DeliveryPage.cpp`: destination point selection.
- `src/agv_ui/include/agv_ui/pages/CruisePage.h` and `src/agv_ui/src/pages/CruisePage.cpp`: cruise route selection and ordering.
- `src/agv_ui/include/agv_ui/pages/StartCheckPage.h` and `src/agv_ui/src/pages/StartCheckPage.cpp`: push-to-start confirmation and tolerance feedback.
- `src/agv_ui/include/agv_ui/pages/RunPage.h` and `src/agv_ui/src/pages/RunPage.cpp`: lightweight running status page with cancel and emergency controls.
- `src/agv_ui/include/agv_ui/pages/HistoryPage.h` and `src/agv_ui/src/pages/HistoryPage.cpp`: task history list.
- `src/agv_ui/include/agv_ui/pages/MapEditorPage.h` and `src/agv_ui/src/pages/MapEditorPage.cpp`: map thumbnails, current map selection, mapping workflow, navigation-point capture.
- `src/agv_ui/include/agv_ui/pages/TaskEditorPage.h` and `src/agv_ui/src/pages/TaskEditorPage.cpp`: navigation-point arrival action editor.

Modify these existing UI files:

- `src/agv_ui/CMakeLists.txt`: add new source/header files, yaml-cpp, and tests.
- `src/agv_ui/include/agv_ui/AppState.h`, `src/agv_ui/src/AppState.cpp`: store current navigation map metadata and light-run flag.
- `src/agv_ui/include/agv_ui/RosBridge.h`, `src/agv_ui/src/RosBridge.cpp`: expose service result signals, continue-task client, light-run scan/map suppression.
- `src/agv_ui/include/agv_ui/MainWindow.h`, `src/agv_ui/src/MainWindow.cpp`: replace side-nav shell with kiosk stack, settings password gate, page transitions.
- `src/agv_ui/src/pages/HomePage.cpp`, `src/agv_ui/include/agv_ui/pages/HomePage.h`: emit navigation intents instead of directly starting first task.
- `src/agv_ui/src/pages/SettingsPage.cpp`, `src/agv_ui/include/agv_ui/pages/SettingsPage.h`: host system info, speed controls, map editor, task editor, system actions.

Modify task/action files only where needed:

- `src/agv_msgs/msg/Action.msg`: add `TYPE_MOVE_RELATIVE` and `TYPE_WAIT_CONFIRM`.
- `src/agv_msgs/srv/ContinueTask.srv`: new service to resume a wait-confirm action.
- `src/agv_msgs/CMakeLists.txt`: register the new service.
- `src/agv_task/src/task_loader.cpp`: parse `move_relative` and `wait_confirm`.
- `src/agv_task/include/agv_task/action_dispatcher.h`, `src/agv_task/src/action_dispatcher.cpp`: pusher IDs, relative move, wait-confirm callback.
- `src/agv_task/src/task_manager.cpp`: expose `continue_task`, set `STATE_PAUSED` while waiting for confirmation.

Tests to add or update:

- `src/agv_ui/test/test_navigation_data.cpp`
- `src/agv_ui/test/test_map_library.cpp`
- `src/agv_ui/test/test_task_history.cpp`
- `src/agv_ui/test/test_task_ui_source.py`
- `src/agv_task/test/test_action_dispatcher_source.py`
- `src/agv_task/test/test_wait_confirm_source.py`

---

### Task 1: Navigation Metadata Model

**Files:**
- Create: `src/agv_ui/include/agv_ui/NavigationData.h`
- Create: `src/agv_ui/src/NavigationData.cpp`
- Create: `src/agv_ui/test/test_navigation_data.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Write failing gtest for `.nav.yaml` round trip**

Create `src/agv_ui/test/test_navigation_data.cpp`:

```cpp
#include "agv_ui/NavigationData.h"

#include <gtest/gtest.h>
#include <QDir>
#include <QTemporaryDir>

using agv::ui::NavActionConfig;
using agv::ui::NavPoint;
using agv::ui::CruiseRoute;
using agv::ui::MapNavigationData;

TEST(NavigationData, SavesAndLoadsStartPointAndRoutes) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());
    const QString path = dir.path() + "/map_001.nav.yaml";

    MapNavigationData data;
    data.version = 1;
    data.map_id = "map_001";
    data.display_name = QString::fromUtf8("一层");
    data.start_point_id = "np_start";
    data.start_pose.x = 0.0;
    data.start_pose.y = 0.0;
    data.start_pose.theta = 0.0;
    data.start_tolerance_position_m = 0.30;
    data.start_tolerance_yaw_rad = 0.52;

    NavPoint start;
    start.id = "np_start";
    start.name = QString::fromUtf8("起点");
    start.pose = data.start_pose;
    start.position_tolerance_m = 0.30;
    start.heading_tolerance_rad = 0.52;
    data.nav_points.push_back(start);

    NavPoint p;
    p.id = "np_601";
    p.name = "601";
    p.pose.x = 3.2;
    p.pose.y = 1.1;
    p.pose.theta = 0.0;
    NavActionConfig action;
    action.type = "open_door";
    action.name = QString::fromUtf8("开 1 号仓门");
    action.params["door_id"] = 1;
    action.timeout_ms = 5000;
    action.critical = true;
    p.arrival_actions.push_back(action);
    data.nav_points.push_back(p);

    CruiseRoute route;
    route.id = "route_default";
    route.name = QString::fromUtf8("默认巡航");
    route.loops = 0;
    route.point_ids = {"np_start", "np_601"};
    data.cruise_routes.push_back(route);

    QString error;
    ASSERT_TRUE(agv::ui::saveNavigationData(path, data, &error)) << error.toStdString();

    auto loaded = agv::ui::loadNavigationData(path, &error);
    ASSERT_TRUE(loaded.has_value()) << error.toStdString();
    EXPECT_EQ(loaded->map_id, "map_001");
    EXPECT_EQ(loaded->start_point_id, "np_start");
    ASSERT_EQ(loaded->nav_points.size(), 2);
    EXPECT_EQ(loaded->nav_points[0].name, QString::fromUtf8("起点"));
    EXPECT_EQ(loaded->nav_points[1].arrival_actions[0].params.value("door_id").toInt(), 1);
    ASSERT_EQ(loaded->cruise_routes.size(), 1);
    EXPECT_EQ(loaded->cruise_routes[0].point_ids[1], "np_601");
}
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```powershell
python -m pytest src/agv_ui/test/test_task_ui_source.py -q
```

Expected: FAIL because `test_task_ui_source.py` may not exist yet or `NavigationData.h` is missing. If running gtest through `colcon` is faster in the target environment, run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_navigation_data --output-on-failure
```

Expected: configure or compile failure mentioning missing `agv_ui/NavigationData.h`.

- [ ] **Step 3: Add data types and YAML API**

Create `src/agv_ui/include/agv_ui/NavigationData.h`:

```cpp
#pragma once

#include <QMap>
#include <QString>
#include <QVariant>
#include <QVector>
#include <optional>

#include "agv_msgs/msg/action.hpp"
#include "agv_msgs/msg/task.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"

namespace agv::ui {

struct NavActionConfig {
    QString type;
    QString name;
    QMap<QString, QVariant> params;
    int timeout_ms{30000};
    bool critical{false};
};

struct NavPoint {
    QString id;
    QString name;
    geometry_msgs::msg::Pose2D pose;
    double position_tolerance_m{0.20};
    double heading_tolerance_rad{3.14};
    QVector<NavActionConfig> arrival_actions;
};

struct CruiseRoute {
    QString id;
    QString name;
    int loops{0};
    QVector<QString> point_ids;
};

struct MapNavigationData {
    int version{1};
    QString map_id;
    QString display_name;
    QString start_point_id{"np_start"};
    geometry_msgs::msg::Pose2D start_pose;
    double start_tolerance_position_m{0.30};
    double start_tolerance_yaw_rad{0.52};
    QVector<NavPoint> nav_points;
    QVector<CruiseRoute> cruise_routes;
};

std::optional<MapNavigationData> loadNavigationData(const QString& path, QString* error = nullptr);
bool saveNavigationData(const QString& path, const MapNavigationData& data, QString* error = nullptr);

const NavPoint* findNavPoint(const MapNavigationData& data, const QString& id);
NavPoint ensureStartPoint(MapNavigationData data);

double normalizeAngle(double radians);
double yawError(double actual, double expected);
double poseDistance(const geometry_msgs::msg::Pose2D& a, const geometry_msgs::msg::Pose2D& b);
bool isStartPoseWithinTolerance(
    const MapNavigationData& data,
    const geometry_msgs::msg::Pose2D& current,
    double* distance_m = nullptr,
    double* yaw_error_rad = nullptr);

agv_msgs::msg::Action toRosAction(const NavActionConfig& action);
agv_msgs::msg::Task buildDeliveryTask(
    const MapNavigationData& data,
    const NavPoint& target,
    const QString& timestamp_id);
std::optional<agv_msgs::msg::Task> buildCruiseTask(
    const MapNavigationData& data,
    const CruiseRoute& route,
    const QString& timestamp_id,
    QString* error = nullptr);

}  // namespace agv::ui
```

- [ ] **Step 4: Implement YAML read/write and ROS conversion**

Create `src/agv_ui/src/NavigationData.cpp`. Use `yaml-cpp` for parsing and emitting; use compact JSON strings for `agv_msgs::msg::Action.params_json`.

```cpp
#include "agv_ui/NavigationData.h"

#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <QtMath>
#include <yaml-cpp/yaml.h>

namespace agv::ui {
namespace {

uint8_t actionType(const QString& type) {
    using A = agv_msgs::msg::Action;
    if (type == "delay") return A::TYPE_DELAY;
    if (type == "open_door") return A::TYPE_OPEN_DOOR;
    if (type == "close_door") return A::TYPE_CLOSE_DOOR;
    if (type == "push_out" || type == "push") return A::TYPE_PUSH_OUT;
    if (type == "retract") return A::TYPE_RETRACT;
    if (type == "rotate") return A::TYPE_ROTATE;
    if (type == "wait_signal") return A::TYPE_WAIT_SIGNAL;
    if (type == "sound_cue") return A::TYPE_SOUND_CUE;
    if (type == "move_relative") return 8;
    if (type == "wait_confirm") return 9;
    return A::TYPE_CUSTOM;
}

QJsonObject paramsToJson(const QMap<QString, QVariant>& params) {
    QJsonObject obj;
    for (auto it = params.begin(); it != params.end(); ++it) {
        if (it.value().typeId() == QMetaType::Int) obj[it.key()] = it.value().toInt();
        else if (it.value().canConvert<double>()) obj[it.key()] = it.value().toDouble();
        else obj[it.key()] = it.value().toString();
    }
    return obj;
}

QMap<QString, QVariant> yamlParams(const YAML::Node& node) {
    QMap<QString, QVariant> out;
    if (!node || !node.IsMap()) return out;
    for (auto it = node.begin(); it != node.end(); ++it) {
        const QString key = QString::fromStdString(it->first.as<std::string>());
        const YAML::Node value = it->second;
        if (!value.IsScalar()) continue;
        const std::string raw = value.as<std::string>();
        try {
            size_t pos = 0;
            const double number = std::stod(raw, &pos);
            if (pos == raw.size()) out[key] = number;
            else out[key] = QString::fromStdString(raw);
        } catch (const std::exception&) {
            out[key] = QString::fromStdString(raw);
        }
    }
    return out;
}

void emitPose(YAML::Emitter& out, const geometry_msgs::msg::Pose2D& pose) {
    out << YAML::BeginMap
        << YAML::Key << "x" << YAML::Value << pose.x
        << YAML::Key << "y" << YAML::Value << pose.y
        << YAML::Key << "theta" << YAML::Value << pose.theta
        << YAML::EndMap;
}

}  // namespace

double normalizeAngle(double radians) {
    while (radians > M_PI) radians -= 2.0 * M_PI;
    while (radians < -M_PI) radians += 2.0 * M_PI;
    return radians;
}

double yawError(double actual, double expected) {
    return std::abs(normalizeAngle(actual - expected));
}

double poseDistance(const geometry_msgs::msg::Pose2D& a, const geometry_msgs::msg::Pose2D& b) {
    return std::hypot(a.x - b.x, a.y - b.y);
}

bool isStartPoseWithinTolerance(
    const MapNavigationData& data,
    const geometry_msgs::msg::Pose2D& current,
    double* distance_m,
    double* yaw_error_rad) {
    const double d = poseDistance(current, data.start_pose);
    const double y = yawError(current.theta, data.start_pose.theta);
    if (distance_m) *distance_m = d;
    if (yaw_error_rad) *yaw_error_rad = y;
    return d <= data.start_tolerance_position_m && y <= data.start_tolerance_yaw_rad;
}

const NavPoint* findNavPoint(const MapNavigationData& data, const QString& id) {
    for (const auto& point : data.nav_points) {
        if (point.id == id) return &point;
    }
    return nullptr;
}

NavPoint ensureStartPoint(MapNavigationData data) {
    const NavPoint* existing = findNavPoint(data, data.start_point_id);
    if (existing) return *existing;
    NavPoint start;
    start.id = data.start_point_id.isEmpty() ? "np_start" : data.start_point_id;
    start.name = QString::fromUtf8("起点");
    start.pose = data.start_pose;
    start.position_tolerance_m = data.start_tolerance_position_m;
    start.heading_tolerance_rad = data.start_tolerance_yaw_rad;
    return start;
}

agv_msgs::msg::Action toRosAction(const NavActionConfig& action) {
    agv_msgs::msg::Action msg;
    msg.type = actionType(action.type);
    msg.name = action.name.toStdString();
    msg.timeout_ms = action.timeout_ms;
    msg.critical = action.critical;
    msg.params_json = QJsonDocument(paramsToJson(action.params))
        .toJson(QJsonDocument::Compact)
        .toStdString();
    return msg;
}

agv_msgs::msg::Task buildDeliveryTask(
    const MapNavigationData& data,
    const NavPoint& target,
    const QString& timestamp_id) {
    agv_msgs::msg::Task task;
    task.id = QString("delivery_%1_%2").arg(timestamp_id, target.id).toStdString();
    task.name = QString::fromUtf8("配送 - %1").arg(target.name).toStdString();
    task.mode = agv_msgs::msg::Task::MODE_DELIVERY;
    task.map_id = data.map_id.toStdString();
    task.on_fail = agv_msgs::msg::Task::FAIL_RETRY;
    task.max_retries = 2;
    agv_msgs::msg::Waypoint wp;
    wp.name = target.name.toStdString();
    wp.pose = target.pose;
    wp.position_tolerance_m = target.position_tolerance_m;
    wp.heading_tolerance_rad = target.heading_tolerance_rad;
    for (const auto& action : target.arrival_actions) wp.actions_on_arrival.push_back(toRosAction(action));
    task.waypoints.push_back(wp);
    return task;
}

std::optional<agv_msgs::msg::Task> buildCruiseTask(
    const MapNavigationData& data,
    const CruiseRoute& route,
    const QString& timestamp_id,
    QString* error) {
    agv_msgs::msg::Task task;
    task.id = QString("cruise_%1_%2").arg(timestamp_id, route.id).toStdString();
    task.name = QString::fromUtf8("巡航 - %1").arg(route.name).toStdString();
    task.mode = agv_msgs::msg::Task::MODE_CRUISE;
    task.map_id = data.map_id.toStdString();
    task.cruise_loops = route.loops;
    task.on_fail = agv_msgs::msg::Task::FAIL_RETRY;
    task.max_retries = 2;
    for (const auto& point_id : route.point_ids) {
        const NavPoint* point = findNavPoint(data, point_id);
        if (!point) {
            if (error) *error = QString("missing nav point %1").arg(point_id);
            return std::nullopt;
        }
        agv_msgs::msg::Waypoint wp;
        wp.name = point->name.toStdString();
        wp.pose = point->pose;
        wp.position_tolerance_m = point->position_tolerance_m;
        wp.heading_tolerance_rad = point->heading_tolerance_rad;
        for (const auto& action : point->arrival_actions) wp.actions_on_arrival.push_back(toRosAction(action));
        task.waypoints.push_back(wp);
    }
    return task;
}

}  // namespace agv::ui
```

Add the YAML parsing and emitting functions in the same file after the pure helpers. Keep the field names exactly as the spec: `version`, `map_id`, `display_name`, `start_point_id`, `start_pose`, `start_tolerance`, `nav_points`, `arrival_actions`, and `cruise_routes`.

- [ ] **Step 5: Wire CMake**

Modify `src/agv_ui/CMakeLists.txt` with these exact additions:

```cmake
find_package(yaml-cpp REQUIRED)
```

Insert `src/NavigationData.cpp` into `set(SRC)` immediately after `src/AppState.cpp`.

Insert `include/agv_ui/NavigationData.h` into `set(HEADERS)` immediately after `include/agv_ui/AppState.h`.

Add `yaml-cpp` to the existing `target_link_libraries(agv_ui_node` block immediately after `Qt6::Network`.

The resulting added entries are:

```cmake
    src/NavigationData.cpp
    include/agv_ui/NavigationData.h
    yaml-cpp
```

if(BUILD_TESTING)
    ament_add_gtest(test_navigation_data
        test/test_navigation_data.cpp
        src/NavigationData.cpp
    )
    target_include_directories(test_navigation_data PRIVATE include)
    ament_target_dependencies(test_navigation_data
        agv_msgs
        geometry_msgs
    )
    target_link_libraries(test_navigation_data Qt6::Core yaml-cpp)
endif()
```

- [ ] **Step 6: Run tests and commit**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_navigation_data --output-on-failure
```

Expected: PASS.

Commit:

```bash
git add src/agv_ui/include/agv_ui/NavigationData.h src/agv_ui/src/NavigationData.cpp src/agv_ui/test/test_navigation_data.cpp src/agv_ui/CMakeLists.txt
git commit -m "feat: add navigation metadata model"
```

---

### Task 2: Start Check and Task Builder Tests

**Files:**
- Modify: `src/agv_ui/test/test_navigation_data.cpp`
- Modify: `src/agv_ui/src/NavigationData.cpp`
- Modify: `src/agv_ui/include/agv_ui/NavigationData.h`

- [ ] **Step 1: Add failing tests for start tolerance and task generation**

Append to `src/agv_ui/test/test_navigation_data.cpp`:

```cpp
TEST(NavigationData, ChecksStartToleranceByDistanceAndYaw) {
    MapNavigationData data;
    data.start_pose.x = 1.0;
    data.start_pose.y = 2.0;
    data.start_pose.theta = 0.0;
    data.start_tolerance_position_m = 0.30;
    data.start_tolerance_yaw_rad = 0.52;

    geometry_msgs::msg::Pose2D ok;
    ok.x = 1.10;
    ok.y = 2.10;
    ok.theta = 0.20;
    double distance = 0.0;
    double yaw = 0.0;
    EXPECT_TRUE(agv::ui::isStartPoseWithinTolerance(data, ok, &distance, &yaw));
    EXPECT_LT(distance, 0.30);
    EXPECT_LT(yaw, 0.52);

    geometry_msgs::msg::Pose2D far = ok;
    far.x = 1.50;
    EXPECT_FALSE(agv::ui::isStartPoseWithinTolerance(data, far));

    geometry_msgs::msg::Pose2D turned = ok;
    turned.theta = 1.0;
    EXPECT_FALSE(agv::ui::isStartPoseWithinTolerance(data, turned));
}

TEST(NavigationData, BuildsDeliveryAndCruiseTasks) {
    MapNavigationData data;
    data.map_id = "map_001";

    NavPoint start;
    start.id = "np_start";
    start.name = QString::fromUtf8("起点");
    data.nav_points.push_back(start);

    NavPoint target;
    target.id = "np_601";
    target.name = "601";
    target.pose.x = 3.0;
    target.pose.y = 1.0;
    NavActionConfig action;
    action.type = "delay";
    action.name = QString::fromUtf8("等待");
    action.params["ms"] = 3000;
    target.arrival_actions.push_back(action);
    data.nav_points.push_back(target);

    const auto delivery = agv::ui::buildDeliveryTask(data, target, "20260515_103000");
    EXPECT_EQ(delivery.mode, agv_msgs::msg::Task::MODE_DELIVERY);
    EXPECT_EQ(delivery.map_id, "map_001");
    ASSERT_EQ(delivery.waypoints.size(), 1);
    EXPECT_EQ(delivery.waypoints[0].name, "601");
    ASSERT_EQ(delivery.waypoints[0].actions_on_arrival.size(), 1);

    CruiseRoute route;
    route.id = "route_default";
    route.name = QString::fromUtf8("默认巡航");
    route.loops = 0;
    route.point_ids = {"np_start", "np_601"};
    QString error;
    const auto cruise = agv::ui::buildCruiseTask(data, route, "20260515_103000", &error);
    ASSERT_TRUE(cruise.has_value()) << error.toStdString();
    EXPECT_EQ(cruise->mode, agv_msgs::msg::Task::MODE_CRUISE);
    ASSERT_EQ(cruise->waypoints.size(), 2);
    EXPECT_EQ(cruise->waypoints[0].name, QString::fromUtf8("起点").toStdString());
}
```

- [ ] **Step 2: Run test to verify failure if helpers are incomplete**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_navigation_data --output-on-failure
```

Expected: FAIL if `buildDeliveryTask`, `buildCruiseTask`, or tolerance helpers are not fully implemented.

- [ ] **Step 3: Complete helper implementation**

Finish any missing functions in `NavigationData.cpp` from Task 1. Ensure:

- `start_point_id` can point to a normal `NavPoint`.
- Delivery task can target the start point.
- Cruise task fails with a clear `missing nav point <id>` message when a route references a missing point.
- Action params serialize to compact JSON.

- [ ] **Step 4: Run tests and commit**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_navigation_data --output-on-failure
```

Expected: PASS.

Commit:

```bash
git add src/agv_ui/include/agv_ui/NavigationData.h src/agv_ui/src/NavigationData.cpp src/agv_ui/test/test_navigation_data.cpp
git commit -m "test: cover navigation task generation"
```

---

### Task 3: Map Library Scanner and Thumbnails

**Files:**
- Create: `src/agv_ui/include/agv_ui/MapLibrary.h`
- Create: `src/agv_ui/src/MapLibrary.cpp`
- Create: `src/agv_ui/test/test_map_library.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Write failing tests for newest-map selection**

Create `src/agv_ui/test/test_map_library.cpp`:

```cpp
#include "agv_ui/MapLibrary.h"

#include <gtest/gtest.h>
#include <QFile>
#include <QTemporaryDir>
#include <QTextStream>
#include <QThread>

namespace {
void touch(const QString& path, const QByteArray& content = "x") {
    QFile f(path);
    ASSERT_TRUE(f.open(QFile::WriteOnly));
    f.write(content);
}
}

TEST(MapLibrary, ScansMapGroupsAndSelectsNewest) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    touch(dir.path() + "/old_map.posegraph");
    touch(dir.path() + "/old_map.data");
    touch(dir.path() + "/old_map.yaml", "image: old_map.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/old_map.nav.yaml", "version: 1\nmap_id: old_map\nnav_points: []\n");

    QThread::msleep(20);

    touch(dir.path() + "/new_map.posegraph");
    touch(dir.path() + "/new_map.data");
    touch(dir.path() + "/new_map.yaml", "image: new_map.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n");
    touch(dir.path() + "/new_map.nav.yaml", "version: 1\nmap_id: new_map\nnav_points: []\n");

    const auto maps = agv::ui::scanMapLibrary(dir.path());
    ASSERT_EQ(maps.size(), 2);
    const auto newest = agv::ui::newestMap(maps);
    ASSERT_TRUE(newest.has_value());
    EXPECT_EQ(newest->map_id, "new_map");
    EXPECT_TRUE(newest->posegraph_path.endsWith("new_map.posegraph"));
    EXPECT_TRUE(newest->nav_yaml_path.endsWith("new_map.nav.yaml"));
}
```

- [ ] **Step 2: Run test to verify failure**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_map_library --output-on-failure
```

Expected: compile failure mentioning missing `agv_ui/MapLibrary.h`.

- [ ] **Step 3: Add map library API**

Create `src/agv_ui/include/agv_ui/MapLibrary.h`:

```cpp
#pragma once

#include <QDateTime>
#include <QImage>
#include <QString>
#include <QVector>
#include <optional>

namespace agv::ui {

struct MapLibraryEntry {
    QString map_id;
    QString display_name;
    QString base_path;
    QString posegraph_path;
    QString data_path;
    QString yaml_path;
    QString pgm_path;
    QString nav_yaml_path;
    QDateTime modified_at;
    int nav_point_count{0};
    bool has_required_posegraph_pair{false};
};

QVector<MapLibraryEntry> scanMapLibrary(const QString& maps_dir);
std::optional<MapLibraryEntry> newestMap(const QVector<MapLibraryEntry>& maps);
QImage loadMapThumbnail(const MapLibraryEntry& entry, int max_side_px = 220);

}  // namespace agv::ui
```

- [ ] **Step 4: Implement scanner and thumbnail loader**

Create `src/agv_ui/src/MapLibrary.cpp`. Rules:

- Group files by base name without suffix.
- Prefer `.posegraph` modified time, then `.yaml`, then `.pgm`.
- Count `nav_points` in `.nav.yaml` using `loadNavigationData`.
- Load thumbnail from `.pgm` if present; return null `QImage` if missing or unreadable.

- [ ] **Step 5: Wire CMake**

Add to `SRC`, `HEADERS`, and test section:

```cmake
src/MapLibrary.cpp
include/agv_ui/MapLibrary.h

ament_add_gtest(test_map_library
    test/test_map_library.cpp
    src/MapLibrary.cpp
    src/NavigationData.cpp
)
target_include_directories(test_map_library PRIVATE include)
ament_target_dependencies(test_map_library agv_msgs geometry_msgs)
target_link_libraries(test_map_library Qt6::Core Qt6::Gui yaml-cpp)
```

- [ ] **Step 6: Run tests and commit**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R "test_map_library|test_navigation_data" --output-on-failure
```

Expected: PASS.

Commit:

```bash
git add src/agv_ui/include/agv_ui/MapLibrary.h src/agv_ui/src/MapLibrary.cpp src/agv_ui/test/test_map_library.cpp src/agv_ui/CMakeLists.txt
git commit -m "feat: add map library scanner"
```

---

### Task 4: Task History Store

**Files:**
- Create: `src/agv_ui/include/agv_ui/TaskHistory.h`
- Create: `src/agv_ui/src/TaskHistory.cpp`
- Create: `src/agv_ui/test/test_task_history.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Write failing history tests**

Create `src/agv_ui/test/test_task_history.cpp`:

```cpp
#include "agv_ui/TaskHistory.h"

#include <gtest/gtest.h>
#include <QTemporaryDir>

TEST(TaskHistory, AppendsAndReadsNewestFirst) {
    QTemporaryDir dir;
    ASSERT_TRUE(dir.isValid());

    agv::ui::TaskHistoryRecord first;
    first.started_at = "2026-05-15T10:30:00+08:00";
    first.ended_at = "2026-05-15T10:32:20+08:00";
    first.mode = "delivery";
    first.task_id = "delivery_1";
    first.task_name = QString::fromUtf8("配送 - 601");
    first.map_id = "map_001";
    first.target = "601";
    first.result = "succeeded";
    first.detail = "completed";

    agv::ui::TaskHistoryRecord second = first;
    second.started_at = "2026-05-15T11:00:00+08:00";
    second.task_id = "cruise_1";
    second.mode = "cruise";
    second.result = "cancelled";
    second.cancelled = true;

    QString error;
    ASSERT_TRUE(agv::ui::appendTaskHistory(dir.path(), first, &error)) << error.toStdString();
    ASSERT_TRUE(agv::ui::appendTaskHistory(dir.path(), second, &error)) << error.toStdString();

    const auto rows = agv::ui::readTaskHistory(dir.path(), 10, &error);
    ASSERT_EQ(rows.size(), 2);
    EXPECT_EQ(rows[0].task_id, "cruise_1");
    EXPECT_TRUE(rows[0].cancelled);
    EXPECT_EQ(rows[1].task_id, "delivery_1");
}
```

- [ ] **Step 2: Run test to verify failure**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_task_history --output-on-failure
```

Expected: compile failure for missing `TaskHistory.h`.

- [ ] **Step 3: Add API and implementation**

Create `TaskHistory.h` with:

```cpp
#pragma once

#include <QString>
#include <QVector>

namespace agv::ui {

struct TaskHistoryRecord {
    QString started_at;
    QString ended_at;
    QString mode;
    QString task_id;
    QString task_name;
    QString map_id;
    QString target;
    QString result;
    bool cancelled{false};
    bool emergency_stop{false};
    QString detail;
};

bool appendTaskHistory(const QString& history_dir, const TaskHistoryRecord& record, QString* error = nullptr);
QVector<TaskHistoryRecord> readTaskHistory(const QString& history_dir, int limit, QString* error = nullptr);
QString defaultTaskHistoryDir();

}  // namespace agv::ui
```

Implement JSONL append/read in `TaskHistory.cpp` using `QJsonObject`, `QJsonDocument`, `QFile`, and `QDir`. Use one file per month:

```text
task_history_YYYYMM.jsonl
```

- [ ] **Step 4: Wire CMake, run tests, commit**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R test_task_history --output-on-failure
```

Expected: PASS.

Commit:

```bash
git add src/agv_ui/include/agv_ui/TaskHistory.h src/agv_ui/src/TaskHistory.cpp src/agv_ui/test/test_task_history.cpp src/agv_ui/CMakeLists.txt
git commit -m "feat: add task history store"
```

---

### Task 5: Source Contracts for UI Routing

**Files:**
- Create: `src/agv_ui/test/test_task_ui_source.py`

- [ ] **Step 1: Add source-contract tests before UI edits**

Create `src/agv_ui/test/test_task_ui_source.py`:

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_manual_page_is_not_reworked_by_task_ui():
    main_window = read("src/agv_ui/src/MainWindow.cpp")
    manual_source = read("src/agv_ui/src/pages/ManualPage.cpp")

    assert "new ManualPage(bridge_)" in main_window
    assert "wheel_set_enable" not in main_window
    assert "setWheelEnable(true)" in manual_source
    assert "publishCmdVel" in manual_source


def test_settings_requires_password_gate():
    main_window = read("src/agv_ui/src/MainWindow.cpp")
    password_dialog = read("src/agv_ui/src/widgets/PasswordDialog.cpp")

    assert "PasswordDialog" in main_window
    assert "88888888" in password_dialog
    assert "showSettingsWithPassword" in main_window


def test_run_page_does_not_render_map_or_scan():
    run_page = read("src/agv_ui/src/pages/RunPage.cpp")
    run_header = read("src/agv_ui/include/agv_ui/pages/RunPage.h")

    assert "MapCanvas" not in run_page
    assert "ScanCanvas" not in run_page
    assert "lastMap()" not in run_page
    assert "lastScan()" not in run_page
    assert "cancelTask" in run_page
    assert "requestEStop" in run_page
    assert "RunPage" in run_header


def test_map_editor_uses_library_not_open_file_dialog_for_user_loading():
    map_editor = read("src/agv_ui/src/pages/MapEditorPage.cpp")

    assert "scanMapLibrary" in map_editor
    assert "newestMap" in map_editor
    assert "QFileDialog::getOpenFileName" not in map_editor
    assert "loadMapThumbnail" in map_editor


def test_delivery_and_cruise_use_current_navigation_metadata():
    delivery = read("src/agv_ui/src/pages/DeliveryPage.cpp")
    cruise = read("src/agv_ui/src/pages/CruisePage.cpp")

    assert "buildDeliveryTask" in delivery
    assert "currentNavigationData" in delivery
    assert "buildCruiseTask" in cruise
    assert "currentNavigationData" in cruise
```

- [ ] **Step 2: Run source tests to verify failure**

Run:

```powershell
python -m pytest src/agv_ui/test/test_task_ui_source.py -q
```

Expected: FAIL because the new pages and password dialog do not exist yet.

- [ ] **Step 3: Commit failing source contract only if your workflow allows red tests**

Preferred for this repo: do not commit failing tests alone. Keep this file uncommitted until Tasks 6-9 make it pass.

---

### Task 6: AppState and RosBridge Support

**Files:**
- Modify: `src/agv_ui/include/agv_ui/AppState.h`
- Modify: `src/agv_ui/src/AppState.cpp`
- Modify: `src/agv_ui/include/agv_ui/RosBridge.h`
- Modify: `src/agv_ui/src/RosBridge.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Add AppState fields for current map metadata and light mode**

In `AppState.h`, include `NavigationData.h` and add:

```cpp
MapNavigationData currentNavigationData() const;
QString currentMapBasePath() const;
bool lightRunMode() const;
void setCurrentNavigationData(const MapNavigationData& data, const QString& base_path);
void setLightRunMode(bool enabled);

signals:
    void navigationDataChanged();
    void lightRunModeChanged(bool enabled);

private:
    MapNavigationData nav_data_;
    QString map_base_path_;
    bool light_run_mode_{false};
```

In `AppState.cpp`, implement them with the existing `LOCK` pattern and emit `navigationDataChanged()` when metadata changes.

- [ ] **Step 2: Add RosBridge result signals**

In `RosBridge.h`, add:

```cpp
void requestContinueTask(const QString& task_id);

signals:
    void mappingStartResult(bool success, const QString& message);
    void mapSaveResult(bool success, const QString& saved_path);
    void mapLoadResult(bool success, const QString& detail);
    void taskStartResult(bool accepted, const QString& detail);
    void taskContinueResult(bool accepted, const QString& detail);
```

Also add:

```cpp
#include "agv_msgs/srv/continue_task.hpp"
rclcpp::Client<agv_msgs::srv::ContinueTask>::SharedPtr cli_continue_task_;
```

- [ ] **Step 3: Implement light-run suppression**

In `RosBridge.cpp`, when scan or map callbacks arrive, check:

```cpp
if (AppState::instance().lightRunMode()) return;
```

inside the GUI-thread lambda before calling `setScan` or `setMap`. Do not suppress battery, safety, mode, task status, or TF pose.

- [ ] **Step 4: Emit service results**

Update existing async service callbacks:

- `startTask`: emit `taskStartResult(r->accepted, detail)`.
- `requestStartMapping`: emit `mappingStartResult(r->success, message)`.
- `requestSaveMap`: emit `mapSaveResult(r->success, saved_path)`.
- `requestLoadMap`: emit `mapLoadResult(r->success, detail)`.

Create `requestContinueTask`:

```cpp
void RosBridge::requestContinueTask(const QString& task_id) {
    if (!cli_continue_task_ || !cli_continue_task_->service_is_ready()) {
        emit taskContinueResult(false, "continue_task service unavailable");
        return;
    }
    auto req = std::make_shared<agv_msgs::srv::ContinueTask::Request>();
    req->task_id = task_id.toStdString();
    cli_continue_task_->async_send_request(req,
        [this](rclcpp::Client<agv_msgs::srv::ContinueTask>::SharedFuture f) {
            auto r = f.get();
            const QString detail = QString::fromStdString(r->detail);
            emit taskContinueResult(r->accepted, detail);
            emit notification(r->accepted ? "info" : "warn", detail);
        });
}
```

- [ ] **Step 5: Build or source-test**

Run:

```powershell
python -m pytest src/agv_ui/test/test_maps_workflow_source.py -q
```

Expected: PASS for existing map workflow contracts.

Run full package build on the target or ROS shell:

```bash
colcon build --packages-select agv_msgs agv_ui
```

Expected: PASS after Task 10 adds `ContinueTask.srv`. If Task 10 has not been run yet, expect a compile failure for `continue_task.hpp` and defer this commit until Task 10 creates the service.

---

### Task 7: Main Kiosk Shell and Password Gate

**Files:**
- Create: `src/agv_ui/include/agv_ui/widgets/PasswordDialog.h`
- Create: `src/agv_ui/src/widgets/PasswordDialog.cpp`
- Modify: `src/agv_ui/include/agv_ui/MainWindow.h`
- Modify: `src/agv_ui/src/MainWindow.cpp`
- Modify: `src/agv_ui/include/agv_ui/pages/HomePage.h`
- Modify: `src/agv_ui/src/pages/HomePage.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Add password dialog**

Create `PasswordDialog.h`:

```cpp
#pragma once

#include <QDialog>

class QLabel;
class QLineEdit;

namespace agv::ui {

class PasswordDialog : public QDialog {
    Q_OBJECT
public:
    explicit PasswordDialog(QWidget* parent = nullptr);
    bool acceptedPassword() const { return accepted_password_; }

private slots:
    void appendDigit();
    void backspace();
    void clearInput();
    void submit();

private:
    QLineEdit* input_{nullptr};
    QLabel* error_{nullptr};
    bool accepted_password_{false};
};

}  // namespace agv::ui
```

Create `PasswordDialog.cpp` with large numeric buttons `0..9`, delete, clear, cancel, and OK. Hard-code:

```cpp
static constexpr const char* kSettingsPassword = "88888888";
```

On OK, accept only when `input_->text() == kSettingsPassword`; otherwise show `密码错误`.

- [ ] **Step 2: Convert HomePage buttons into page-intent signals**

In `HomePage.h`, add signals:

```cpp
signals:
    void deliveryRequested();
    void cruiseRequested();
    void manualRequested();
    void historyRequested();
    void settingsRequested();
```

In `HomePage.cpp`, replace direct task starts for delivery/cruise with signal emits. Keep status cards. Add or relabel main entry cards:

- 配送
- 巡航
- 手动
- 历史
- 设置

Do not edit `ManualPage.cpp`.

- [ ] **Step 3: Update MainWindow page routing**

In `MainWindow.h`, add pointers for new pages:

```cpp
class DeliveryPage;
class CruisePage;
class StartCheckPage;
class RunPage;
class HistoryPage;
class MapEditorPage;
class TaskEditorPage;

void showHome();
void showDelivery();
void showCruise();
void showManual();
void showHistory();
void showSettingsWithPassword();
void showRunPage();
```

In `MainWindow.cpp`, keep `pManual_ = new ManualPage(bridge_)`. Connect `HomePage` signals. In `showSettingsWithPassword`, run:

```cpp
PasswordDialog dialog(this);
if (dialog.exec() == QDialog::Accepted && dialog.acceptedPassword()) {
    stack_->setCurrentWidget(pSettings_);
}
```

- [ ] **Step 4: Wire CMake and run source tests**

Run:

```powershell
python -m pytest src/agv_ui/test/test_task_ui_source.py::test_manual_page_is_not_reworked_by_task_ui src/agv_ui/test/test_task_ui_source.py::test_settings_requires_password_gate -q
```

Expected: PASS after new files are connected.

Commit:

```bash
git add src/agv_ui/include/agv_ui/widgets/PasswordDialog.h src/agv_ui/src/widgets/PasswordDialog.cpp src/agv_ui/include/agv_ui/MainWindow.h src/agv_ui/src/MainWindow.cpp src/agv_ui/include/agv_ui/pages/HomePage.h src/agv_ui/src/pages/HomePage.cpp src/agv_ui/CMakeLists.txt src/agv_ui/test/test_task_ui_source.py
git commit -m "feat: add kiosk shell password gate"
```

---

### Task 8: Delivery, Cruise, Start Check, Run, and History Pages

**Files:**
- Create: `src/agv_ui/include/agv_ui/pages/DeliveryPage.h`
- Create: `src/agv_ui/src/pages/DeliveryPage.cpp`
- Create: `src/agv_ui/include/agv_ui/pages/CruisePage.h`
- Create: `src/agv_ui/src/pages/CruisePage.cpp`
- Create: `src/agv_ui/include/agv_ui/pages/StartCheckPage.h`
- Create: `src/agv_ui/src/pages/StartCheckPage.cpp`
- Create: `src/agv_ui/include/agv_ui/pages/RunPage.h`
- Create: `src/agv_ui/src/pages/RunPage.cpp`
- Create: `src/agv_ui/include/agv_ui/pages/HistoryPage.h`
- Create: `src/agv_ui/src/pages/HistoryPage.cpp`
- Modify: `src/agv_ui/include/agv_ui/MainWindow.h`
- Modify: `src/agv_ui/src/MainWindow.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Implement DeliveryPage**

`DeliveryPage` reads `AppState::instance().currentNavigationData()`, renders each `NavPoint` as a large button, and emits:

```cpp
signals:
    void backRequested();
    void targetSelected(const agv::ui::NavPoint& point);
```

On 出发, call `buildDeliveryTask(data, selected_point, timestamp)` and pass the task plus point name to `MainWindow`.

- [ ] **Step 2: Implement CruisePage**

`CruisePage` renders `cruise_routes`. It emits a selected `agv_msgs::msg::Task` from `buildCruiseTask`. It marks a route unavailable if `buildCruiseTask` returns an error.

- [ ] **Step 3: Implement StartCheckPage**

`StartCheckPage` accepts a pending task and target label. It shows the push-to-start prompt and a retry button. On confirm:

```cpp
const auto current = AppState::instance().pose();
double d = 0.0;
double y = 0.0;
if (!isStartPoseWithinTolerance(data, current, &d, &y)) {
    showFailure(d, y);
    return;
}
bridge_->requestStartNavigation();
```

On `navigationStartResult(true, message)`, call `bridge_->startTask(pending_task_)`, switch to `RunPage`, and enable light-run mode.

- [ ] **Step 4: Implement RunPage**

`RunPage` displays `TaskStatus`, target label, progress, current action, detail, cancel, continue, and emergency stop. It must not include `MapCanvas`, `ScanCanvas`, `lastMap`, or `lastScan`.

Cancel button:

```cpp
bridge_->cancelTask(QString::fromStdString(AppState::instance().taskStatus().task_id));
```

Continue button:

```cpp
bridge_->requestContinueTask(QString::fromStdString(AppState::instance().taskStatus().task_id));
```

Emergency button:

```cpp
bridge_->requestEStop();
```

When status reaches succeeded, failed, or cancelled, append a history record and disable light-run mode.

- [ ] **Step 5: Implement HistoryPage**

`HistoryPage` calls `readTaskHistory(defaultTaskHistoryDir(), 200)` and renders newest first. Include result, mode, target, start/end time, and detail.

- [ ] **Step 6: Wire MainWindow transitions**

Connect:

- Home 配送 -> DeliveryPage
- Home 巡航 -> CruisePage
- Home 手动 -> ManualPage
- Home 历史 -> HistoryPage
- Delivery/Cruise selected task -> StartCheckPage
- StartCheck passed -> RunPage

- [ ] **Step 7: Run source tests and commit**

Run:

```powershell
python -m pytest src/agv_ui/test/test_task_ui_source.py -q
```

Expected: PASS for manual unchanged, password gate, run page, delivery/cruise metadata use.

Commit:

```bash
git add src/agv_ui/include/agv_ui/pages/DeliveryPage.h src/agv_ui/src/pages/DeliveryPage.cpp src/agv_ui/include/agv_ui/pages/CruisePage.h src/agv_ui/src/pages/CruisePage.cpp src/agv_ui/include/agv_ui/pages/StartCheckPage.h src/agv_ui/src/pages/StartCheckPage.cpp src/agv_ui/include/agv_ui/pages/RunPage.h src/agv_ui/src/pages/RunPage.cpp src/agv_ui/include/agv_ui/pages/HistoryPage.h src/agv_ui/src/pages/HistoryPage.cpp src/agv_ui/include/agv_ui/MainWindow.h src/agv_ui/src/MainWindow.cpp src/agv_ui/CMakeLists.txt src/agv_ui/test/test_task_ui_source.py
git commit -m "feat: add delivery cruise run pages"
```

---

### Task 9: Settings Map Editor and Task Editor

**Files:**
- Create: `src/agv_ui/include/agv_ui/pages/MapEditorPage.h`
- Create: `src/agv_ui/src/pages/MapEditorPage.cpp`
- Create: `src/agv_ui/include/agv_ui/pages/TaskEditorPage.h`
- Create: `src/agv_ui/src/pages/TaskEditorPage.cpp`
- Modify: `src/agv_ui/include/agv_ui/pages/SettingsPage.h`
- Modify: `src/agv_ui/src/pages/SettingsPage.cpp`
- Modify: `src/agv_ui/CMakeLists.txt`

- [ ] **Step 1: Implement MapEditorPage thumbnails and current map selection**

`MapEditorPage` scans `~/agv_ws/maps` on show, calls `newestMap`, and sets AppState current metadata from matching `.nav.yaml`. Render map cards with:

- thumbnail from `loadMapThumbnail`
- map name
- modified time
- nav point count
- current badge

No `QFileDialog::getOpenFileName` is allowed in this page.

- [ ] **Step 2: Implement map save integration**

On save-map result from RosBridge:

1. Determine base path from returned `saved_path`.
2. Create `MapNavigationData` if absent.
3. Ensure `start_point_id=np_start`.
4. Ensure "起点" `NavPoint` matches `start_pose`.
5. Save `<base>.nav.yaml`.
6. Refresh map library and mark the saved map current.

- [ ] **Step 3: Implement navigation point capture**

Add a "设置导航点" button while mapping is active. It reads `AppState::instance().pose()`, prompts for a name, creates a stable ID like `np_<timestamp>`, and saves the metadata.

- [ ] **Step 4: Implement TaskEditorPage action editor**

`TaskEditorPage` lists nav points from current metadata. For selected point, list `arrival_actions`. Add buttons:

- 添加动作
- 删除动作
- 上移
- 下移
- 保存

Action types and params:

- `rotate`: `angle_deg`, `speed_dps`
- `move_relative`: `distance_m`, `speed_mps`
- `open_door`: `door_id`
- `close_door`: `door_id`
- `push_out`: `pusher_id`
- `retract`: `pusher_id`
- `delay`: `ms`
- `wait_confirm`: `message`

- [ ] **Step 5: Host editors inside SettingsPage**

Use tabs or stacked section buttons:

- 系统信息
- 导航速度
- 地图编辑
- 任务编辑
- 系统操作

Keep existing speed buttons and system restart/exit behavior.

- [ ] **Step 6: Run source tests and commit**

Run:

```powershell
python -m pytest src/agv_ui/test/test_task_ui_source.py::test_map_editor_uses_library_not_open_file_dialog_for_user_loading -q
```

Expected: PASS.

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R "test_navigation_data|test_map_library" --output-on-failure
```

Expected: PASS.

Commit:

```bash
git add src/agv_ui/include/agv_ui/pages/MapEditorPage.h src/agv_ui/src/pages/MapEditorPage.cpp src/agv_ui/include/agv_ui/pages/TaskEditorPage.h src/agv_ui/src/pages/TaskEditorPage.cpp src/agv_ui/include/agv_ui/pages/SettingsPage.h src/agv_ui/src/pages/SettingsPage.cpp src/agv_ui/CMakeLists.txt
git commit -m "feat: add map and task editors"
```

---

### Task 10: Task Action Extensions and Wait Confirmation

**Files:**
- Modify: `src/agv_msgs/msg/Action.msg`
- Create: `src/agv_msgs/srv/ContinueTask.srv`
- Modify: `src/agv_msgs/CMakeLists.txt`
- Modify: `src/agv_task/src/task_loader.cpp`
- Modify: `src/agv_task/include/agv_task/action_dispatcher.h`
- Modify: `src/agv_task/src/action_dispatcher.cpp`
- Modify: `src/agv_task/src/task_manager.cpp`
- Create: `src/agv_task/test/test_action_dispatcher_source.py`
- Create: `src/agv_task/test/test_wait_confirm_source.py`

- [ ] **Step 1: Write source-contract tests**

Create `src/agv_task/test/test_action_dispatcher_source.py`:

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_push_and_retract_use_pusher_id_param():
    source = read("src/agv_task/src/action_dispatcher.cpp")

    assert 'extractNumber(a.params_json, "pusher_id", 1)' in source
    assert "CMD_PUSH" in source
    assert "CMD_RETRACT" in source
    assert "param_int = pusher_id" in source


def test_move_relative_action_publishes_cmd_vel_and_stops():
    msg = read("src/agv_msgs/msg/Action.msg")
    source = read("src/agv_task/src/action_dispatcher.cpp")

    assert "TYPE_MOVE_RELATIVE" in msg
    assert "distance_m" in source
    assert "speed_mps" in source
    assert "pub_cmdvel_->publish(stop)" in source
```

Create `src/agv_task/test/test_wait_confirm_source.py`:

```python
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_wait_confirm_uses_paused_state_and_continue_service():
    action_msg = read("src/agv_msgs/msg/Action.msg")
    task_manager = read("src/agv_task/src/task_manager.cpp")
    dispatcher_h = read("src/agv_task/include/agv_task/action_dispatcher.h")
    dispatcher_cpp = read("src/agv_task/src/action_dispatcher.cpp")

    assert "TYPE_WAIT_CONFIRM" in action_msg
    assert "continue_task" in task_manager
    assert "STATE_PAUSED" in task_manager
    assert "confirmWait" in dispatcher_h
    assert "waitingForConfirm" in dispatcher_h
    assert "TYPE_WAIT_CONFIRM" in dispatcher_cpp
```

- [ ] **Step 2: Run source tests to verify failure**

Run:

```powershell
python -m pytest src/agv_task/test/test_action_dispatcher_source.py src/agv_task/test/test_wait_confirm_source.py -q
```

Expected: FAIL because action extensions are not present.

- [ ] **Step 3: Extend messages**

Update `src/agv_msgs/msg/Action.msg`:

```text
uint8 TYPE_MOVE_RELATIVE = 8
uint8 TYPE_WAIT_CONFIRM  = 9
```

Create `src/agv_msgs/srv/ContinueTask.srv`:

```text
string task_id
---
bool accepted
string detail
```

Update `src/agv_msgs/CMakeLists.txt` service list with:

```cmake
srv/ContinueTask.srv
```

- [ ] **Step 4: Extend task loader**

In `task_loader.cpp`, add mappings:

```cpp
if (s == "move_relative") return A::TYPE_MOVE_RELATIVE;
if (s == "wait_confirm") return A::TYPE_WAIT_CONFIRM;
```

- [ ] **Step 5: Extend ActionDispatcher API**

In `action_dispatcher.h`, add:

```cpp
bool waitingForConfirm() const { return waiting_confirm_; }
bool confirmWait();

private:
    bool waiting_confirm_{false};
    DoneCb wait_confirm_cb_;
```

In `cancel()`, clear `waiting_confirm_` and `wait_confirm_cb_`.

- [ ] **Step 6: Implement pusher ID, move relative, and wait confirm**

In `action_dispatcher.cpp`:

```cpp
case A::TYPE_PUSH_OUT: {
    int pusher_id = (int)extractNumber(a.params_json, "pusher_id", 1);
    sendMcu(C::CMD_PUSH, pusher_id, std::move(cb), a.timeout_ms);
    break;
}
case A::TYPE_RETRACT: {
    int pusher_id = (int)extractNumber(a.params_json, "pusher_id", 1);
    sendMcu(C::CMD_RETRACT, pusher_id, std::move(cb), a.timeout_ms);
    break;
}
case A::TYPE_MOVE_RELATIVE: {
    double distance_m = extractNumber(a.params_json, "distance_m", 0.10);
    double speed_mps = std::abs(extractNumber(a.params_json, "speed_mps", 0.05));
    if (speed_mps < 0.01) speed_mps = 0.05;
    const int ms = (int)(std::abs(distance_m) / speed_mps * 1000.0);
    geometry_msgs::msg::Twist t;
    t.linear.x = distance_m >= 0.0 ? speed_mps : -speed_mps;
    pub_cmdvel_->publish(t);
    if (action_timer_) action_timer_->cancel();
    action_timer_ = node_->create_wall_timer(
        std::chrono::milliseconds(std::max(ms, 50)),
        [this, cb]() {
            geometry_msgs::msg::Twist stop;
            pub_cmdvel_->publish(stop);
            if (cb) cb(true, "move_relative done");
        });
    break;
}
case A::TYPE_WAIT_CONFIRM:
    waiting_confirm_ = true;
    wait_confirm_cb_ = std::move(cb);
    break;
```

Add:

```cpp
bool ActionDispatcher::confirmWait() {
    if (!waiting_confirm_ || !wait_confirm_cb_) return false;
    waiting_confirm_ = false;
    auto cb = std::move(wait_confirm_cb_);
    cb(true, "confirmed");
    return true;
}
```

- [ ] **Step 7: Add continue_task service in task manager**

In `task_manager.cpp`, include `agv_msgs/srv/continue_task.hpp`, add service member, create service:

```cpp
srv_continue_ = create_service<agv_msgs::srv::ContinueTask>("continue_task",
    std::bind(&TaskManagerNode::onContinue, this, std::placeholders::_1, std::placeholders::_2));
```

In `nextAction`, after dispatching a `TYPE_WAIT_CONFIRM`, set:

```cpp
if (a.type == agv_msgs::msg::Action::TYPE_WAIT_CONFIRM) {
    state_ = TS::STATE_PAUSED;
}
```

Implement:

```cpp
void onContinue(
    const agv_msgs::srv::ContinueTask::Request::SharedPtr req,
    agv_msgs::srv::ContinueTask::Response::SharedPtr resp) {
    if (state_ != TS::STATE_PAUSED) {
        resp->accepted = false;
        resp->detail = "task is not waiting for confirmation";
        return;
    }
    if (!req->task_id.empty() && req->task_id != active_.id) {
        resp->accepted = false;
        resp->detail = "task_id mismatch";
        return;
    }
    if (!dispatcher_ || !dispatcher_->confirmWait()) {
        resp->accepted = false;
        resp->detail = "no wait-confirm action is active";
        return;
    }
    state_ = TS::STATE_RUNNING;
    resp->accepted = true;
    resp->detail = "confirmed";
}
```

- [ ] **Step 8: Run tests and commit**

Run:

```powershell
python -m pytest src/agv_task/test/test_action_dispatcher_source.py src/agv_task/test/test_wait_confirm_source.py -q
```

Expected: PASS.

Run:

```bash
colcon build --packages-select agv_msgs agv_task agv_ui
```

Expected: PASS.

Commit:

```bash
git add src/agv_msgs/msg/Action.msg src/agv_msgs/srv/ContinueTask.srv src/agv_msgs/CMakeLists.txt src/agv_task/src/task_loader.cpp src/agv_task/include/agv_task/action_dispatcher.h src/agv_task/src/action_dispatcher.cpp src/agv_task/src/task_manager.cpp src/agv_task/test/test_action_dispatcher_source.py src/agv_task/test/test_wait_confirm_source.py
git commit -m "feat: extend arrival actions"
```

---

### Task 11: Integration Build and Regression

**Files:**
- Modify as needed: files changed in Tasks 6-10 if compile errors remain.

- [ ] **Step 1: Run UI source-contract tests**

Run:

```powershell
python -m pytest src/agv_ui/test/test_maps_workflow_source.py src/agv_ui/test/test_task_ui_source.py -q
```

Expected: PASS.

- [ ] **Step 2: Run task source-contract tests**

Run:

```powershell
python -m pytest src/agv_task/test/test_action_dispatcher_source.py src/agv_task/test/test_wait_confirm_source.py -q
```

Expected: PASS.

- [ ] **Step 3: Run C++ tests in ROS environment**

Run:

```bash
colcon test --packages-select agv_ui --ctest-args -R "test_navigation_data|test_map_library|test_task_history|test_scan_overlay_projection" --output-on-failure
```

Expected: PASS.

- [ ] **Step 4: Build changed packages**

Run:

```bash
colcon build --packages-select agv_msgs agv_task agv_ui
```

Expected: PASS.

- [ ] **Step 5: Manual smoke test on robot or dev display**

Run the UI launch used by the project:

```bash
ros2 launch agv_ui ui_only.launch.py
```

Expected:

- Main screen shows 配送, 巡航, 手动, 历史, 设置.
- 手动 opens the existing manual control page.
- 设置 prompts for password and accepts only `88888888`.
- 地图编辑 shows map thumbnails from `~/agv_ws/maps/`.
- Delivery and cruise pages use the newest map's `.nav.yaml`.
- Navigation run page shows status without map or scan rendering.

- [ ] **Step 6: Commit final integration fixes**

Commit only if Step 1-5 required fixes:

```bash
git add src/agv_msgs src/agv_task src/agv_ui
git commit -m "fix: complete task ui integration"
```

---

## Self-Review Notes

Spec coverage:

- Password-protected settings: Task 7.
- Start point as nav point: Tasks 1, 2, 9.
- Thumbnail map editor and default latest map: Tasks 3 and 9.
- No file-open map loading for ordinary users: Task 9 and source contract.
- Delivery/cruise selection and start check: Tasks 2 and 8.
- Lightweight run page: Tasks 6 and 8.
- History page: Tasks 4 and 8.
- Existing ManualPage preserved: Task 7 source contract.
- Arrival action extensions: Task 10.

Execution note: Task 6 and Task 10 have a compile dependency through `ContinueTask.srv`. If executing with subagents, give Task 10 to one worker and Task 6 to another only if they coordinate on the generated service name. Inline execution can perform Task 10 before compiling Task 6.
