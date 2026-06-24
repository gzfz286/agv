"""Orbbec camera launch wrapper.

If `orbbec_camera` package isn't installed in the workspace yet, this
launch file just publishes a static TF and exits cleanly with a warning,
so the rest of the AGV stack continues to come up.

Once you've dropped the OrbbecSDK_ROS2 packages into the workspace and
rebuilt, set `present:=true` to actually launch the driver.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, GroupAction
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    present = LaunchConfiguration('present')

    return LaunchDescription([
        DeclareLaunchArgument(
            'present', default_value='false',
            description='Set true after orbbec_camera package is installed and built.'),

        # Static TF: camera mounted ~10cm forward, 25cm up, and pitched 45
        # degrees upward relative to base_link.
        Node(
            package='tf2_ros', executable='static_transform_publisher',
            name='base_to_camera',
            arguments=['0.10', '0.0', '0.25', '0', '-0.382683', '0', '0.923880',
                       'base_link', 'camera_link'],
            output='log',
        ),

        # When present:=false, just emit a friendly log
        LogInfo(
            condition=UnlessCondition(present),
            msg='[agv_camera_orbbec] Skipping driver -- pass present:=true once orbbec_camera is built'),

        # When present:=true, include the upstream launch file using the
        # old project's depth-first safety profile.
        GroupAction(
            condition=IfCondition(present),
            actions=[
                IncludeLaunchDescription(
                    PythonLaunchDescriptionSource(PathJoinSubstitution([
                        FindPackageShare('orbbec_camera'), 'launch', 'gemini_330_series.launch.py'])),
                    launch_arguments={
                        'camera_name': 'camera',
                        'enable_color': 'false',
                        'enable_depth': 'true',
                        'enable_point_cloud': 'true',
                        'enable_accel': 'false',
                        'enable_gyro': 'false',
                        'uvc_backend': 'v4l2',
                        'depth_width': '0',
                        'depth_height': '0',
                        'depth_fps': '0',
                        'depth_registration': 'true',
                        'align_mode': 'SW',
                        'time_domain': 'global',
                        'retry_on_usb3_detection_failure': 'false',
                        'enable_sync_host_time': 'true',
                        'enable_frame_sync': 'true',
                        'enable_laser': 'true',
                        'enable_ldp': 'true',
                        'enable_colored_point_cloud': 'false',
                        'point_cloud_qos': 'default',
                        'depth_qos': 'default',
                    }.items(),
                ),
            ],
        ),
    ])
