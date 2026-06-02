from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "src" / "action_dispatcher.cpp"
ROOT = Path(__file__).resolve().parents[3]


def _case_body(source: str, case_name: str) -> str:
    match = re.search(
        rf"case A::{case_name}:(.*?)(?=\n\s*case A::|\n\s*default:|\n\s*\}})",
        source,
        re.S,
    )
    assert match, f"missing {case_name} case"
    return match.group(1)


def test_push_out_passes_pusher_id_to_mcu_command():
    source = SOURCE.read_text(encoding="utf-8")
    body = _case_body(source, "TYPE_PUSH_OUT")

    assert 'extractNumber(a.params_json, "pusher_id", 1)' in body
    assert "sendMcu(C::CMD_PUSH," in body
    assert "sendMcu(C::CMD_PUSH, 0" not in body


def test_retract_passes_pusher_id_to_mcu_command():
    source = SOURCE.read_text(encoding="utf-8")
    body = _case_body(source, "TYPE_RETRACT")

    assert 'extractNumber(a.params_json, "pusher_id", 1)' in body
    assert "sendMcu(C::CMD_RETRACT," in body
    assert "sendMcu(C::CMD_RETRACT, 0" not in body


def test_aux_push_passes_pusher_id_to_mcu_command():
    source = SOURCE.read_text(encoding="utf-8")
    body = _case_body(source, "TYPE_AUX_PUSH")

    assert 'extractNumber(a.params_json, "pusher_id", 1)' in body
    assert "sendMcu(C::CMD_AUX_PUSH," in body
    assert "sendMcu(C::CMD_AUX_PUSH, 0" not in body


def test_aux_in_passes_pusher_id_to_mcu_command():
    source = SOURCE.read_text(encoding="utf-8")
    body = _case_body(source, "TYPE_AUX_IN")

    assert 'extractNumber(a.params_json, "pusher_id", 1)' in body
    assert "sendMcu(C::CMD_AUX_IN," in body
    assert "sendMcu(C::CMD_AUX_IN, 0" not in body


def test_move_relative_action_publishes_cmd_vel_and_stops():
    msg = (ROOT / "src/agv_msgs/msg/Action.msg").read_text(encoding="utf-8")
    source = SOURCE.read_text(encoding="utf-8")

    assert "TYPE_MOVE_RELATIVE" in msg
    assert "distance_m" in source
    assert "speed_mps" in source
    assert "pub_cmdvel_->publish(stop)" in source


def test_open_loop_motion_enters_navigation_safety_chain():
    source = SOURCE.read_text(encoding="utf-8")

    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel_nav", 10)' in source
    assert 'create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10)' not in source
