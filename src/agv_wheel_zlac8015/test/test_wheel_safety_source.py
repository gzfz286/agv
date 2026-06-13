from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "src" / "zlac_wheel_node.cpp"
DRIVER = ROOT / "src" / "zlac_driver.cpp"
HEADER = ROOT / "include" / "agv_wheel_zlac8015" / "zlac_driver.h"


def test_wheel_node_enforces_safety_state_before_driver_command():
    src = NODE.read_text(encoding="utf-8")

    assert '#include "agv_msgs/msg/safety_state.hpp"' in src
    assert "create_subscription<agv_msgs::msg::SafetyState>" in src
    assert '"safety_state"' in src
    assert "bool tof_stale = (m->io_bitmap & 0x40u) != 0u;" in src
    assert "safety_stop_ = m->emergency_stop || m->bumper || tof_stale;" in src
    assert "bool safety = false;" in src
    assert "safety = safety_stop_;" in src
    assert "double v = (stale || safety) ? 0.0 : raw_v;" in src
    assert "double w = (stale || safety) ? 0.0 : raw_w;" in src
    assert "rclcpp::Subscription<agv_msgs::msg::SafetyState>::SharedPtr sub_safety_;" in src
    assert "bool   safety_stop_{false};" in src


def test_wheel_set_enable_service_is_not_starved_by_poll_loop():
    src = NODE.read_text(encoding="utf-8")

    assert '#include "rclcpp/executors/multi_threaded_executor.hpp"' in src
    assert "#include <atomic>" in src
    assert "#include <mutex>" in src
    assert "wheel_service_group_ = create_callback_group(" in src
    assert "rclcpp::CallbackGroupType::MutuallyExclusive" in src
    assert "std::atomic_bool enabled_{true};" in src
    assert "std::mutex driver_mu_;" in src

    service_block = src.split("srv_set_enable_ = create_service<std_srvs::srv::SetBool>", 1)[1].split(
        "// Connect & init drive", 1
    )[0]
    assert "enabled_.load()" in service_block
    assert "std::lock_guard<std::mutex> lock(driver_mu_);" in service_block
    assert "wheel_service_group_" in service_block

    assert "rclcpp::executors::MultiThreadedExecutor executor" in src
    assert "executor.add_node(node);" in src
    assert "executor.spin();" in src


def test_wheel_command_callbacks_are_not_starved_by_poll_loop():
    src = NODE.read_text(encoding="utf-8")

    assert "command_input_group_ = create_callback_group(" in src
    assert "command_timer_group_ = create_callback_group(" in src
    assert "poll_callback_group_ = create_callback_group(" in src
    assert "cmd_options.callback_group = command_input_group_;" in src
    assert "safety_options.callback_group = command_input_group_;" in src
    assert "create_wall_timer(20ms, [this]() { tickCommand(); }, command_timer_group_)" in src
    assert "create_wall_timer(50ms, [this]() { tickPoll(); }, poll_callback_group_)" in src
    assert "std::mutex command_mu_;" in src


def test_wheel_diagnostics_expose_command_targets_and_saturation():
    node = NODE.read_text(encoding="utf-8")
    driver = DRIVER.read_text(encoding="utf-8")
    header = HEADER.read_text(encoding="utf-8")

    for field in [
        "cmd_v_mps",
        "cmd_omega_rps",
        "target_left_mps",
        "target_right_mps",
        "target_left_rpm",
        "target_right_rpm",
        "unclamped_left_rpm",
        "unclamped_right_rpm",
        "clamped_left",
        "clamped_right",
    ]:
        assert field in header
        assert field in node

    assert "std::clamp(unclamped_l" in driver
    assert "std::clamp(unclamped_r" in driver
    assert "state_.clamped_left" in driver
    assert "state_.clamped_right" in driver
    assert 'add("max_rpm"' in node


def test_wheel_diagnostics_expose_raw_command_gate_state():
    node = NODE.read_text(encoding="utf-8")

    for field in [
        'add("raw_cmd_v_mps"',
        'add("raw_cmd_omega_rps"',
        'add("last_cmd_age_s"',
        'add("cmd_stale"',
        'add("safety_stop"',
    ]:
        assert field in node
