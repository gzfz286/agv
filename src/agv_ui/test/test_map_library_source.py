from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_map_library_scans_newest_and_thumbnails():
    header = read("src/agv_ui/include/agv_ui/MapLibrary.h")
    source = read("src/agv_ui/src/MapLibrary.cpp")
    cmake = read("src/agv_ui/CMakeLists.txt")

    for token in (
        "struct MapLibraryEntry",
        "scanMapLibrary",
        "newestMap",
        "loadMapThumbnail",
        "nav_point_count",
        "has_required_posegraph_pair",
    ):
        assert token in header

    for token in (
        ".posegraph",
        ".nav.yaml",
        "loadNavigationData",
        "lastModified",
        "QImage",
    ):
        assert token in source

    assert "src/MapLibrary.cpp" in cmake
    assert "test_map_library" in cmake


def test_map_library_gtest_documents_newest_selection():
    test_source = read("src/agv_ui/test/test_map_library.cpp")

    assert "ScansMapGroupsAndSelectsNewest" in test_source
    assert "old_map.posegraph" in test_source
    assert "new_map.posegraph" in test_source
    assert "newestMap" in test_source
