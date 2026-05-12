# agv_lidar_m10

Wrapper package for the LSLIDAR M10 (Leishen 雷神 X 系列) ROS 2 driver.

## Status

**⚠️ 已弃用** — 整车已切到双 Slamtec S3 方案，详见
[`../agv_lidar_s3/README.md`](../agv_lidar_s3/README.md)。
`agv_bringup` 不再 include 本包；代码保留作为单雷达回退选项（手动 launch
`m10.launch.py` 仍可工作，前提是 `/dev/agv_lidar` udev 别名还在）。

## To complete this package

1. Get the **complete** Leishen LSLIDAR_X ROS 2 SDK (it should be ~ 1-2 MB
   uncompressed and contain all `src/`, `include/`, `params/`, `rviz/`,
   `msg/` directories). Sources to try:
   - Vendor's official Github / Gitee repo
   - The vendor's website download center
   - The vendor's tech support email (most likely path)

2. Drop the two source packages into the workspace:
   ```
   cp -r LSLIDAR_X_ROS2/src/lslidar_driver  ~/agv_ws/src/
   cp -r LSLIDAR_X_ROS2/src/lslidar_msgs    ~/agv_ws/src/
   ```

3. Apply the udev rule so the M10 enumerates with a stable name:
   ```
   sudo cp LSLIDAR_X_ROS2/src/wheeltec_udev.sh /usr/local/bin/
   sudo bash /usr/local/bin/wheeltec_udev.sh
   ```
   Confirm with: `ls -l /dev/wheeltec_lidar` (or the symlink used by the
   stock launch file).

4. Update `m10.launch.py` (this file) to include the real driver:
   ```python
   from launch.actions import IncludeLaunchDescription
   from launch.launch_description_sources import PythonLaunchDescriptionSource
   from launch.substitutions import PathJoinSubstitution
   from launch_ros.substitutions import FindPackageShare

   IncludeLaunchDescription(
       PythonLaunchDescriptionSource(PathJoinSubstitution([
           FindPackageShare('lslidar_driver'), 'launch', 'lsm10_uart_launch.py'
       ]))
   )
   ```

5. The driver publishes `/scan` (`sensor_msgs/LaserScan`) directly — the
   rest of the AGV stack already subscribes to `/scan`, so no remapping is
   needed.

## Notes

- M10 is a serial-port lidar; M10P / M10-net is Ethernet. Pick the right
  launch file (`lsm10_uart_launch.py` vs `lsm10_net_launch.py`).
- The default frame_id is `laser`. Make sure that frame is part of your TF
  tree — typically there's a static transform `base_link -> laser` at the
  lidar's mounting offset.
- Long-term plan: replace M10 with Slamtec S3 (dual-lidar setup). When that
  happens, this package will be retired in favor of `agv_lidar_s3`.
