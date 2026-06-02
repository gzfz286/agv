#pragma once

#include <QObject>
#include <mutex>
#include <optional>
#include <vector>

#include "agv_ui/MapLibrary.h"
#include "agv_ui/NavigationData.h"
#include "agv_msgs/msg/battery_state.hpp"
#include "agv_msgs/msg/safety_state.hpp"
#include "agv_msgs/msg/robot_mode.hpp"
#include "agv_msgs/msg/task_status.hpp"
#include "agv_msgs/msg/task.hpp"
#include "geometry_msgs/msg/pose2_d.hpp"
#include "nav_msgs/msg/occupancy_grid.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace agv::ui {

// Snapshot of latest data from ROS topics. Updated by RosBridge (background
// thread, marshalled to GUI thread via Qt queued signals), read by widgets.
class AppState : public QObject {
    Q_OBJECT
public:
    static AppState& instance();

    // Snapshots (return by value — caller doesn't hold a lock)
    agv_msgs::msg::BatteryState battery() const;
    agv_msgs::msg::SafetyState  safety()  const;
    agv_msgs::msg::RobotMode    mode()    const;
    agv_msgs::msg::TaskStatus   taskStatus() const;
    geometry_msgs::msg::Pose2D  pose()    const;
    sensor_msgs::msg::LaserScan lastScan() const;
    nav_msgs::msg::OccupancyGrid lastMap() const;
    std::vector<agv_msgs::msg::Task> tasks() const;
    std::optional<MapLibraryEntry> currentMapEntry() const;
    std::optional<MapNavigationData> currentNavigationData() const;
    bool        lightRunMode() const;
    bool        rosConnected() const;
    QString     rosNamespace() const;

    // Updaters (called by RosBridge on GUI thread)
    void setBattery(const agv_msgs::msg::BatteryState& v);
    void setSafety (const agv_msgs::msg::SafetyState&  v);
    void setMode   (const agv_msgs::msg::RobotMode&    v);
    void setTaskStatus(const agv_msgs::msg::TaskStatus& v);
    void setPose   (const geometry_msgs::msg::Pose2D& v);
    void setScan   (const sensor_msgs::msg::LaserScan& v);
    void setMap    (const nav_msgs::msg::OccupancyGrid& v);
    void clearMap();
    void setTasks  (const std::vector<agv_msgs::msg::Task>& t);
    void setCurrentMap(const MapLibraryEntry& entry, const MapNavigationData& data);
    void clearCurrentMap();
    void setLightRunMode(bool enabled);
    void setRosConnected(bool c);

signals:
    void changed();         // any field updated
    void scanUpdated();     // scan data new
    void mapUpdated();      // occupancy grid received (slam_toolbox)
    void taskListUpdated(); // task list refreshed
    void navigationMapChanged();
    void lightRunModeChanged(bool enabled);
    void rosLinkChanged(bool connected);

private:
    AppState() = default;
    mutable std::mutex mu_;

    agv_msgs::msg::BatteryState battery_;
    agv_msgs::msg::SafetyState  safety_;
    agv_msgs::msg::RobotMode    mode_;
    agv_msgs::msg::TaskStatus   task_status_;
    geometry_msgs::msg::Pose2D  pose_;
    sensor_msgs::msg::LaserScan scan_;
    nav_msgs::msg::OccupancyGrid map_;
    std::vector<agv_msgs::msg::Task> tasks_;
    std::optional<MapLibraryEntry> current_map_entry_;
    std::optional<MapNavigationData> current_navigation_data_;
    bool light_run_mode_{false};
    bool ros_connected_{false};
    QString ros_namespace_{"/"};

    Q_DISABLE_COPY(AppState)
};

} // namespace agv::ui
