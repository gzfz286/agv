"""Nav2 orchestrator launch — always-on supervisor.

Does NOT start the actual Nav2 stack at launch; that happens on
/start_navigation.
"""
from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


NAV_SUPERVISOR_PRIORITY_PREFIX = 'nice -n -5'
NAV_DIAGNOSTICS_LOW_PRIORITY_PREFIX = 'nice -n 10'
HARDWARE_HEALTH_LOW_PRIORITY_PREFIX = 'nice -n 10'


def generate_launch_description():
    diagnostics_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'nav_diagnostics.yaml',
    ])
    hardware_health_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'hardware_health.yaml',
    ])
    phone_remote_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'phone_remote.yaml',
    ])
    dock_alignment_mode_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'dock_alignment_mode.yaml',
    ])
    visual_docking_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'visual_docking.yaml',
    ])
    semantic_map_file = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'semantic_map.yaml',
    ])

    return LaunchDescription([
        Node(
            package='agv_nav',
            executable='nav_orchestrator_node',
            name='nav_orchestrator',
            output='screen',
            prefix=NAV_SUPERVISOR_PRIORITY_PREFIX,
        ),
        Node(
            package='agv_nav',
            executable='nav_diagnostics_node',
            name='nav_diagnostics',
            output='screen',
            prefix=NAV_DIAGNOSTICS_LOW_PRIORITY_PREFIX,
            parameters=[diagnostics_params],
        ),
        Node(
            package='agv_nav',
            executable='hardware_health_node',
            name='hardware_health',
            output='screen',
            prefix=HARDWARE_HEALTH_LOW_PRIORITY_PREFIX,
            parameters=[hardware_health_params],
        ),
        Node(
            package='agv_nav',
            executable='route_manager_node',
            name='route_manager',
            output='screen',
            parameters=[{'semantic_map_file': semantic_map_file}],
        ),
        Node(
            package='agv_nav',
            executable='nav_speed_tuner_node',
            name='nav_speed_tuner',
            output='screen',
        ),
        Node(
            package='agv_nav',
            executable='phone_remote_node',
            name='phone_remote_node',
            output='screen',
            parameters=[phone_remote_params],
        ),
        Node(
            package='agv_nav',
            executable='dock_alignment_mode_node',
            name='dock_alignment_mode_node',
            output='screen',
            parameters=[dock_alignment_mode_params],
        ),
        Node(
            package='agv_nav',
            executable='visual_docking_node',
            name='visual_docking_node',
            output='screen',
            parameters=[visual_docking_params],
        ),
    ])
