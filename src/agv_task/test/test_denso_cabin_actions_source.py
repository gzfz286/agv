from pathlib import Path
import re


DISPATCHER = Path("src/agv_task/src/action_dispatcher.cpp")
TASKS = Path("src/agv_task/config/tasks.yaml")


def test_action_dispatcher_routes_denso_custom_actions_to_mcu_rpc():
    text = DISPATCHER.read_text(encoding="utf-8", errors="ignore")
    assert "denso.sequence.pickup" in text
    assert "denso.sequence.unload" in text
    assert "denso.slot.roll" in text
    assert "\"cmd\":\"rpc\"" in text
    assert "\"device\":\"sequence\"" in text


def test_tasks_yaml_contains_denso_navigation_point_actions():
    text = TASKS.read_text(encoding="utf-8", errors="ignore")
    assert "denso.sequence.pickup" in text
    assert "denso.sequence.unload" in text
    assert "targetCabin" in text or "sourceCabin" in text


def test_sound_cue_stays_noop_instead_of_denso_dispatch():
    text = DISPATCHER.read_text(encoding="utf-8", errors="ignore")
    match = re.search(
        r"case A::TYPE_SOUND_CUE:(.*?)case A::TYPE_CUSTOM:",
        text,
        re.S,
    )
    assert match, "TYPE_SOUND_CUE should have its own block before TYPE_CUSTOM"
    body = match.group(1)
    assert 'cb(true, "no-op")' in body
    assert "break;" in body
    assert "sendRawMcuJson" not in body
    assert "denso.sequence" not in body
