from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
SETUP = PKG / "setup.py"
NAV_LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "hardware_health.yaml"
NODE = PKG / "agv_nav" / "hardware_health_node.py"


def test_hardware_health_is_registered_launched_and_configured():
    setup = SETUP.read_text(encoding="utf-8")
    launch = NAV_LAUNCH.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")

    assert "hardware_health_node = agv_nav.hardware_health_node:main" in setup
    assert "executable='hardware_health_node'" in launch
    assert "hardware_health.yaml" in launch
    assert "hardware_health:" in config
    assert "wheel_timeout_s: 0.70" in config
    assert "last_seen_min_interval_s: 0.10" in config
    assert "imu_required: true" in config
    assert "tof_required: false" in config


def test_hardware_health_node_observes_key_hardware_topics():
    text = NODE.read_text(encoding="utf-8")

    assert "diagnostics_zlac" in text
    assert "odom/wheel" in text
    assert '"odom"' in text
    assert "imu/data" in text
    assert '"scan"' in text
    assert "safety_state" in text
    assert "tof_safety_state" in text
    assert "battery_state" in text
    assert "hardware_health/status" in text
    assert "hardware_health/stop_required" in text
    assert "diagnostics_hardware" in text
    assert "ReliabilityPolicy.BEST_EFFORT" in text
    assert 'self.create_subscription(LaserScan, "scan", self._on_scan, sensor_qos)' in text
    assert 'self.create_subscription(Imu, "imu/data", self._on_imu, sensor_qos)' in text
