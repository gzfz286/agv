#!/usr/bin/env bash
set -e

cd "$HOME/agv_ws"
rm -f agv_nav_depth_test.log
source /opt/ros/humble/setup.bash
source install/setup.bash

export DISPLAY="${DISPLAY:-:0}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"

setsid ros2 launch agv_bringup agv_full.launch.py \
  use_real_wheel:=true \
  use_real_lidar:=true \
  use_real_imu:=true \
  use_real_camera:=true \
  use_real_mcu:=false \
  depth_obstacle_mode:=saved \
  depth_avoidance_enabled:=true \
  tof_safety_enabled:=false \
  tof_fail_closed_on_stale:=false \
  safety_fail_closed_on_safety_stale:=false \
  safety_fail_closed_on_health_stale:=false \
  realtime_priority:=false \
  headless:=false \
  > agv_nav_depth_test.log 2>&1 < /dev/null &

echo "$!" > agv_nav_depth_test.pid
echo "STARTED_PID=$(cat agv_nav_depth_test.pid)"
