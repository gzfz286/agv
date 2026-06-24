from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params_file = LaunchConfiguration('params_file')
    tof_port = LaunchConfiguration('tof_port')
    tof_collision_enabled = LaunchConfiguration('tof_collision_enabled')

    default_params_file = PathJoinSubstitution([
        FindPackageShare('agv_tof_hllas'),
        'config',
        'hllas_tof.yaml',
    ])

    return LaunchDescription([
        DeclareLaunchArgument('params_file', default_value=default_params_file),
        DeclareLaunchArgument('tof_port', default_value='/dev/agv_tof'),
        DeclareLaunchArgument('tof_collision_enabled', default_value='true'),
        Node(
            package='agv_tof_hllas',
            executable='tof_modbus_node',
            name='hllas_tof_modbus_node',
            output='screen',
            parameters=[
                params_file,
                {
                    'port': tof_port,
                    'tof_collision_enabled': ParameterValue(
                        tof_collision_enabled, value_type=bool),
                },
            ],
        ),
    ])
