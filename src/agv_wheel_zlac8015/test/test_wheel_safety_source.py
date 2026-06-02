from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "src" / "zlac_wheel_node.cpp"


def test_wheel_node_enforces_safety_state_before_driver_command():
    src = NODE.read_text(encoding="utf-8")

    assert '#include "agv_msgs/msg/safety_state.hpp"' in src
    assert "create_subscription<agv_msgs::msg::SafetyState>" in src
    assert '"safety_state"' in src
    assert "bool tof_stale = (m->io_bitmap & 0x40u) != 0u;" in src
    assert "safety_stop_ = m->emergency_stop || m->bumper || tof_stale;" in src
    assert "bool safety = safety_stop_;" in src
    assert "double v = (stale || safety) ? 0.0 : v_cmd_;" in src
    assert "double w = (stale || safety) ? 0.0 : omega_cmd_;" in src
    assert "rclcpp::Subscription<agv_msgs::msg::SafetyState>::SharedPtr sub_safety_;" in src
    assert "bool   safety_stop_{false};" in src
