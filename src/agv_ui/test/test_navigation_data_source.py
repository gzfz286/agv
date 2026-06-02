from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_navigation_data_api_and_yaml_contract_are_present():
    header = read("src/agv_ui/include/agv_ui/NavigationData.h")
    source = read("src/agv_ui/src/NavigationData.cpp")
    cmake = read("src/agv_ui/CMakeLists.txt")

    for token in (
        "struct MapNavigationData",
        "struct SemanticMapData",
        "struct SemanticRouteNode",
        "struct SemanticRouteEdge",
        "struct SemanticZone",
        "start_point_id",
        "loadNavigationData",
        "saveNavigationData",
        "loadSemanticMapData",
        "saveSemanticMapData",
        "isStartPoseWithinTolerance",
        "buildDeliveryTask",
        "buildCruiseTask",
        "semantic_node_id",
    ):
        assert token in header

    for token in (
        '"start_point_id"',
        '"nav_points"',
        '"semantic_node_id"',
        '"arrival_actions"',
        '"route_nodes"',
        '"route_edges"',
        '"zones"',
        '"dock_points"',
        "YAML::LoadFile",
        "YAML::Emitter",
        "parseSemanticRouteNode",
        "emitSemanticRouteEdge",
        "TYPE_OPEN_DOOR",
        "TYPE_AUX_PUSH",
        "TYPE_AUX_IN",
        '"aux_push"',
        '"aux_in"',
    ):
        assert token in source

    assert "find_package(yaml-cpp REQUIRED)" in cmake
    assert "src/NavigationData.cpp" in cmake
    assert "test_navigation_data" in cmake


def test_navigation_data_gtest_covers_start_and_task_generation():
    test_source = read("src/agv_ui/test/test_navigation_data.cpp")

    assert "SavesAndLoadsStartPointAndRoutes" in test_source
    assert "SavesAndLoadsSemanticRouteMap" in test_source
    assert "ChecksStartToleranceByDistanceAndYaw" in test_source
    assert "BuildsDeliveryAndCruiseTasks" in test_source
    assert "np_start" in test_source
    assert "np_601" in test_source
    assert "route_601" in test_source
    assert "route_nodes" in test_source
    assert "dock_slow_zone" in test_source
    assert "aux_push" in test_source
    assert "TYPE_AUX_PUSH" in test_source
    assert "pusher_id" in test_source
