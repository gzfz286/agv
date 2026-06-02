from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('agv_task'), 'config', 'tasks.yaml')
    return LaunchDescription([
        Node(
            package='agv_task',
            executable='task_manager',
            name='task_manager',
            output='screen',
            parameters=[{
                'tasks_yaml': cfg,
                'semantic_routes_enabled': True,
                'semantic_routes_required': False,
                'semantic_route_service_timeout_sec': 1.0,
            }],
        ),
    ])
