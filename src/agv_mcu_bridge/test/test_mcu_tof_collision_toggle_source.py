from pathlib import Path


NODE = (
    Path(__file__).resolve().parents[1]
    / "agv_mcu_bridge"
    / "mcu_bridge_node.py"
)
LAUNCH = Path(__file__).resolve().parents[1] / "launch" / "mcu_bridge.launch.py"


def test_mcu_bridge_no_longer_exposes_tof_collision_enable_switch():
    text = NODE.read_text(encoding="utf-8")

    assert "TofSafetyState" not in text
    assert "from std_msgs.msg import Bool" not in text
    assert "from std_srvs.srv import SetBool, Trigger" not in text
    assert 'declare_parameter("tof_collision_enabled", True)' not in text
    assert "_tof_collision_enabled" not in text
    assert 'create_publisher(Bool, "tof_collision_enabled"' not in text
    assert 'create_service(SetBool, "set_tof_collision_enabled"' not in text
    assert "def _on_set_tof_collision_enabled(self, request, response):" not in text


def test_mcu_bridge_no_longer_maps_mcu_tof_to_bumper():
    text = NODE.read_text(encoding="utf-8")

    assert "tof_blocked" not in text
    assert "safety.bumper = False" in text
    assert "self._tof_front_stop" not in text
    assert "self._tof_rear_stop" not in text
    assert "self._tof_stale" not in text


def test_mcu_bridge_launch_has_no_tof_collision_argument():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "ParameterValue" not in text
    assert "tof_collision_enabled" not in text
