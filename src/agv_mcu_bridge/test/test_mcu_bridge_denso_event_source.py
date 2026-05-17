from pathlib import Path


SOURCE = Path("src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py")


def test_mcu_bridge_imports_and_parses_denso_status_event():
    text = SOURCE.read_text(encoding="utf-8")
    assert "try_parse_denso_status_event" in text
    assert "_publish_denso_status_event" in text
    assert "DensoCabinState" in text
    assert "denso_cabin_state" in text
    assert "_denso_origin_switch_ok" in text
    assert "_denso_tof_mm" in text


def test_mcu_bridge_handles_denso_event_before_generic_rpc_response():
    text = SOURCE.read_text(encoding="utf-8")
    event_idx = text.index("try_parse_denso_status_event")
    rpc_idx = text.index("self._rpc_responses.append")
    assert event_idx < rpc_idx


def test_denso_cabin_state_message_is_declared():
    msg = Path("src/agv_msgs/msg/DensoCabinState.msg")
    cmake = Path("src/agv_msgs/CMakeLists.txt")
    text = msg.read_text(encoding="utf-8")
    assert "bool x_home" in text
    assert "uint16 tof_mm" in text
    assert "bool roller_running" in text
    assert "DensoCabinState.msg" in cmake.read_text(encoding="utf-8")
