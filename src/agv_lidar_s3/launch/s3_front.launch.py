"""Launch only the front Slamtec RPLIDAR S3 (debugging / single-lidar mode)."""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    front_yaml = PathJoinSubstitution([
        FindPackageShare('agv_lidar_s3'), 'config', 's3_front.yaml'])

    return LaunchDescription([
        Node(
            package='rplidar_ros', executable='rplidar_node',
            name='rplidar_front',
            output='screen',
            parameters=[front_yaml],
        ),
    ])
