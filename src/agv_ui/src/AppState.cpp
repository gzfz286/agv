#include "agv_ui/AppState.h"

namespace agv::ui {

AppState& AppState::instance() {
    static AppState s;
    return s;
}

#define LOCK std::lock_guard<std::mutex> lk(mu_)

agv_msgs::msg::BatteryState AppState::battery() const  { LOCK; return battery_; }
agv_msgs::msg::SafetyState  AppState::safety()  const  { LOCK; return safety_; }
agv_msgs::msg::RobotMode    AppState::mode()    const  { LOCK; return mode_; }
agv_msgs::msg::TaskStatus   AppState::taskStatus() const { LOCK; return task_status_; }
geometry_msgs::msg::Pose2D  AppState::pose()    const  { LOCK; return pose_; }
sensor_msgs::msg::LaserScan AppState::lastScan() const { LOCK; return scan_; }
nav_msgs::msg::OccupancyGrid AppState::lastMap()  const { LOCK; return map_; }
std::vector<agv_msgs::msg::Task> AppState::tasks() const { LOCK; return tasks_; }
std::optional<MapLibraryEntry> AppState::currentMapEntry() const {
    LOCK;
    return current_map_entry_;
}
std::optional<MapNavigationData> AppState::currentNavigationData() const {
    LOCK;
    return current_navigation_data_;
}
bool    AppState::lightRunMode() const { LOCK; return light_run_mode_; }
bool    AppState::rosConnected() const { LOCK; return ros_connected_; }
QString AppState::rosNamespace() const { LOCK; return ros_namespace_; }

void AppState::setBattery(const agv_msgs::msg::BatteryState& v) {
    { LOCK; battery_ = v; } emit changed();
}
void AppState::setSafety(const agv_msgs::msg::SafetyState& v) {
    { LOCK; safety_ = v; } emit changed();
}
void AppState::setMode(const agv_msgs::msg::RobotMode& v) {
    { LOCK; mode_ = v; } emit changed();
}
void AppState::setTaskStatus(const agv_msgs::msg::TaskStatus& v) {
    { LOCK; task_status_ = v; } emit changed();
}
void AppState::setPose(const geometry_msgs::msg::Pose2D& v) {
    { LOCK; pose_ = v; } emit changed();
}
void AppState::setScan(const sensor_msgs::msg::LaserScan& v) {
    { LOCK; scan_ = v; } emit scanUpdated();
}
void AppState::setMap(const nav_msgs::msg::OccupancyGrid& v) {
    { LOCK; map_ = v; } emit mapUpdated();
}
void AppState::clearMap() {
    { LOCK; map_ = nav_msgs::msg::OccupancyGrid{}; } emit mapUpdated();
}
void AppState::setTasks(const std::vector<agv_msgs::msg::Task>& t) {
    { LOCK; tasks_ = t; } emit taskListUpdated();
}
void AppState::setCurrentMap(const MapLibraryEntry& entry, const MapNavigationData& data) {
    {
        LOCK;
        current_map_entry_ = entry;
        current_navigation_data_ = data;
    }
    emit navigationMapChanged();
    emit changed();
}
void AppState::clearCurrentMap() {
    {
        LOCK;
        current_map_entry_.reset();
        current_navigation_data_.reset();
    }
    emit navigationMapChanged();
    emit changed();
}
void AppState::setLightRunMode(bool enabled) {
    {
        LOCK;
        if (light_run_mode_ == enabled) return;
        light_run_mode_ = enabled;
    }
    emit lightRunModeChanged(enabled);
    emit changed();
}
void AppState::setRosConnected(bool c) {
    { LOCK; ros_connected_ = c; } emit rosLinkChanged(c);
}

#undef LOCK

} // namespace agv::ui
