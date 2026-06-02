"""Launch the ZLAC8015D wheel driver.

Loads parameters from this package's config/zlac_wheel.yaml. To override
specific values without editing the file, pass --ros-args -p key:=value
through your top-level launch.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


WHEEL_PRIORITY_PREFIX = 'chrt -r 40 nice -n -10'
# prefix=WHEEL_PRIORITY_PREFIX when realtime_priority=true.


def generate_launch_description():
    realtime_priority = LaunchConfiguration('realtime_priority')
    wheel_prefix = PythonExpression([
        "'", WHEEL_PRIORITY_PREFIX, "' if '", realtime_priority, "' == 'true' else ''"
    ])
    return LaunchDescription([
        DeclareLaunchArgument('realtime_priority', default_value='true'),
        Node(
            package='agv_wheel_zlac8015',
            executable='zlac_wheel_node',
            name='zlac_wheel',
            output='screen',
            prefix=wheel_prefix,
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_wheel_zlac8015'),
                'config', 'zlac_wheel.yaml'])],
        ),
    ])
