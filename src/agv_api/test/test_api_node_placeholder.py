from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_api_node_placeholder_was_replaced_by_ros2_node():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert "class AgvApiNode" in text
    assert "raise SystemExit" not in text
