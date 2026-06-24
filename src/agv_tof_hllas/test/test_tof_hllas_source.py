from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "src" / "agv_tof_hllas"
BRINGUP = ROOT / "src" / "agv_bringup"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_package_installs_node_launch_and_config():
    setup = read(PKG / "setup.py")
    package_xml = read(PKG / "package.xml")

    assert "tof_modbus_node = agv_tof_hllas.tof_modbus_node:main" in setup
    assert "glob('launch/*.launch.py')" in setup
    assert "glob('config/*.yaml')" in setup
    assert "<exec_depend>agv_msgs</exec_depend>" in package_xml
    assert "<exec_depend>std_srvs</exec_depend>" in package_xml
    assert "<exec_depend>python3-serial</exec_depend>" in package_xml


def test_tof_node_publishes_safety_state_and_collision_toggle_service():
    node = read(PKG / "agv_tof_hllas" / "tof_modbus_node.py")

    assert "create_publisher(TofSafetyState, \"tof_safety_state\", 10)" in node
    assert "create_publisher(Bool, \"tof_collision_enabled\"" in node
    assert "create_service(SetBool, \"set_tof_collision_enabled\"" in node
    assert "compute_pair_alignment(" in node
    assert "baseline_m" in node


def test_launch_exposes_serial_and_sensor_mapping_parameters():
    launch = read(PKG / "launch" / "hllas_tof.launch.py")
    config = read(PKG / "config" / "hllas_tof.yaml")

    assert "executable='tof_modbus_node'" in launch
    assert "tof_collision_enabled" in launch
    assert "DeclareLaunchArgument('tof_port'" in launch
    assert "DeclareLaunchArgument('port'" not in launch
    assert "'port': tof_port" in launch
    assert "hllas_tof.yaml" in launch
    assert "port: /dev/agv_tof" in config
    assert "front_left_id: 1" in config
    assert "front_right_id: 2" in config
    assert "rear_left_id: 3" in config
    assert "rear_right_id: 4" in config
    assert "baseline_m: 0.29" in config


def test_full_bringup_can_enable_real_tof_without_real_mcu():
    launch = read(BRINGUP / "launch" / "agv_full.launch.py")
    package_xml = read(BRINGUP / "package.xml")

    assert "use_real_tof" in launch
    assert "FindPackageShare('agv_tof_hllas'), 'launch', 'hllas_tof.launch.py'" in launch
    assert "'tof_collision_enabled': tof_safety_enabled" in launch
    assert "<exec_depend>agv_tof_hllas</exec_depend>" in package_xml
