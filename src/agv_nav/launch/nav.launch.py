"""Nav2 orchestrator launch — always-on supervisor.

Does NOT start the actual Nav2 stack at launch; that happens on
/start_navigation.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


NAV_SUPERVISOR_PRIORITY_PREFIX = 'nice -n -5'
NAV_DIAGNOSTICS_LOW_PRIORITY_PREFIX = 'nice -n 10'
HARDWARE_HEALTH_LOW_PRIORITY_PREFIX = 'nice -n 10'


def generate_launch_description():
    nav2_params_file = LaunchConfiguration('nav2_params_file')
    depth_obstacle_mode = LaunchConfiguration('depth_obstacle_mode')
    nav2_camera_costmap_params_file = LaunchConfiguration(
        'nav2_camera_costmap_params_file')
    hardware_health_params = LaunchConfiguration('hardware_health_params_file')
    realtime_priority = LaunchConfiguration('realtime_priority')
    depth_avoidance_enabled = LaunchConfiguration('depth_avoidance_enabled')
    tof_safety_enabled = LaunchConfiguration('tof_safety_enabled')
    tof_fail_closed_on_stale = LaunchConfiguration('tof_fail_closed_on_stale')
    safety_fail_closed_on_safety_stale = LaunchConfiguration(
        'safety_fail_closed_on_safety_stale')
    safety_fail_closed_on_health_stale = LaunchConfiguration(
        'safety_fail_closed_on_health_stale')

    default_nav2_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'nav2_params.yaml',
    ])
    default_nav2_camera_costmap_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'nav2_params_camera_costmap.yaml',
    ])
    diagnostics_params = PathJoinSubstitution([
        FindPackageShare('agv_nav'),
        'config',
        'nav_diagnostics.yaml',
    ])
    default_hardware_health_params = PathJoinSubstitution([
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
        DeclareLaunchArgument('nav2_params_file', default_value=default_nav2_params),
        DeclareLaunchArgument('depth_obstacle_mode', default_value='saved'),
        DeclareLaunchArgument(
            'nav2_camera_costmap_params_file',
            default_value=default_nav2_camera_costmap_params,
        ),
        DeclareLaunchArgument(
            'hardware_health_params_file',
            default_value=default_hardware_health_params,
        ),
        DeclareLaunchArgument('realtime_priority', default_value='true'),
        DeclareLaunchArgument('depth_avoidance_enabled', default_value='true'),
        DeclareLaunchArgument('tof_safety_enabled', default_value='true'),
        DeclareLaunchArgument('tof_fail_closed_on_stale', default_value='true'),
        DeclareLaunchArgument(
            'safety_fail_closed_on_safety_stale',
            default_value='true',
        ),
        DeclareLaunchArgument(
            'safety_fail_closed_on_health_stale',
            default_value='true',
        ),
        Node(
            package='agv_nav',
            executable='nav_orchestrator_node',
            name='nav_orchestrator',
            output='screen',
            prefix=NAV_SUPERVISOR_PRIORITY_PREFIX,
            parameters=[{
                'nav2_params_file': nav2_params_file,
                'depth_obstacle_mode': depth_obstacle_mode,
                'nav2_camera_costmap_params_file': nav2_camera_costmap_params_file,
                'realtime_priority': ParameterValue(
                    realtime_priority, value_type=bool),
                'depth_avoidance_enabled': ParameterValue(
                    depth_avoidance_enabled, value_type=bool),
                'tof_safety_enabled': ParameterValue(
                    tof_safety_enabled, value_type=bool),
                'tof_fail_closed_on_stale': ParameterValue(
                    tof_fail_closed_on_stale, value_type=bool),
                'safety_fail_closed_on_safety_stale': ParameterValue(
                    safety_fail_closed_on_safety_stale, value_type=bool),
                'safety_fail_closed_on_health_stale': ParameterValue(
                    safety_fail_closed_on_health_stale, value_type=bool),
            }],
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
