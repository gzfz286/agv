"""Chassis-only commissioning launch for the real-estate AGV target.

This keeps the real wheel, dual lidar, and IMU stack online while leaving the
real cabin MCU, depth camera, TOF guard, and stale-safety fail-closed behavior
out of the Nav2 test path. Use this for map building and base navigation
commissioning before re-enabling the full project safety chain.
"""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_bringup'), 'launch', 'agv_full.launch.py'])),
            launch_arguments={
                'use_real_wheel': 'true',
                'use_real_lidar': 'true',
                'use_real_imu': 'true',
                'use_real_mcu': 'false',
                'use_real_camera': 'false',
                'headless': 'true',
                'realtime_priority': 'false',
                'hardware_health_params_file': PathJoinSubstitution([
                    FindPackageShare('agv_nav'),
                    'config',
                    'hardware_health_chassis_test.yaml',
                ]),
                'depth_avoidance_enabled': 'false',
                'tof_safety_enabled': 'false',
                'tof_fail_closed_on_stale': 'false',
                'safety_fail_closed_on_safety_stale': 'false',
                'safety_fail_closed_on_health_stale': 'false',
            }.items(),
        ),
    ])
