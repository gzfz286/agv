#!/usr/bin/env bash
set -eo pipefail

export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-/home/ok/.Xauthority}"
export QT_QPA_PLATFORM=xcb

source /opt/ros/humble/setup.bash
source /home/ok/agv_ws/install/setup.bash

mkdir -p /home/ok/agv_ws/config /home/ok/agv_ws/logs
if ! grep -qxE 'off|simple|costmap' /home/ok/agv_ws/config/depth_obstacle_mode.txt 2>/dev/null; then
  printf 'simple\n' > /home/ok/agv_ws/config/depth_obstacle_mode.txt
fi

pkill -TERM -f 'ros2 topic pub --once /cmd_vel' || true
timeout 3s ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{}' >/tmp/agv_zero_twist.log 2>&1 || true
timeout 5s ros2 service call /stop_navigation std_srvs/srv/Trigger '{}' >/tmp/agv_stop_nav.log 2>&1 || true
timeout 5s ros2 service call /wheel_set_enable std_srvs/srv/SetBool '{data: false}' >/tmp/agv_wheel_disable.log 2>&1 || true

patterns=(
  'ros2 launch agv_bringup agv_full.launch.py'
  'agv_ui_node'
  'nav_orchestrator_node'
  'slam_orchestrator_node'
  'stub_imu'
  'stub_mcu'
  'stub_wheel'
  'stub_lidar'
  'zlac_wheel_node'
  'rplidar_node'
  'scan_merger_node'
  'wit_imu_node'
  'mcu_bridge_node'
  'component_container'
  'orbbec'
  'slam_toolbox'
  'ros2 launch agv_nav navigation_with_depth_avoidance.launch.py'
  'nav2_map_server/map_server'
  'nav2_map_server/costmap_filter_info_server'
  'nav2_controller/controller_server'
  'nav2_planner/planner_server'
  'nav2_behaviors/behavior_server'
  'nav2_bt_navigator/bt_navigator'
  'nav2_waypoint_follower/waypoint_follower'
  'nav2_velocity_smoother/velocity_smoother'
  'nav2_lifecycle_manager/lifecycle_manager'
  'nav2_smoother/smoother_server'
  'depth_nav_avoidance_node'
  'tof_safety_guard_node'
  'tof_modbus_node'
  'motion_policy_node'
  'safety_velocity_arbiter_node'
  'phone_remote_node'
  'api_node'
  'task_manager'
  'nav_diagnostics_node'
  'route_manager_node'
  'nav_speed_tuner_node'
  'dock_alignment_mode_node'
  'visual_docking_node'
  'hardware_health_node'
  'static_transform_publisher'
  'ekf_node'
)

for signal in TERM KILL; do
  for pattern in "${patterns[@]}"; do
    pids=$(pgrep -f "$pattern" || true)
    if [ -n "$pids" ]; then
      kill "-$signal" $pids 2>/dev/null || true
    fi
  done
  sleep 3
done

ros2 daemon stop >/tmp/agv_ros_daemon_stop.log 2>&1 || true
rm -f /dev/shm/fastrtps_* 2>/dev/null || true

setsid nohup /home/ok/agv_ws/scripts/start_agv_full_saved_mode.sh \
  > /home/ok/agv_ws/logs/full_stack_saved_mode.log 2>&1 < /dev/null &
echo $! > /tmp/agv_full_stack.pid
