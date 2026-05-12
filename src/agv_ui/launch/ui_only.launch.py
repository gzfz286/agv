"""Launch agv_ui_node only (UI without backend)."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    fullscreen = LaunchConfiguration('fullscreen')
    kiosk      = LaunchConfiguration('kiosk')

    return LaunchDescription([
        DeclareLaunchArgument('fullscreen', default_value='true'),
        DeclareLaunchArgument('kiosk',      default_value='false'),

        Node(
            package='agv_ui',
            executable='agv_ui_node',
            name='agv_ui',
            output='screen',
            arguments=['--kiosk'],
            condition=None,
            emulate_tty=True,
            additional_env={
                'QT_QPA_PLATFORM': 'xcb',
            },
        ),
    ])
