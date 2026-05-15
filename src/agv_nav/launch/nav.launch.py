"""Nav2 orchestrator launch — always-on supervisor.

Does NOT start the actual Nav2 stack at launch; that happens on
/start_navigation.
"""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    diagnostics_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'nav_diagnostics.yaml',
    ])

    return LaunchDescription([
        Node(
            package='agv_nav',
            executable='nav_orchestrator_node',
            name='nav_orchestrator',
            output='screen',
        ),
        Node(
            package='agv_nav',
            executable='nav_diagnostics_node',
            name='nav_diagnostics',
            output='screen',
            parameters=[diagnostics_params],
        ),
        Node(
            package='agv_nav',
            executable='nav_speed_tuner_node',
            name='nav_speed_tuner',
            output='screen',
        ),
    ])
