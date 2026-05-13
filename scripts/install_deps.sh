#!/usr/bin/env bash
# Install build + runtime dependencies on Ubuntu 22.04 with ROS 2 Humble.
set -e
SUDO="sudo"
[ "$(id -u)" -eq 0 ] && SUDO=""

echo "[1/3] Build tools"
$SUDO apt-get update
$SUDO apt-get install -y build-essential cmake ninja-build git python3-numpy \
    python3-colcon-common-extensions \
    python3-rosdep python3-vcstool

echo "[2/3] Qt 6 + utils"
$SUDO apt-get install -y \
    qt6-base-dev qt6-base-dev-tools libqt6opengl6-dev libqt6openglwidgets6 \
    libgl1-mesa-dev libxkbcommon-dev libyaml-cpp-dev

echo "[3/3] ROS 2 dependencies (Humble assumed already installed)"
if [ ! -d /opt/ros/humble ]; then
    echo "WARN: /opt/ros/humble not found. Install ROS 2 Humble first:"
    echo "  https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html"
    exit 1
fi
$SUDO apt-get install -y \
    ros-humble-tf2 ros-humble-tf2-ros ros-humble-tf2-geometry-msgs \
    ros-humble-rmw-cyclonedds-cpp ros-humble-rviz2 \
    ros-humble-sensor-msgs ros-humble-geometry-msgs ros-humble-nav-msgs \
    ros-humble-ament-index-cpp ros-humble-std-srvs \
    ros-humble-diagnostic-msgs ros-humble-diagnostic-updater \
    ros-humble-slam-toolbox ros-humble-robot-localization \
    ros-humble-navigation2 ros-humble-nav2-bringup ros-humble-nav2-msgs \
    ros-humble-rclcpp-action

echo "[extra] ZLAC8015D RS485 + USB-RS485 helpers"
$SUDO apt-get install -y setserial usbutils

echo "[extra] Orbbec runtime deps (only needed if you'll use the real camera)"
$SUDO apt-get install -y libusb-1.0-0 libusb-1.0-0-dev libgflags-dev \
    nlohmann-json3-dev libgoogle-glog-dev \
    ros-humble-image-transport ros-humble-camera-info-manager 2>/dev/null || \
    echo "  (some Orbbec deps missing - install before using real camera)"

echo
echo "All deps installed. Source ROS 2 + build the workspace:"
echo "  source /opt/ros/humble/setup.bash"
echo "  colcon build --symlink-install"
