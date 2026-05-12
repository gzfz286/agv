"""Launch the WIT IMU driver."""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='agv_imu_wit',
            executable='wit_imu_node',
            name='wit_imu',
            output='screen',
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_imu_wit'),
                'config', 'wit_imu.yaml'])],
        ),
    ])
