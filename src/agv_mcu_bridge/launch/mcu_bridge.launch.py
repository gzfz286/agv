"""Launch the AMKN8638 MCU bridge node."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


MCU_PRIORITY_PREFIX = 'chrt -r 35 nice -n -8'
# prefix=MCU_PRIORITY_PREFIX when realtime_priority=true.


def generate_launch_description():
    realtime_priority = LaunchConfiguration('realtime_priority')
    tof_collision_enabled = LaunchConfiguration('tof_collision_enabled')
    tof_collision_enabled_param = ParameterValue(
        tof_collision_enabled, value_type=bool)
    mcu_prefix = PythonExpression([
        "'", MCU_PRIORITY_PREFIX, "' if '", realtime_priority, "' == 'true' else ''"
    ])

    return LaunchDescription([
        DeclareLaunchArgument('realtime_priority', default_value='true'),
        DeclareLaunchArgument('tof_collision_enabled', default_value='true'),
        Node(
            package='agv_mcu_bridge',
            executable='mcu_bridge_node',
            name='mcu_bridge',
            output='screen',
            prefix=mcu_prefix,
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_mcu_bridge'),
                'config', 'mcu_bridge.yaml']),
                {'tof_collision_enabled': tof_collision_enabled_param}],
        ),
    ])
