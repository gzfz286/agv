"""Launch the ZLAC8015D wheel driver.

Loads parameters from this package's config/zlac_wheel.yaml. To override
specific values without editing the file, pass --ros-args -p key:=value
through your top-level launch.
"""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='agv_wheel_zlac8015',
            executable='zlac_wheel_node',
            name='zlac_wheel',
            output='screen',
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_wheel_zlac8015'),
                'config', 'zlac_wheel.yaml'])],
        ),
    ])
