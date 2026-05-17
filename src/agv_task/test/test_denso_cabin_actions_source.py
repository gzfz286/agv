from pathlib import Path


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
