from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "src" / "task_loader.cpp"


def test_task_loader_maps_auxiliary_pusher_action_strings():
    source = SOURCE.read_text(encoding="utf-8")

    assert 'if (s == "aux_push")' in source
    assert "return A::TYPE_AUX_PUSH" in source
    assert 'if (s == "aux_in")' in source
    assert "return A::TYPE_AUX_IN" in source


def test_task_loader_uses_semantic_node_id_when_present():
    source = SOURCE.read_text(encoding="utf-8")

    assert 'wn["semantic_node_id"]' in source
    assert 'wn["route_node_id"]' in source
    assert "wp.name = semantic_node_id" in source
