from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_wheel_driver_priority_stays_below_network_irq_threads():
    source = read("src/agv_wheel_zlac8015/launch/zlac_wheel.launch.py")

    assert "WHEEL_PRIORITY_PREFIX" in source
    assert "chrt -r 40" in source
    assert "nice -n -10" in source
    assert "chrt -f 90" not in source
    assert "prefix=WHEEL_PRIORITY_PREFIX" in source


def test_mcu_bridge_priority_stays_below_network_irq_threads():
    source = read("src/agv_mcu_bridge/launch/mcu_bridge.launch.py")

    assert "MCU_PRIORITY_PREFIX" in source
    assert "chrt -r 35" in source
    assert "nice -n -8" in source
    assert "chrt -f 75" not in source
    assert "DeclareLaunchArgument('realtime_priority'" in source
    assert "LaunchConfiguration('realtime_priority')" in source
    assert "PythonExpression" in source
    assert "prefix=mcu_prefix" in source


def test_full_launch_passes_realtime_priority_to_mcu_bridge():
    source = read("src/agv_bringup/launch/agv_full.launch.py")
    section = source[source.index("FindPackageShare('agv_mcu_bridge')"):]
    section = section.split("condition=IfCondition(real_mcu_eff)", 1)[0]

    assert "'realtime_priority': realtime_priority" in section


def test_ekf_and_nav_control_chain_stay_below_network_irq_threads():
    slam = read("src/agv_slam/launch/slam.launch.py")
    nav = read("src/agv_nav/launch/navigation_with_depth_avoidance.launch.py")

    assert "EKF_PRIORITY_PREFIX" in slam
    assert "chrt -r 35" in slam
    assert "chrt -r 80" not in slam
    assert "prefix=EKF_PRIORITY_PREFIX" in slam

    assert "NAV_CONTROL_PRIORITY_PREFIX" in nav
    assert "chrt -r 40" in nav
    assert "chrt -r 80" not in nav
    assert "DeclareLaunchArgument('realtime_priority'" in nav
    assert "nav_control_prefix = PythonExpression" in nav
    for executable in (
        "depth_nav_avoidance_node",
        "tof_safety_guard_node",
        "controller_server",
        "velocity_smoother",
    ):
        section = nav[nav.index(f"executable='{executable}'"):]
        assert "prefix=nav_control_prefix" in section.split("Node(", 1)[0]


def test_nav_planning_is_prioritized_and_diagnostics_are_deprioritized():
    nav = read("src/agv_nav/launch/navigation_with_depth_avoidance.launch.py")
    supervisor = read("src/agv_nav/launch/nav.launch.py")

    assert "NAV_PLANNING_PRIORITY_PREFIX" in nav
    assert "NAV_PLANNING_PRIORITY_PREFIX = 'nice -n -5'" in nav
    assert "chrt -r 60" not in nav
    for executable in (
        "smoother_server",
        "planner_server",
        "behavior_server",
        "bt_navigator",
        "waypoint_follower",
        "lifecycle_manager",
    ):
        section = nav[nav.index(f"executable='{executable}'"):]
        assert "prefix=NAV_PLANNING_PRIORITY_PREFIX" in section.split("Node(", 1)[0]

    assert "NAV_SUPERVISOR_PRIORITY_PREFIX" in supervisor
    assert "NAV_SUPERVISOR_PRIORITY_PREFIX = 'nice -n -5'" in supervisor
    assert "chrt -r 60" not in supervisor
    assert "NAV_DIAGNOSTICS_LOW_PRIORITY_PREFIX" in supervisor
    assert "nice -n 10" in supervisor
    assert "HARDWARE_HEALTH_LOW_PRIORITY_PREFIX = 'nice -n 10'" in supervisor
    hardware_health_section = supervisor[supervisor.index("executable='hardware_health_node'"):]
    assert "prefix=HARDWARE_HEALTH_LOW_PRIORITY_PREFIX" in hardware_health_section.split("Node(", 1)[0]


def test_no_agv_launch_prefix_uses_realtime_priority_at_or_above_wifi_irq():
    for path in (
        "src/agv_wheel_zlac8015/launch/zlac_wheel.launch.py",
        "src/agv_mcu_bridge/launch/mcu_bridge.launch.py",
        "src/agv_slam/launch/slam.launch.py",
        "src/agv_nav/launch/navigation_with_depth_avoidance.launch.py",
        "src/agv_nav/launch/nav.launch.py",
    ):
        source = read(path)
        assert "chrt -f" not in source
        for priority in range(50, 100):
            assert f"chrt -r {priority}" not in source


def test_systemd_service_grants_realtime_capability_for_priority_prefixes():
    setup = read("remote_setup.sh")
    service_section = setup[setup.index("[Service]"):setup.index("[Install]")]

    assert "AmbientCapabilities=CAP_SYS_NICE" in service_section
    assert "CapabilityBoundingSet=CAP_SYS_NICE" in service_section
    assert "LimitRTPRIO=95" in service_section
