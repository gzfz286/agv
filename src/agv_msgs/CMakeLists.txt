cmake_minimum_required(VERSION 3.16)
project(agv_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(builtin_interfaces REQUIRED)

set(msg_files
    msg/Action.msg
    msg/Waypoint.msg
    msg/Task.msg
    msg/TaskStatus.msg
    msg/RobotMode.msg
    msg/BatteryState.msg
    msg/SafetyState.msg
    msg/TofSafetyState.msg
    msg/DensoCabinState.msg
    msg/McuCommand.msg
    msg/McuResponse.msg
)

set(srv_files
    srv/StartTask.srv
    srv/CancelTask.srv
    srv/SaveMap.srv
    srv/LoadMap.srv
    srv/ListTasks.srv
    srv/ContinueTask.srv
    srv/SetNavSpeed.srv
    srv/PlanRoute.srv
    srv/McuRpc.srv
    srv/SetDockAlignmentMode.srv
    srv/SetDepthObstacleMode.srv
)

rosidl_generate_interfaces(${PROJECT_NAME}
    ${msg_files}
    ${srv_files}
    DEPENDENCIES
        geometry_msgs
        std_msgs
        builtin_interfaces
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
