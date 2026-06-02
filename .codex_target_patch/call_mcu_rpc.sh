#!/usr/bin/env bash
set -e
cd ~/agv_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_LOCALHOST_ONLY=1
timeout 12s ros2 service call /mcu_rpc agv_msgs/srv/McuRpc "{request_json: '{\"cmd\":\"rpc\",\"device\":\"config\",\"op\":\"get_meta\"}'}"
