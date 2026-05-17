from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def test_api_node_declares_http_parameters_and_starts_server():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert 'declare_parameter("host", "0.0.0.0")' in text
    assert 'declare_parameter("port", 8080)' in text
    assert "ApiHttpServer" in text
    assert "self._server.start()" in text
    assert 'int(self.get_parameter("port").value)' in text
    assert 'bearer_token=str(self.get_parameter("bearer_token").value)' in text


def test_api_node_main_shutdown_covers_construction_failures():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert "node = None" in text
    assert "finally:" in text
    assert "if node is not None:" in text
    assert "node.destroy_node()" in text
    assert "rclpy.shutdown()" in text


def test_api_node_destroy_node_always_tears_down_ros_node():
    text = (ROOT / "src/agv_api/agv_api/api_node.py").read_text(encoding="utf-8")
    assert "def destroy_node(self):" in text
    assert "try:" in text
    assert "finally:" in text
    assert 'getattr(self, "_server", None)' in text
    assert "if server is not None:" in text
    assert "server.stop()" in text
    assert "super().destroy_node()" in text


def test_bringup_includes_agv_api_launch():
    text = (ROOT / "src/agv_bringup/launch/agv_full.launch.py").read_text(encoding="utf-8")
    assert "FindPackageShare('agv_api')" in text
    assert "'api.launch.py'" in text


def test_bringup_declares_agv_api_runtime_dependency():
    text = (ROOT / "src/agv_bringup/package.xml").read_text(encoding="utf-8")
    assert "<exec_depend>agv_api</exec_depend>" in text
