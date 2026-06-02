"""SLAM bringup.

Always-on parts:
  - static_transform_publisher  base_link -> laser_link
        (vestigial when using dual S3 + scan_merger — the merged /scan
         is already in base_link, so SLAM doesn't read this TF. Kept
         for tools / rviz configs that still reference laser_link, and
         for fallback to a single-lidar setup.)
  - static_transform_publisher  base_link -> imu_link
  - robot_localization ekf_node     fuses /odom/wheel + /imu/data,
                                    publishes /odom (remapped) and
                                    odom -> base_link TF
  - slam_orchestrator_node          service-driven supervisor of slam_toolbox

The orchestrator does NOT spawn slam_toolbox at launch — it waits for the
UI's `start_mapping` or `load_map` service call. That keeps the bringup
quiet until you actually want to map.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


EKF_PRIORITY_PREFIX = 'chrt -r 35 nice -n -8'
# prefix=EKF_PRIORITY_PREFIX when realtime_priority=true.


def generate_launch_description():
    realtime_priority = LaunchConfiguration('realtime_priority')
    ekf_prefix = PythonExpression([
        "'", EKF_PRIORITY_PREFIX, "' if '", realtime_priority, "' == 'true' else ''"
    ])
    return LaunchDescription([
        # ---- Sensor mounting positions (override per robot if needed) ----
        DeclareLaunchArgument('laser_x', default_value='0.10',
            description='Laser mount: x (forward) offset from base_link, meters'),
        DeclareLaunchArgument('laser_y', default_value='0.0'),
        DeclareLaunchArgument('laser_z', default_value='0.20',
            description='Laser mount: z (up) offset from base_link, meters'),
        DeclareLaunchArgument('imu_x', default_value='0.0'),
        DeclareLaunchArgument('imu_y', default_value='0.0'),
        DeclareLaunchArgument('imu_z', default_value='0.10'),
        DeclareLaunchArgument('realtime_priority', default_value='true'),

        Node(
            package='tf2_ros', executable='static_transform_publisher',
            name='base_to_laser_static_tf',
            arguments=[
                LaunchConfiguration('laser_x'),
                LaunchConfiguration('laser_y'),
                LaunchConfiguration('laser_z'),
                '0', '0', '0',
                'base_link', 'laser_link',
            ],
            output='log',
        ),
        Node(
            package='tf2_ros', executable='static_transform_publisher',
            name='base_to_imu_static_tf',
            arguments=[
                LaunchConfiguration('imu_x'),
                LaunchConfiguration('imu_y'),
                LaunchConfiguration('imu_z'),
                '0', '0', '0',
                'base_link', 'imu_link',
            ],
            output='log',
        ),

        # ---- robot_localization EKF: fuses /odom/wheel + /imu/data -----------
        # Publishes /odometry/filtered (remapped to /odom for downstream
        # consumers) and the odom -> base_link TF.
        Node(
            package='robot_localization',
            executable='ekf_node',
            name='ekf_filter_node',
            output='screen',
            prefix=ekf_prefix,
            parameters=[PathJoinSubstitution([
                FindPackageShare('agv_slam'), 'config', 'ekf.yaml'])],
            remappings=[('odometry/filtered', '/odom')],
        ),

        # ---- SLAM orchestrator (always running, waits for /start_mapping) ----
        Node(
            package='agv_slam',
            executable='slam_orchestrator_node',
            name='slam_orchestrator',
            output='screen',
        ),
    ])
