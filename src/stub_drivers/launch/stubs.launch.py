"""Bring up all stub drivers (no real hardware)."""
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(package='stub_drivers', executable='stub_lidar', name='stub_lidar', output='screen'),
        Node(package='stub_drivers', executable='stub_imu',   name='stub_imu',   output='screen'),
        Node(package='stub_drivers', executable='stub_wheel', name='stub_wheel', output='screen'),
        Node(package='stub_drivers', executable='stub_mcu',   name='stub_mcu',   output='screen'),
    ])
