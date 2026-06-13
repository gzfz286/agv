from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
LAUNCH = PKG / "launch" / "navigation_with_depth_avoidance.launch.py"
PARAMS = PKG / "config" / "nav2_params.yaml"
ORCHESTRATOR = PKG / "agv_nav" / "nav_orchestrator_node.py"
PACKAGE = PKG / "package.xml"


def test_nav2_launch_wires_keepout_and_speed_filter_servers():
    source = LAUNCH.read_text(encoding="utf-8")

    assert "keepout_mask_yaml" in source
    assert "speed_mask_yaml" in source
    assert "nav2_map_server" in source
    assert "map_server" in source
    assert "costmap_filter_info_server" in source
    assert "keepout_filter_mask_server" in source
    assert "speed_filter_mask_server" in source
    assert "keepout_costmap_filter_info_server" in source
    assert "speed_costmap_filter_info_server" in source
    assert "'keepout_filter_mask_server'" in source
    assert "'speed_filter_mask_server'" in source
    assert "'keepout_costmap_filter_info_server'" in source
    assert "'speed_costmap_filter_info_server'" in source


def test_filter_info_servers_publish_absolute_mask_topics():
    source = LAUNCH.read_text(encoding="utf-8")

    assert "'mask_topic': '/keepout_filter_mask'" in source
    assert "'mask_topic': '/speed_filter_mask'" in source


def test_nav2_params_enable_keepout_and_absolute_speed_filters():
    text = PARAMS.read_text(encoding="utf-8")

    assert 'filters: ["keepout_filter", "speed_filter"]' in text
    assert 'plugin: "nav2_costmap_2d::KeepoutFilter"' in text
    assert 'plugin: "nav2_costmap_2d::SpeedFilter"' in text
    assert 'filter_info_topic: "/keepout_costmap_filter_info"' in text
    assert 'filter_info_topic: "/speed_costmap_filter_info"' in text
    assert 'speed_limit_topic: "/speed_limit"' in text
    assert "controller_server:" in text
    assert 'speed_limit_topic: "/speed_limit"' in text


def test_nav_orchestrator_generates_semantic_filter_masks_before_starting_nav2():
    source = ORCHESTRATOR.read_text(encoding="utf-8")

    assert "build_semantic_filter_masks" in source
    assert "semantic_map_file" in source
    assert "active_static_map_marker" in source
    assert "keepout_mask_yaml:=" in source
    assert "speed_mask_yaml:=" in source


def test_nav_package_declares_filter_runtime_dependencies():
    package = PACKAGE.read_text(encoding="utf-8")

    assert "<exec_depend>nav2_map_server</exec_depend>" in package
