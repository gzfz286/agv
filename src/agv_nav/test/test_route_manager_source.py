from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "agv_nav"
MSGS = ROOT / "agv_msgs"


def test_plan_route_service_is_declared_in_agv_msgs():
    srv = MSGS / "srv" / "PlanRoute.srv"
    cmake = (MSGS / "CMakeLists.txt").read_text(encoding="utf-8")

    text = srv.read_text(encoding="utf-8")
    assert "string map_id" in text
    assert "string start_id" in text
    assert "string goal_id" in text
    assert "string route_json" in text
    assert "srv/PlanRoute.srv" in cmake


def test_route_manager_is_registered_and_launched_with_semantic_map():
    setup = (PKG / "setup.py").read_text(encoding="utf-8")
    launch = (PKG / "launch" / "nav.launch.py").read_text(encoding="utf-8")
    package_xml = (PKG / "package.xml").read_text(encoding="utf-8")

    assert "route_manager_node = agv_nav.route_manager_node:main" in setup
    assert "executable='route_manager_node'" in launch
    assert "semantic_map.yaml" in launch
    assert "semantic_map_file" in launch
    assert "<exec_depend>python3-yaml</exec_depend>" in package_xml


def test_route_manager_node_exposes_plan_route_service_and_status_topics():
    text = (PKG / "agv_nav" / "route_manager_node.py").read_text(encoding="utf-8")

    assert "PlanRoute" in text
    assert '"plan_route"' in text
    assert "route_manager/status" in text
    assert "route_manager/latest_route" in text
    assert "route_to_dict" in text


def test_route_manager_exposes_reload_semantic_map_service():
    text = (PKG / "agv_nav" / "route_manager_node.py").read_text(encoding="utf-8")

    assert "from std_srvs.srv import Trigger" in text
    assert 'create_service(Trigger, "reload_semantic_map"' in text
    assert "def _on_reload_semantic_map" in text
    assert "self._load_map()" in text
    assert "response.success = self._semantic_map is not None" in text
    assert "semantic map reloaded" in text


def test_route_manager_can_follow_ui_active_semantic_map_marker():
    text = (PKG / "agv_nav" / "route_manager_node.py").read_text(encoding="utf-8")

    assert "active_semantic_map_marker" in text
    assert ".active_semantic_map" in text
    assert "def _resolve_semantic_map_file" in text
    assert "marker.read_text" in text
    assert "self._semantic_map_file = self._resolve_semantic_map_file()" in text


def test_route_manager_uses_python_rclpy_logger_formatting():
    text = (PKG / "agv_nav" / "route_manager_node.py").read_text(encoding="utf-8")

    assert 'get_logger().info("loaded semantic map %s' not in text
    assert 'get_logger().error("failed to load semantic map: %s"' not in text


def test_default_semantic_map_models_routes_zones_and_docking_points():
    text = (PKG / "config" / "semantic_map.yaml").read_text(encoding="utf-8")

    assert "route_nodes:" in text
    assert "route_edges:" in text
    assert "forbidden" in text
    assert "speed_limit" in text
    assert "passing" in text
    assert "dock_points:" in text
    assert "bidirectional:" in text
