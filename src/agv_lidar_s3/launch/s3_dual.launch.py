"""Launch dual Slamtec RPLIDAR S3 (front + rear, diagonal mount).

Mount convention (前左 + 后右, "front-left + rear-right" diagonal):
  - laser_front_link: at the front-left corner of base_link; the S3 scan
    zero-angle axis on this rig points back toward the cart, so yaw=pi maps
    a physical person at the cart front to +x in base_link.
  - laser_rear_link: at the rear-right corner of base_link; yaw=0 maps a
    physical person at the cart rear to -x in base_link.

All offsets are launch arguments — override after measuring the actual
mount on the robot, e.g.:
    ros2 launch agv_lidar_s3 s3_dual.launch.py \\
        front_x:=0.22 front_y:=0.18 rear_x:=0.22 rear_y:=0.18
"""
import math

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    front_yaml = PathJoinSubstitution([
        FindPackageShare('agv_lidar_s3'), 'config', 's3_front.yaml'])
    rear_yaml = PathJoinSubstitution([
        FindPackageShare('agv_lidar_s3'), 'config', 's3_rear.yaml'])
    merger_yaml = PathJoinSubstitution([
        FindPackageShare('agv_lidar_s3'), 'config', 'scan_merger.yaml'])

    return LaunchDescription([
        # ---- Front lidar mount (left-front corner, facing forward) ----------
        DeclareLaunchArgument('front_x',   default_value='0.304',
            description='Front lidar X (forward) from base_link, meters'),
        DeclareLaunchArgument('front_y',   default_value='0.150',
            description='Front lidar Y (left) from base_link, meters'),
        DeclareLaunchArgument('front_z',   default_value='0.20',
            description='Front lidar Z (up) from base_link, meters'),
        DeclareLaunchArgument('front_yaw', default_value=str(math.pi),
            description='Front lidar yaw vs base_link, radians'),

        # ---- Rear lidar mount (right-rear corner, facing rear) -------------
        DeclareLaunchArgument('rear_x',    default_value='-0.304',
            description='Rear lidar X (forward) from base_link, meters (negative = behind)'),
        DeclareLaunchArgument('rear_y',    default_value='-0.150',
            description='Rear lidar Y (left) from base_link, meters (negative = right)'),
        DeclareLaunchArgument('rear_z',    default_value='0.20',
            description='Rear lidar Z (up) from base_link, meters'),
        DeclareLaunchArgument('rear_yaw',  default_value='0.0',
            description='Rear lidar yaw vs base_link, radians'),

        # ---- Static TFs: base_link -> laser_front_link / laser_rear_link ---
        Node(
            package='tf2_ros', executable='static_transform_publisher',
            name='base_to_laser_front_static_tf',
            arguments=[
                LaunchConfiguration('front_x'),
                LaunchConfiguration('front_y'),
                LaunchConfiguration('front_z'),
                LaunchConfiguration('front_yaw'), '0', '0',
                'base_link', 'laser_front_link',
            ],
            output='log',
        ),
        Node(
            package='tf2_ros', executable='static_transform_publisher',
            name='base_to_laser_rear_static_tf',
            arguments=[
                LaunchConfiguration('rear_x'),
                LaunchConfiguration('rear_y'),
                LaunchConfiguration('rear_z'),
                LaunchConfiguration('rear_yaw'), '0', '0',
                'base_link', 'laser_rear_link',
            ],
            output='log',
        ),

        # ---- Front RPLIDAR S3 driver --------------------------------------
        Node(
            package='rplidar_ros', executable='rplidar_node',
            name='rplidar_front',
            output='screen',
            parameters=[front_yaml],
        ),

        # ---- Rear RPLIDAR S3 driver ---------------------------------------
        Node(
            package='rplidar_ros', executable='rplidar_node',
            name='rplidar_rear',
            output='screen',
            parameters=[rear_yaml],
        ),

        # ---- Scan merger: /scan_front + /scan_rear -> /scan (base_link) ----
        Node(
            package='agv_lidar_s3', executable='scan_merger_node',
            name='scan_merger',
            output='screen',
            parameters=[merger_yaml],
        ),
    ])
