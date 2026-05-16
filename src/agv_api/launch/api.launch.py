from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("host", default_value="0.0.0.0"),
        DeclareLaunchArgument("port", default_value="8080"),
        DeclareLaunchArgument("vehicle_id", default_value="AGV-01"),
        DeclareLaunchArgument("bearer_token", default_value="dev-token"),
        Node(
            package="agv_api",
            executable="api_node",
            name="agv_api",
            output="screen",
            parameters=[{
                "host": LaunchConfiguration("host"),
                "port": LaunchConfiguration("port"),
                "vehicle_id": LaunchConfiguration("vehicle_id"),
                "bearer_token": LaunchConfiguration("bearer_token"),
            }],
        ),
    ])
