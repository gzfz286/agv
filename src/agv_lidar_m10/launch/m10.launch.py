"""Launch the LSLIDAR M10 driver."""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='agv_lidar_m10',
            executable='m10_lidar_node',
            name='m10_lidar',
            output='screen',
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_lidar_m10'),
                'config', 'm10_lidar.yaml'])],
        ),
    ])
