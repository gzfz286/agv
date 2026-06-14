from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agv_nav.semantic_filter_masks import (
    MaskBuildConfig,
    build_semantic_filter_masks,
    load_pgm_pixels,
)


def _write_pgm(path: Path, width: int, height: int, value: int = 0) -> None:
    rows = [" ".join(str(value) for _ in range(width)) for _ in range(height)]
    path.write_text(f"P2\n{width} {height}\n255\n" + "\n".join(rows) + "\n", encoding="ascii")


def test_semantic_zones_generate_keepout_and_absolute_speed_masks(tmp_path):
    map_image = tmp_path / "factory.pgm"
    _write_pgm(map_image, width=10, height=10)
    map_yaml = tmp_path / "factory.yaml"
    map_yaml.write_text(
        yaml.safe_dump(
            {
                "image": str(map_image),
                "resolution": 1.0,
                "origin": [0.0, 0.0, 0.0],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    semantic = {
        "version": 1,
        "map_id": "factory",
        "route_nodes": [
            {"id": "home", "pose": {"x": 0.5, "y": 0.5, "theta": 0.0}},
            {"id": "dock", "pose": {"x": 7.5, "y": 0.5, "theta": 0.0}},
        ],
        "route_edges": [
            {
                "id": "home_to_dock",
                "from": "home",
                "to": "dock",
                "distance_m": 7.0,
                "max_speed_mps": 0.18,
                "enabled": True,
                "bidirectional": True,
            }
        ],
        "zones": [
            {
                "id": "no_go",
                "type": "forbidden",
                "polygon": [[2.0, 2.0], [4.0, 2.0], [4.0, 4.0], [2.0, 4.0]],
            },
            {
                "id": "dock_slow",
                "type": "speed_limit",
                "max_speed_mps": 0.08,
                "polygon": [[6.0, 0.0], [9.0, 0.0], [9.0, 2.0], [6.0, 2.0]],
            },
        ],
    }

    result = build_semantic_filter_masks(
        semantic,
        map_yaml,
        tmp_path / "generated",
        MaskBuildConfig(speed_resolution_mps=0.01, route_corridor_width_m=1.0),
    )

    keepout = load_pgm_pixels(result.keepout_pgm)
    speed = load_pgm_pixels(result.speed_pgm)

    # World cell (2.5, 2.5) is inside the forbidden polygon.
    assert keepout.value_at_grid(2, 2) == 100
    # World cell (0.5, 0.5) is outside forbidden polygons.
    assert keepout.value_at_grid(0, 0) == 0

    # Line corridor speed is 0.18 m/s unless a slower zone overrides it.
    assert speed.value_at_grid(3, 0) == 18
    # Slow zone wins over route edge speed.
    assert speed.value_at_grid(7, 0) == 8
    # No restriction outside lines and speed-limit zones: 1.00 m/s is above
    # the controller cap, so the speed filter does not pin Nav2 to 0 m/s.
    assert speed.value_at_grid(0, 7) == 100

    keepout_yaml = yaml.safe_load(result.keepout_yaml.read_text(encoding="utf-8"))
    speed_yaml = yaml.safe_load(result.speed_yaml.read_text(encoding="utf-8"))
    assert keepout_yaml["mode"] == "raw"
    assert speed_yaml["mode"] == "raw"
    assert keepout_yaml["origin"] == [0.0, 0.0, 0.0]
    assert speed_yaml["resolution"] == 1.0


def test_empty_speed_mask_defaults_to_unrestricted_speed(tmp_path):
    map_image = tmp_path / "empty.pgm"
    _write_pgm(map_image, width=4, height=3)
    map_yaml = tmp_path / "empty.yaml"
    map_yaml.write_text(
        yaml.safe_dump(
            {
                "image": str(map_image),
                "resolution": 1.0,
                "origin": [0.0, 0.0, 0.0],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    semantic = {
        "version": 1,
        "map_id": "empty",
        "route_nodes": [],
        "route_edges": [],
        "zones": [],
    }

    result = build_semantic_filter_masks(semantic, map_yaml, tmp_path / "generated")
    speed = load_pgm_pixels(result.speed_pgm)

    assert all(
        speed.value_at_grid(x, y) == 100
        for y in range(speed.height)
        for x in range(speed.width)
    )
