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
    assert "_denso_active_slot = 0" in text
    assert "_denso_active_door = 0" in text
    assert "_denso_mode = 0" in text
    assert "_denso_step = 0" in text
    assert "_denso_xyz_target = [0, 0, 0, 0]" in text
    assert "_denso_roller_running = False" in text
    assert "_denso_roller_dir_mask = 0" in text
    assert "_denso_platform_dir = 0" in text
    assert "_denso_fault = False" in text


def test_mcu_bridge_handles_denso_event_before_generic_rpc_response():
    text = SOURCE.read_text(encoding="utf-8")
    handle_start = text.index("    def _handle_serial_line")
    handle_end = text.index("    def _publish_estop_event", handle_start)
    body = text[handle_start:handle_end]
    event_idx = body.index("try_parse_denso_status_event")
    rpc_idx = body.index("self._rpc_responses.append")
    assert event_idx < rpc_idx
    assert "self._publish_denso_status_event(denso_event)" in body
    publish_idx = body.index("self._publish_denso_status_event(denso_event)")
    return_idx = body.index("return", publish_idx)
    assert publish_idx < return_idx < rpc_idx


def test_mcu_bridge_ignores_non_object_json_before_event_parsers():
    text = SOURCE.read_text(encoding="utf-8")
    handle_start = text.index("    def _handle_serial_line")
    handle_end = text.index("    def _publish_estop_event", handle_start)
    body = text[handle_start:handle_end]
    json_idx = body.index("json.loads(text)")
    guard_idx = body.index("isinstance(payload, dict)")
    tof_idx = body.index("try_parse_tof_event(payload)")
    assert json_idx < guard_idx < tof_idx
    assert "return" in body[guard_idx:tof_idx]


def test_mcu_bridge_clamps_and_publishes_denso_status_fields():
    text = SOURCE.read_text(encoding="utf-8")
    publish_start = text.index("    def _publish_denso_status_event")
    publish_end = text.index("    def _send_bytes", publish_start)
    body = text[publish_start:publish_end]
    assert "max(0" in body
    assert "min(65535" in body
    assert "min(255" in body
    assert 'getattr(event, "fault", False)' in body
    assert "msg.tof_mm = self._denso_tof_mm" in body
    assert "msg.active_slot = self._denso_active_slot" in body
    assert "msg.active_door = self._denso_active_door" in body
    assert "msg.mode = self._denso_mode" in body
    assert "msg.step = self._denso_step" in body
    assert "msg.queue_depth = self._denso_queue_depth" in body
    assert "msg.active_task_id = self._denso_active_task_id" in body
    assert "msg.roller_dir_mask = self._denso_roller_dir_mask" in body
    assert "msg.platform_dir = self._denso_platform_dir" in body
    assert "msg.xyz_target = self._denso_xyz_target" in body
    assert "msg.xyz_actual = self._denso_xyz_actual" in body
    assert "msg.xyz_speed = self._denso_xyz_speed" in body
    assert "msg.laser_mm = self._denso_laser_mm" in body
    assert "msg.laser_present = self._denso_laser_present" in body
    assert "msg.fault = self._denso_fault" in body


def test_denso_cabin_state_message_is_declared():
    msg = Path("src/agv_msgs/msg/DensoCabinState.msg")
    cmake = Path("src/agv_msgs/CMakeLists.txt")
    text = msg.read_text(encoding="utf-8")
    assert "bool x_home" in text
    assert "uint16 tof_mm" in text
    assert "bool roller_running" in text
    assert "uint8 roller_dir_mask" in text
    assert "uint8 platform_dir" in text
    assert "uint8 mode" in text
    assert "uint8 step" in text
    assert "uint8 active_door" in text
    assert "uint8 queue_depth" in text
    assert "uint32 active_task_id" in text
    assert "int32[4] xyz_target" in text
    assert "int32[4] xyz_actual" in text
    assert "int32[4] xyz_speed" in text
    assert "uint16[7] laser_mm" in text
    assert "bool[7] laser_present" in text
    assert "DensoCabinState.msg" in cmake.read_text(encoding="utf-8")
