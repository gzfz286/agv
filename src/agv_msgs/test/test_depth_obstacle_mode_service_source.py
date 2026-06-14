from pathlib import Path


PKG = Path(__file__).resolve().parents[1]


def test_depth_obstacle_mode_service_is_declared_and_built():
    srv = (PKG / "srv" / "SetDepthObstacleMode.srv").read_text(encoding="utf-8")
    cmake = (PKG / "CMakeLists.txt").read_text(encoding="utf-8")

    assert "string mode" in srv
    assert "---" in srv
    assert "bool success" in srv
    assert "string message" in srv
    assert "string mode" in srv
    assert "srv/SetDepthObstacleMode.srv" in cmake
