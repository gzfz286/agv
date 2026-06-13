from pathlib import Path


NODE = (
    Path(__file__).resolve().parents[1]
    / "agv_mcu_bridge"
    / "mcu_bridge_node.py"
)
LAUNCH = Path(__file__).resolve().parents[1] / "launch" / "mcu_bridge.launch.py"


def test_mcu_bridge_exposes_tof_collision_enable_switch():
    text = NODE.read_text(encoding="utf-8")

    assert "from std_msgs.msg import Bool" in text
    assert "from std_srvs.srv import SetBool, Trigger" in text
    assert 'declare_parameter("tof_collision_enabled", True)' in text
    assert "_tof_collision_enabled" in text
    assert 'create_publisher(Bool, "tof_collision_enabled"' in text
    assert 'create_service(SetBool, "set_tof_collision_enabled"' in text
    assert "def _on_set_tof_collision_enabled(self, request, response):" in text


def test_mcu_bridge_disables_tof_bumper_mapping_when_switch_is_off():
    text = NODE.read_text(encoding="utf-8")

    assert "msg.enabled = self._tof_collision_enabled" in text
    assert "tof_blocked = self._tof_collision_enabled and" in text
    assert "safety.bumper = tof_blocked" in text
    assert "if self._tof_collision_enabled:" in text


def test_mcu_bridge_launch_can_start_with_tof_collision_disabled():
    text = LAUNCH.read_text(encoding="utf-8")

    assert "ParameterValue" in text
    assert "tof_collision_enabled = LaunchConfiguration('tof_collision_enabled')" in text
    assert "DeclareLaunchArgument('tof_collision_enabled', default_value='true')" in text
    assert "'tof_collision_enabled': tof_collision_enabled_param" in text
