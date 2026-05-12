"""Launch the AMKN8638 MCU bridge node."""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='agv_mcu_bridge',
            executable='mcu_bridge_node',
            name='mcu_bridge',
            output='screen',
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_mcu_bridge'),
                'config', 'mcu_bridge.yaml'])],
        ),
    ])
