from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "agv_slam" / "slam_orchestrator_node.py"


def _function_body(name: str) -> str:
    text = SOURCE.read_text(encoding="utf-8")
    match = re.search(rf"    def {name}\(.*?\):\n(.*?)(?=\n    def |\n\n\ndef )", text, re.S)
    assert match, f"missing function {name}"
    return match.group(1)


def test_start_mapping_stops_navigation_before_releasing_wheels():
    body = _function_body("_on_start_mapping")

    assert '_call_trigger("/stop_navigation"' in body
    assert "_set_wheel_enable(False)" in body
    assert body.index('_call_trigger("/stop_navigation"') < body.index(
        "_set_wheel_enable(False)"
    )


def test_stop_mapping_keeps_wheels_released_for_manual_push():
    body = _function_body("_on_stop_mapping")

    assert "_set_wheel_enable(False)" in body
    assert "wheels released" in body
