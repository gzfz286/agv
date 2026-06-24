"""AGV full stack launch.

Defaults: stub drivers (no hardware required).

Real hardware:
    ros2 launch agv_bringup agv_full.launch.py use_real_hw:=true
or per-component:
    ros2 launch agv_bringup agv_full.launch.py \\
        use_real_wheel:=true use_real_lidar:=true \\
        use_real_imu:=true   use_real_mcu:=true \\
        use_real_tof:=true   use_real_camera:=true

Each per-component flag accepts true|false|auto. 'auto' means follow
use_real_hw. Mix-and-match is supported (e.g. real wheels but stub lidar).
"""
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (LaunchConfiguration, PathJoinSubstitution,
                                  PythonExpression)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_real_hw     = LaunchConfiguration('use_real_hw')
    use_real_wheel  = LaunchConfiguration('use_real_wheel')
    use_real_lidar  = LaunchConfiguration('use_real_lidar')
    use_real_imu    = LaunchConfiguration('use_real_imu')
    use_real_mcu    = LaunchConfiguration('use_real_mcu')
    use_real_tof    = LaunchConfiguration('use_real_tof')
    use_real_camera = LaunchConfiguration('use_real_camera')
    headless        = LaunchConfiguration('headless')
    realtime_priority = LaunchConfiguration('realtime_priority')
    nav2_params_file = LaunchConfiguration('nav2_params_file')
    depth_obstacle_mode = LaunchConfiguration('depth_obstacle_mode')
    nav2_camera_costmap_params_file = LaunchConfiguration(
        'nav2_camera_costmap_params_file')
    hardware_health_params_file = LaunchConfiguration('hardware_health_params_file')
    depth_avoidance_enabled = LaunchConfiguration('depth_avoidance_enabled')
    tof_safety_enabled = LaunchConfiguration('tof_safety_enabled')
    tof_fail_closed_on_stale = LaunchConfiguration('tof_fail_closed_on_stale')
    safety_fail_closed_on_safety_stale = LaunchConfiguration(
        'safety_fail_closed_on_safety_stale')
    safety_fail_closed_on_health_stale = LaunchConfiguration(
        'safety_fail_closed_on_health_stale')

    def _eff(name):
        cfg = LaunchConfiguration(name)
        return PythonExpression(["'", cfg, "' if '", cfg, "' != 'auto' else '", use_real_hw, "'"])

    real_wheel_eff  = _eff('use_real_wheel')
    real_lidar_eff  = _eff('use_real_lidar')
    real_imu_eff    = _eff('use_real_imu')
    real_mcu_eff    = _eff('use_real_mcu')
    real_tof_eff    = _eff('use_real_tof')
    real_camera_eff = _eff('use_real_camera')
    stub_mcu_publish_battery = ParameterValue(
        PythonExpression(["False if '", real_wheel_eff, "' == 'true' else True"]),
        value_type=bool,
    )

    return LaunchDescription([
        # Top-level switches
        DeclareLaunchArgument('use_real_hw',     default_value='false',
            description='Master switch: real hardware everywhere'),
        DeclareLaunchArgument('use_real_wheel',  default_value='auto',
            description='true|false|auto (auto = follow use_real_hw)'),
        DeclareLaunchArgument('use_real_lidar',  default_value='auto'),
        DeclareLaunchArgument('use_real_imu',    default_value='auto'),
        DeclareLaunchArgument('use_real_mcu',    default_value='auto'),
        DeclareLaunchArgument('use_real_tof',    default_value='false',
            description='Enable host-side HL-LAS1-4M Modbus TOF safety sensors'),
        DeclareLaunchArgument('use_real_camera', default_value='auto'),
        DeclareLaunchArgument('headless',        default_value='false',
            description='Skip the UI node'),
        DeclareLaunchArgument('realtime_priority', default_value='true',
            description='Use chrt/nice launch prefixes for wheel/EKF where permitted'),
        DeclareLaunchArgument(
            'nav2_params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('agv_nav'), 'config', 'nav2_params.yaml']),
            description='Nav2 parameter file used when /start_navigation spawns Nav2'),
        DeclareLaunchArgument(
            'depth_obstacle_mode',
            default_value='saved',
            description=(
                'Depth obstacle mode: saved, simple, or costmap. saved reads '
                'the persisted settings-page choice and falls back to simple. '
                'Changing this requires restarting the full program.')),
        DeclareLaunchArgument(
            'nav2_camera_costmap_params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('agv_nav'), 'config',
                'nav2_params_camera_costmap.yaml']),
            description='Nav2 params used when depth_obstacle_mode:=costmap'),
        DeclareLaunchArgument(
            'hardware_health_params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('agv_nav'), 'config', 'hardware_health.yaml']),
            description='Hardware health parameter file'),
        DeclareLaunchArgument('depth_avoidance_enabled', default_value='true',
            description='Enable depth-camera velocity guard in Nav2 subprocess'),
        DeclareLaunchArgument('tof_safety_enabled', default_value='true',
            description='Enable TOF velocity guard in Nav2 subprocess'),
        DeclareLaunchArgument('tof_fail_closed_on_stale', default_value='true',
            description='Stop on stale TOF data when TOF guard is enabled'),
        DeclareLaunchArgument('safety_fail_closed_on_safety_stale', default_value='true',
            description='Stop on stale MCU safety state in velocity arbiter'),
        DeclareLaunchArgument('safety_fail_closed_on_health_stale', default_value='true',
            description='Stop on stale hardware-health state in velocity arbiter'),

        # Pre-clean removed: pkill -f matched and SIGKILL'd the freshly-spawned
        # children. If you have stale processes from a previous run, kill them
        # manually before launch:
        #   pkill -9 -x stub_lidar stub_imu stub_wheel stub_mcu task_manager agv_ui_node rplidar_node scan_merger_node wit_imu_node mcu_bridge_node zlac_wheel_node

        # ---------- Stubs (when corresponding real_* is false) ----------
        Node(condition=UnlessCondition(real_lidar_eff),
             package='stub_drivers', executable='stub_lidar', name='stub_lidar', output='screen'),
        Node(condition=UnlessCondition(real_wheel_eff),
             package='stub_drivers', executable='stub_wheel', name='stub_wheel', output='screen'),
        Node(condition=UnlessCondition(real_imu_eff),
             package='stub_drivers', executable='stub_imu',   name='stub_imu',   output='screen'),
        Node(condition=UnlessCondition(real_mcu_eff),
             package='stub_drivers', executable='stub_mcu',   name='stub_mcu',   output='screen',
             parameters=[{'publish_battery_state': stub_mcu_publish_battery}]),

        # ---------- Real wheel: ZLAC8015D ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_wheel_zlac8015'), 'launch', 'zlac_wheel.launch.py'])),
            launch_arguments={'realtime_priority': realtime_priority}.items(),
            condition=IfCondition(real_wheel_eff),
        ),

        # ---------- Real lidar: dual Slamtec S3 (front-left + rear-right) ----
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_lidar_s3'), 'launch', 's3_dual.launch.py'])),
            condition=IfCondition(real_lidar_eff),
        ),

        # ---------- Real IMU: WIT ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_imu_wit'), 'launch', 'wit_imu.launch.py'])),
            condition=IfCondition(real_imu_eff),
        ),

        # ---------- Real MCU: AMKN8638 bridge ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_mcu_bridge'), 'launch', 'mcu_bridge.launch.py'])),
            launch_arguments={
                'realtime_priority': realtime_priority,
            }.items(),
            condition=IfCondition(real_mcu_eff),
        ),

        # ---------- Real TOF: HL-LAS1-4M x4 on one USB-RS485 adapter ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_tof_hllas'), 'launch', 'hllas_tof.launch.py'])),
            launch_arguments={
                'tof_collision_enabled': tof_safety_enabled,
            }.items(),
            condition=IfCondition(real_tof_eff),
        ),

        # ---------- Real camera: Orbbec ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_camera_orbbec'), 'launch', 'orbbec.launch.py'])),
            launch_arguments={'present': real_camera_eff}.items(),
            condition=IfCondition(real_camera_eff),
        ),

        # ---------- Always-on: SLAM orchestrator + static TFs + EKF ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_slam'), 'launch', 'slam.launch.py'])),
            launch_arguments={'realtime_priority': realtime_priority}.items(),
        ),

        # ---------- Always-on: Nav orchestrator (Nav2 stack on demand) ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_nav'), 'launch', 'nav.launch.py'])),
            launch_arguments={
                'nav2_params_file': nav2_params_file,
                'depth_obstacle_mode': depth_obstacle_mode,
                'nav2_camera_costmap_params_file': nav2_camera_costmap_params_file,
                'hardware_health_params_file': hardware_health_params_file,
                'realtime_priority': realtime_priority,
                'depth_avoidance_enabled': depth_avoidance_enabled,
                'tof_safety_enabled': tof_safety_enabled,
                'tof_fail_closed_on_stale': tof_fail_closed_on_stale,
                'safety_fail_closed_on_safety_stale':
                    safety_fail_closed_on_safety_stale,
                'safety_fail_closed_on_health_stale':
                    safety_fail_closed_on_health_stale,
            }.items(),
        ),

        # ---------- Always-on: task manager + UI ----------
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_task'), 'launch', 'task.launch.py']))
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('agv_api'), 'launch', 'api.launch.py']))
        ),

        Node(
            package='agv_ui', executable='agv_ui_node', name='agv_ui',
            output='screen',
            arguments=['--kiosk'],
            condition=UnlessCondition(headless),
            additional_env={'QT_QPA_PLATFORM': 'xcb'},
        ),
    ])
