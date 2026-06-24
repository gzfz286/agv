#!/usr/bin/env bash
set -eo pipefail

export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-/home/ok/.Xauthority}"
export QT_QPA_PLATFORM=xcb

source /opt/ros/humble/setup.bash
source /home/ok/agv_ws/install/setup.bash

mkdir -p /home/ok/agv_ws/logs
cd /home/ok/agv_ws

autoload_active_map() {
  local marker="/home/ok/agv_ws/maps/.active_static_map"
  local log_file="/home/ok/agv_ws/logs/autoload_active_map.log"
  {
    echo "[$(date '+%F %T')] waiting for active map and /load_map"
    for _ in $(seq 1 90); do
      if [ -s "$marker" ]; then
        local map_path
        map_path="$(tr -d '\r\n' < "$marker")"
        if [ -n "$map_path" ]; then
          echo "[$(date '+%F %T')] loading active map: $map_path"
          if timeout 120s ros2 service call /load_map agv_msgs/srv/LoadMap "{path: '$map_path', force_reload: false}"; then
            echo "[$(date '+%F %T')] active map load request finished"
            for _ in $(seq 1 12); do
              if timeout 8s ros2 run tf2_ros tf2_echo map base_link -r 1 2>&1 |
                grep -q "At time"; then
                echo "[$(date '+%F %T')] active map TF ready"
                return
              fi
              sleep 1
            done
            echo "[$(date '+%F %T')] active map TF not ready after load request"
            return
          else
            echo "[$(date '+%F %T')] active map load request failed"
          fi
        fi
      fi
      sleep 1
    done
    echo "[$(date '+%F %T')] active map autoload timed out"
  } >> "$log_file" 2>&1
}

autoload_active_map &

exec ros2 launch agv_bringup agv_full.launch.py \
  use_real_hw:=false \
  use_real_wheel:=true \
  use_real_lidar:=true \
  use_real_tof:=true \
  use_real_imu:=true \
  use_real_mcu:=false \
  use_real_camera:=false \
  headless:=false \
  realtime_priority:=false \
  depth_obstacle_mode:=saved \
  depth_avoidance_enabled:=true \
  tof_safety_enabled:=true \
  tof_fail_closed_on_stale:=true \
  safety_fail_closed_on_safety_stale:=false \
  safety_fail_closed_on_health_stale:=false
