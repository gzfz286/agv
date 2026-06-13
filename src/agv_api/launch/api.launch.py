from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("host", default_value="0.0.0.0"),
        DeclareLaunchArgument("port", default_value="8080"),
        DeclareLaunchArgument("vehicle_id", default_value="AGV-01"),
        DeclareLaunchArgument("bearer_token", default_value="dev-token"),
        DeclareLaunchArgument(
            "semantic_map_file",
            default_value=PathJoinSubstitution([
                FindPackageShare("agv_nav"), "config", "semantic_map.yaml"
            ]),
        ),
        DeclareLaunchArgument("start_task_service_timeout_sec", default_value="2.0"),
        DeclareLaunchArgument("start_task_request_timeout_sec", default_value="5.0"),
        DeclareLaunchArgument("mqtt_enabled", default_value="false"),
        DeclareLaunchArgument("mqtt_broker_host", default_value="127.0.0.1"),
        DeclareLaunchArgument("mqtt_broker_port", default_value="1883"),
        DeclareLaunchArgument("mqtt_username", default_value=""),
        DeclareLaunchArgument("mqtt_password", default_value=""),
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
                "semantic_map_file": LaunchConfiguration("semantic_map_file"),
                "start_task_service_timeout_sec": LaunchConfiguration("start_task_service_timeout_sec"),
                "start_task_request_timeout_sec": LaunchConfiguration("start_task_request_timeout_sec"),
                "mqtt_enabled": LaunchConfiguration("mqtt_enabled"),
                "mqtt_broker_host": LaunchConfiguration("mqtt_broker_host"),
                "mqtt_broker_port": LaunchConfiguration("mqtt_broker_port"),
                "mqtt_username": LaunchConfiguration("mqtt_username"),
                "mqtt_password": LaunchConfiguration("mqtt_password"),
            }],
        ),
    ])
