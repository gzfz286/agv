from pathlib import Path


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "agv_mcu_bridge"
    / "mcu_bridge_node.py"
)


def test_mcu_bridge_uses_amkn_json_command_steps_for_normal_actions():
    text = SOURCE.read_text(encoding="utf-8")

    assert "build_command_steps" in text
    assert "self._send_steps(steps)" in text
    assert "build_action_frame(action)" not in text


def test_emergency_stop_sends_reset_steps_to_every_pusher_motor():
    text = SOURCE.read_text(encoding="utf-8")

    assert "build_command_steps(CMD_RESET, 0, self.hardware_config)" in text


def test_mcu_bridge_exposes_generic_mcu_rpc_service():
    text = SOURCE.read_text(encoding="utf-8")

    assert "from agv_msgs.srv import McuRpc" in text
    assert 'create_service(McuRpc, "mcu_rpc", self._on_mcu_rpc)' in text
    assert "def _on_mcu_rpc(self, request, response):" in text
    assert "_wait_for_rpc_response" in text


def test_mcu_bridge_routes_tof_events_outside_rpc_response_queue():
    text = SOURCE.read_text(encoding="utf-8")

    assert "TofSafetyState" in text
    assert "try_parse_tof_event(payload)" in text
    assert "self._publish_tof_event(tof_event)" in text
    assert "return" in text.split("self._publish_tof_event(tof_event)", 1)[1].split(
        "with self._rpc_condition:", 1
    )[0]


def test_mcu_bridge_routes_hardware_estop_events_outside_rpc_response_queue():
    text = SOURCE.read_text(encoding="utf-8")

    assert "try_parse_estop_event(payload)" in text
    assert "self._publish_estop_event(estop_event)" in text
    assert "return" in text.split("self._publish_estop_event(estop_event)", 1)[1].split(
        "with self._rpc_condition:", 1
    )[0]
    assert '"device": "estop"' in text
    assert '"op": "clear"' in text


def test_mcu_bridge_ignores_unrecognized_events_before_rpc_response_queue():
    text = SOURCE.read_text(encoding="utf-8")
    handle_start = text.index("    def _handle_serial_line")
    handle_end = text.index("    def _publish_tof_event", handle_start)
    body = text[handle_start:handle_end]

    assert 'payload.get("type") == "event"' in body
    event_guard_idx = body.index('payload.get("type") == "event"')
    rpc_idx = body.index("self._rpc_responses.append")
    return_idx = body.index("return", event_guard_idx)
    assert event_guard_idx < return_idx < rpc_idx


def test_mcu_bridge_handles_settings_page_hardware_save_bundle():
    text = SOURCE.read_text(encoding="utf-8")

    assert '"save_hardware"' in text
    assert "_send_hardware_config_bundle" in text
    assert '"set_tof"' in text
    assert '"tof_stop_mm"' in text
    assert '"set_bay"' in text
    assert '"save"' in text


def test_mcu_rpc_flushes_stale_serial_events_without_ignoring_fast_replies():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _send_rpc_bytes(self, frame: bytes)" in text
    rpc_send = text.split("def _send_rpc_bytes(self, frame: bytes)", 1)[1].split(
        "def _send_steps", 1
    )[0]
    assert "self._line_buffer.clear()" in rpc_send
    assert "serial_port.reset_input_buffer()" in rpc_send
    assert "time.sleep(0.05)" in rpc_send
    assert rpc_send.count("serial_port.reset_input_buffer()") >= 2
    assert "_ignore_serial_until" not in rpc_send
    assert "serial_port.write(frame)" in rpc_send
    assert "serial_port.flush()" in rpc_send

    read_loop = text.split("def _read_loop(self) -> None:", 1)[1].split(
        "def _handle_serial_text", 1
    )[0]
    assert "with self._serial_lock:" in read_loop
    assert "data = serial_port.read(64)" in read_loop
    assert (
        "with self._serial_lock:\n"
        "                        if self._serial is not serial_port:\n"
        "                            break\n"
        "                        data = serial_port.read(64)"
    ) not in read_loop
    assert "self._handle_serial_text(data)" in read_loop

    handle_text = text.split("def _handle_serial_text(self, data: bytes)", 1)[1].split(
        "def _handle_serial_line", 1
    )[0]
    assert "_ignore_serial_until" not in handle_text

    send_rpc = text.split("def _send_rpc_json", 1)[1].split(
        "def _wait_for_rpc_response", 1
    )[0]
    assert "for _attempt in range(3):" in send_rpc
    assert "self._send_rpc_bytes(line)" in send_rpc
