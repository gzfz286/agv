# agv_camera_orbbec

Wrapper / launch glue for the Orbbec depth camera (奥比中光). The actual
heavyweight driver code lives in the upstream `OrbbecSDK_ROS2` repo —
this package only adds:

- A simplified launch file (`orbbec.launch.py`) that follows the old
  project safety profile: depth + point cloud + IMU, RGB preview off.
- A camera-link static TF publisher so the depth stream lands in our
  TF tree at a known mount offset.
- A condition flag (`use_real_camera:=true|false`) used by `agv_bringup`
  to decide whether to actually start the camera.

## One-time setup on the target

The Orbbec SDK has its own dependencies (libusb, libudev rules, etc).
Run this **once** on the industrial PC after the first deploy:

```bash
cd ~/agv_ws/src
# Drop the Orbbec SDK ROS 2 packages alongside our packages
unzip -q ~/OrbbecSDK_ROS2-v2-main.zip
mv OrbbecSDK_ROS2-v2-main/orbbec_camera        ./
mv OrbbecSDK_ROS2-v2-main/orbbec_camera_msgs   ./
mv OrbbecSDK_ROS2-v2-main/orbbec_description   ./
rm -rf OrbbecSDK_ROS2-v2-main

# Install Orbbec system deps (Ubuntu 22.04 / ROS Humble)
sudo apt install -y libgflags-dev nlohmann-json3-dev \
    ros-humble-image-transport ros-humble-image-publisher \
    ros-humble-camera-info-manager ros-humble-diagnostic-updater \
    libgoogle-glog-dev libusb-1.0-0-dev

# Apply Orbbec's udev rules so the camera enumerates without sudo
cd orbbec_camera
sudo bash scripts/install_udev_rules.sh
sudo udevadm control --reload && sudo udevadm trigger

# Rebuild the workspace
cd ~/agv_ws
colcon build --symlink-install --packages-select orbbec_camera_msgs orbbec_camera orbbec_description agv_camera_orbbec
```

After that, plug in the camera and run:

```bash
ros2 launch agv_camera_orbbec orbbec.launch.py
ros2 topic list | grep camera   # verify /camera/depth/image_raw etc.
```

## Depth avoidance mode in the second-version stack

This package only starts the camera stream. Near-field avoidance is handled by
`agv_nav/depth_nav_avoidance_node`, which sits in the velocity chain:

```text
Nav2 controller -> /cmd_vel_nav -> depth_nav_avoidance_node
  -> /cmd_vel_depth_avoid -> velocity_smoother -> /cmd_vel
```

Depth point clouds are connected to Nav2 `local_costmap` as a near-field
obstacle source. `global_costmap` stays laser/map based so transient camera
noise does not reshape the global route. If depth frames go stale, the velocity
guard passes navigation velocity through so the existing laser navigation
behavior is preserved.

## Topics published (typical Orbbec setup)

- `/camera/color/image_raw`           - RGB image
- `/camera/color/camera_info`
- `/camera/depth/image_raw`           - depth (16-bit mm)
- `/camera/depth/camera_info`
- `/camera/depth/points`              - PointCloud2 (xyz + rgb if d2c on)

## Mount frame

Make sure your `agv_description` (or some static_transform_publisher in
bringup) puts `camera_link` at the correct offset relative to `base_link`:
typically a few cm forward, ~10-30 cm up, pointed slightly down.
