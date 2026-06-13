from pathlib import Path
import re


PKG = Path(__file__).resolve().parents[1]
SETUP = PKG / "setup.py"
NAV_LAUNCH = PKG / "launch" / "nav.launch.py"
CONFIG = PKG / "config" / "hardware_health.yaml"
NODE = PKG / "agv_nav" / "hardware_health_node.py"
MCU_BRIDGE = PKG.parents[0] / "agv_mcu_bridge" / "agv_mcu_bridge" / "mcu_bridge_node.py"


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


def test_hardware_health_mcu_timeout_allows_default_mcu_heartbeat_margin():
    config = CONFIG.read_text(encoding="utf-8")
    mcu_bridge = MCU_BRIDGE.read_text(encoding="utf-8")

    status_rate_match = re.search(
        r'declare_parameter\("status_publish_rate_hz",\s*([0-9.]+)\)', mcu_bridge
    )
    timeout_match = re.search(r"mcu_timeout_s:\s*([0-9.]+)", config)
    default_timeout_match = re.search(
        r'declare_parameter\("mcu_timeout_s",\s*([0-9.]+)\)', NODE.read_text(encoding="utf-8")
    )

    assert status_rate_match is not None
    assert timeout_match is not None
    assert default_timeout_match is not None

    status_period_s = 1.0 / float(status_rate_match.group(1))
    mcu_timeout_s = float(timeout_match.group(1))
    default_mcu_timeout_s = float(default_timeout_match.group(1))

    assert mcu_timeout_s >= status_period_s * 2.0
    assert default_mcu_timeout_s >= status_period_s * 2.0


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
