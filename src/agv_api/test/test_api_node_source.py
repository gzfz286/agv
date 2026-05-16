from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_api_node_declares_http_parameters_and_starts_server():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert 'declare_parameter("host", "0.0.0.0")' in text
    assert 'declare_parameter("port", 8080)' in text
    assert "ApiHttpServer" in text
    assert "self._server.start()" in text


def test_bringup_includes_agv_api_launch():
    text = (ROOT / "src/agv_bringup/launch/agv_full.launch.py").read_text(encoding="utf-8")
    assert "FindPackageShare('agv_api')" in text
    assert "'api.launch.py'" in text
