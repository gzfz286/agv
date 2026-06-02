"""Nav2 launch wrapper with depth-aware local navigation.

Depth points feed the local costmap for near-field planning, while the depth
velocity guard remains between controller output and velocity_smoother.
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterFile
from nav2_common.launch import RewrittenYaml


NAV_CONTROL_PRIORITY_PREFIX = 'chrt -r 40 nice -n -10'
NAV_PLANNING_PRIORITY_PREFIX = 'nice -n -5'


def generate_launch_description():
    namespace = LaunchConfiguration('namespace')
    use_sim_time = LaunchConfiguration('use_sim_time')
    autostart = LaunchConfiguration('autostart')
    params_file = LaunchConfiguration('params_file')
    keepout_mask_yaml = LaunchConfiguration('keepout_mask_yaml')
    speed_mask_yaml = LaunchConfiguration('speed_mask_yaml')
    use_respawn = LaunchConfiguration('use_respawn')
    log_level = LaunchConfiguration('log_level')

    lifecycle_nodes = [
        'keepout_filter_mask_server',
        'speed_filter_mask_server',
        'keepout_costmap_filter_info_server',
        'speed_costmap_filter_info_server',
        'velocity_smoother',
        'controller_server',
        'smoother_server',
        'planner_server',
        'behavior_server',
        'bt_navigator',
        'waypoint_follower',
    ]
    remappings = [('/tf', 'tf'), ('/tf_static', 'tf_static')]
    configured_params = ParameterFile(
        RewrittenYaml(
            source_file=params_file,
            root_key=namespace,
            param_rewrites={'use_sim_time': use_sim_time, 'autostart': autostart},
            convert_types=True,
        ),
        allow_substs=True,
    )

    return LaunchDescription([
        SetEnvironmentVariable('RCUTILS_LOGGING_BUFFERED_STREAM', '1'),
        DeclareLaunchArgument('namespace', default_value=''),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument(
            'params_file',
            default_value=os.path.join(
                os.path.dirname(__file__),
                '..',
                'config',
                'nav2_params.yaml',
            ),
        ),
        DeclareLaunchArgument('autostart', default_value='true'),
        DeclareLaunchArgument('use_respawn', default_value='False'),
        DeclareLaunchArgument('log_level', default_value='info'),
        DeclareLaunchArgument('keepout_mask_yaml', default_value=''),
        DeclareLaunchArgument('speed_mask_yaml', default_value=''),

        Node(
            package='nav2_map_server',
            executable='map_server',
            name='keepout_filter_mask_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[{
                'yaml_filename': keepout_mask_yaml,
                'topic_name': 'keepout_filter_mask',
                'frame_id': 'map',
            }],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_map_server',
            executable='map_server',
            name='speed_filter_mask_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[{
                'yaml_filename': speed_mask_yaml,
                'topic_name': 'speed_filter_mask',
                'frame_id': 'map',
            }],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_map_server',
            executable='costmap_filter_info_server',
            name='keepout_costmap_filter_info_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[{
                'type': 0,
                'filter_info_topic': 'keepout_costmap_filter_info',
                'mask_topic': 'keepout_filter_mask',
                'base': 0.0,
                'multiplier': 1.0,
            }],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_map_server',
            executable='costmap_filter_info_server',
            name='speed_costmap_filter_info_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[{
                'type': 2,
                'filter_info_topic': 'speed_costmap_filter_info',
                'mask_topic': 'speed_filter_mask',
                'base': 0.0,
                'multiplier': 0.01,
            }],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),

        Node(
            package='agv_nav',
            executable='depth_nav_avoidance_node',
            name='depth_nav_avoidance_node',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=True,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_depth_avoid')],
        ),
        Node(
            package='agv_nav',
            executable='tof_safety_guard_node',
            name='tof_safety_guard_node',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=True,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_motion_policy')],
        ),
        Node(
            package='agv_nav',
            executable='motion_policy_node',
            name='motion_policy_node',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=True,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_depth_avoid')],
        ),
        Node(
            package='agv_nav',
            executable='safety_velocity_arbiter_node',
            name='safety_velocity_arbiter_node',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=True,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_tof_guard')],
        ),
        Node(
            package='nav2_controller',
            executable='controller_server',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_nav')],
        ),
        Node(
            package='nav2_smoother',
            executable='smoother_server',
            name='smoother_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_planner',
            executable='planner_server',
            name='planner_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_behaviors',
            executable='behavior_server',
            name='behavior_server',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings + [('cmd_vel', 'cmd_vel_nav')],
        ),
        Node(
            package='nav2_bt_navigator',
            executable='bt_navigator',
            name='bt_navigator',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_waypoint_follower',
            executable='waypoint_follower',
            name='waypoint_follower',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings,
        ),
        Node(
            package='nav2_velocity_smoother',
            executable='velocity_smoother',
            name='velocity_smoother',
            output='screen',
            prefix=NAV_CONTROL_PRIORITY_PREFIX,
            respawn=use_respawn,
            respawn_delay=2.0,
            parameters=[configured_params],
            arguments=['--ros-args', '--log-level', log_level],
            remappings=remappings
            + [('cmd_vel', 'cmd_vel_safe'), ('cmd_vel_smoothed', 'cmd_vel')],
        ),
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='lifecycle_manager_navigation',
            output='screen',
            prefix=NAV_PLANNING_PRIORITY_PREFIX,
            arguments=['--ros-args', '--log-level', log_level],
            parameters=[
                {'use_sim_time': use_sim_time},
                {'autostart': autostart},
                {'node_names': lifecycle_nodes},
            ],
        ),
    ])
