from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "agv_slam" / "slam_orchestrator_node.py"


def _function_body(name: str) -> str:
    text = SOURCE.read_text(encoding="utf-8")
    match = re.search(rf"    def {name}\(.*?\):\n(.*?)(?=\n    def |\n\n\ndef )", text, re.S)
    assert match, f"missing function {name}"
    return match.group(1)


def test_start_mapping_replaces_localization_before_spawning_mapping():
    body = _function_body("_on_start_mapping")

    assert 'self._mode == "mapping"' in body
    assert "self._kill_running(timeout=4.0)" in body
    assert body.index("self._kill_running(timeout=4.0)") < body.index("self._spawn(")
    assert body.index("nav_stop_ok = self._call_trigger") < body.index("self._spawn(")
