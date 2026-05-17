from pathlib import Path


BRIDGE = Path("src/agv_mcu_bridge/agv_mcu_bridge/mcu_bridge_node.py")
DISPATCHER = Path("src/agv_task/src/action_dispatcher.cpp")


def _on_command_body() -> str:
    text = BRIDGE.read_text(encoding="utf-8")
    start = text.index("    def _on_command")
    end = text.index("    def _on_estop", start)
    return text[start:end]


def test_cmd_raw_parses_payload_for_json_rpc():
    body = _on_command_body()
    raw_idx = body.index("elif msg.command == McuCommand.CMD_RAW:")
    assert "json.loads" in body[raw_idx:]
    assert "decode(" in body[raw_idx:]
    assert 'get("cmd") == "rpc"' in body[raw_idx:] or "get('cmd') == 'rpc'" in body[raw_idx:]


def test_cmd_raw_json_rpc_waits_for_send_rpc_json_ack():
    body = _on_command_body()
    raw_idx = body.index("elif msg.command == McuCommand.CMD_RAW:")
    rpc_check_idx = body.index('get("cmd") == "rpc"', raw_idx)
    send_rpc_idx = body.index("self._send_rpc_json", rpc_check_idx)
    queued_idx = body.index("raw bytes queued", raw_idx)
    assert rpc_check_idx < send_rpc_idx < queued_idx
    assert "ok, _payload, detail = self._send_rpc_json" in body[raw_idx:]


def test_cmd_raw_non_rpc_bytes_keep_queued_semantics():
    body = _on_command_body()
    raw_idx = body.index("elif msg.command == McuCommand.CMD_RAW:")
    queued_idx = body.index("raw bytes queued", raw_idx)
    send_bytes_idx = body.index("self._send_bytes(payload)", raw_idx)
    assert send_bytes_idx < queued_idx
    assert '"serial offline"' in body[queued_idx:]


def test_mcu_response_sequence_and_status_are_preserved():
    body = _on_command_body()
    assert "response = McuResponse()" in body
    assert "response.sequence = msg.sequence" in body
    assert "response.command = msg.command" in body
    assert "response.success = ok" in body
    assert "response.detail = detail" in body
    assert "self._pub_response.publish(response)" in body


def test_agv_task_denso_cmd_raw_is_now_backed_by_bridge_rpc_ack():
    dispatcher = DISPATCHER.read_text(encoding="utf-8", errors="ignore")
    bridge_body = _on_command_body()
    assert "sendRawMcuJson" in dispatcher
    assert "agv_msgs::msg::McuCommand::CMD_RAW" in dispatcher
    assert 'out << R"({"cmd":"rpc","device":")"' in dispatcher
    assert "pending_cb_" in dispatcher
    assert "onMcuResponse" in dispatcher
    assert 'get("cmd") == "rpc"' in bridge_body
    assert "self._send_rpc_json" in bridge_body
