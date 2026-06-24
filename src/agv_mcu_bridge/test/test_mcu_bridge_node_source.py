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
    assert "_send_rpc_request" in text


def test_mcu_rpc_logs_request_and_response_for_field_debugging():
    text = SOURCE.read_text(encoding="utf-8")
    handler = text.split("def _on_mcu_rpc(self, request, response):", 1)[1].split(
        "def _read_hardware_config", 1
    )[0]

    assert "mcu_rpc request" in handler
    assert "json.dumps(" in handler
    assert "request_payload" in handler
    assert "mcu_rpc response" in handler
    assert "success={ok}" in handler
    assert "detail={detail}" in handler


def test_mcu_bridge_ignores_mcu_tof_events_outside_rpc_response_queue():
    text = SOURCE.read_text(encoding="utf-8")

    assert "try_parse_tof_event(payload)" in text
    assert "TofSafetyState" not in text
    assert "_publish_tof_event" not in text
    assert "ignoring MCU TOF event" in text
    assert "return" in text.split("try_parse_tof_event(payload)", 1)[1].split(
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
    handle_end = text.index("    def _publish_estop_event", handle_start)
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


def test_mcu_rpc_gives_config_get_extra_time_for_long_json_response():
    text = SOURCE.read_text(encoding="utf-8")
    handler = text.split("def _on_mcu_rpc(self, request, response):", 1)[1].split(
        "def _read_hardware_config", 1
    )[0]

    assert 'request_payload.get("device") == "config"' in handler
    assert 'request_payload.get("op") == "get"' in handler
    assert "timeout_sec=3.0" in handler


def test_mcu_rpc_ignores_unmatched_ack_before_current_response():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _rpc_response_matches_request" in text
    matcher = text.split("def _rpc_response_matches_request", 1)[1].split(
        "def _send_rpc_request", 1
    )[0]
    assert 'payload_type == "cfg"' in matcher
    assert 'request_payload.get("device") == "config"' in matcher
    assert 'request_payload.get("op") == "get"' in matcher
    assert 'response.get("device") == request_payload.get("device")' in matcher
    assert 'response.get("op") == request_payload.get("op")' in matcher

    send_request = text.split("def _send_rpc_request", 1)[1].split(
        "def _send_steps", 1
    )[0]
    assert "request_payload: dict | None = None" in send_request
    assert "candidate = self._rpc_responses.pop(0)" in send_request
    assert "self._rpc_response_matches_request(request_payload, candidate)" in send_request
    assert "ignoring unmatched MCU RPC response" in send_request

    send_json = text.split("def _send_rpc_json", 1)[1].split(
        "def _send_hardware_config_bundle", 1
    )[0]
    assert "self._send_rpc_request(line, timeout_sec, payload)" in send_json


def test_mcu_rpc_treats_laser_read_all_with_distances_as_usable_response():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _rpc_response_has_laser_distances" in text
    helper = text.split("def _rpc_response_has_laser_distances", 1)[1].split(
        "def _send_rpc_request", 1
    )[0]
    assert 'request_payload.get("device") == "sensor"' in helper
    assert 'request_payload.get("op") in {"read_all", "laser_read_all"}' in helper
    assert 'isinstance(response.get("laser_mm"), list)' in helper

    send_json = text.split("def _send_rpc_json", 1)[1].split(
        "def _send_hardware_config_bundle", 1
    )[0]
    assert "has_laser_distances = self._rpc_response_has_laser_distances(payload, response)" in send_json
    assert "ok = bool(response.get(\"ok\", False)) or has_laser_distances" in send_json
    assert 'detail = "partial laser read"' in send_json


def test_mcu_rpc_gives_config_writes_enough_time_for_busy_lower_board():
    text = SOURCE.read_text(encoding="utf-8")

    assert "def _timeout_for_rpc_payload(self, request_payload: dict) -> float:" in text
    helper = text.split(
        "def _timeout_for_rpc_payload(self, request_payload: dict) -> float:", 1
    )[1].split(
        "def _on_mcu_rpc", 1
    )[0]

    assert 'request_payload.get("device") == "config"' in helper
    assert '"set"' in helper
    assert '"save"' in helper
    assert "return 20.0" in helper

    handler = text.split("def _on_mcu_rpc(self, request, response):", 1)[1].split(
        "def _read_hardware_config", 1
    )[0]
    assert "timeout_sec=self._timeout_for_rpc_payload(request_payload)" in handler


def test_mcu_rpc_pauses_background_reader_before_sync_ack_read():
    text = SOURCE.read_text(encoding="utf-8")

    assert "self._rpc_active = False" in text
    assert "self._serial_reader_busy = False" in text
    assert "self._serial_condition = threading.Condition(self._serial_lock)" in text

    assert "def _send_rpc_request" in text
    rpc_send = text.split(
        "def _send_rpc_request", 1
    )[1].split(
        "def _send_steps", 1
    )[0]
    assert "with self._serial_lock:" in rpc_send
    assert "self._rpc_active = True" in rpc_send
    assert "while self._serial_reader_busy:" in rpc_send
    assert "self._serial_condition.wait" in rpc_send
    assert "self._line_buffer.clear()" in rpc_send
    assert "serial_port.reset_input_buffer()" in rpc_send
    assert "time.sleep(0.05)" in rpc_send
    assert rpc_send.count("serial_port.reset_input_buffer()") >= 2
    assert "serial_port.write(frame)" in rpc_send
    assert "serial_port.flush()" in rpc_send
    assert "data = serial_port.read(64)" in rpc_send
    assert "self._handle_serial_text(data)" in rpc_send
    assert "candidate = self._rpc_responses.pop(0)" in rpc_send
    assert "self._rpc_response_matches_request(request_payload, candidate)" in rpc_send
    assert "self._rpc_active = False" in rpc_send
    assert "self._serial_condition.notify_all()" in rpc_send

    read_loop = text.split("def _read_loop(self) -> None:", 1)[1].split(
        "def _handle_serial_text", 1
    )[0]
    assert "if self._rpc_active:" in read_loop
    assert "self._serial_reader_busy = True" in read_loop
    assert "self._serial_reader_busy = False" in read_loop
    assert "self._serial_condition.notify_all()" in read_loop
    assert (
        "with self._serial_lock:\n"
        "                        if self._serial is not serial_port:\n"
        "                            break\n"
        "                        data = serial_port.read(64)"
    ) not in read_loop
    assert "data = serial_port.read(64)" in read_loop
    assert "self._handle_serial_text(data)" in read_loop

    handle_text = text.split("def _handle_serial_text(self, data: bytes)", 1)[1].split(
        "def _handle_serial_line", 1
    )[0]
    assert "_ignore_serial_until" not in handle_text

    send_rpc = text.split("def _send_rpc_json", 1)[1].split(
        "def _send_rpc_request", 1
    )[0]
    assert "for _attempt in range(3):" in send_rpc
    assert "self._send_rpc_request(line, timeout_sec, payload)" in send_rpc
    assert "_wait_for_rpc_response" not in send_rpc
