from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .semantic_map_core import RouteEdge, RouteNode, parse_semantic_map


@dataclass(frozen=True)
class StaticMapInfo:
    yaml_path: Path
    image_path: Path
    width: int
    height: int
    resolution: float
    origin_x: float
    origin_y: float
    origin_yaw: float


@dataclass(frozen=True)
class MaskBuildConfig:
    speed_resolution_mps: float = 0.01
    route_corridor_width_m: float = 0.60
    unrestricted_speed_mps: float = 1.0


@dataclass(frozen=True)
class SemanticFilterMaskResult:
    keepout_pgm: Path
    keepout_yaml: Path
    speed_pgm: Path
    speed_yaml: Path


@dataclass(frozen=True)
class PgmPixels:
    width: int
    height: int
    # rows are stored in OccupancyGrid/world orientation: rows[y][x], y=0 at map origin.
    rows: tuple[tuple[int, ...], ...]

    def value_at_grid(self, x: int, y: int) -> int:
        return self.rows[y][x]


def build_semantic_filter_masks(
    semantic_data: dict[str, Any],
    static_map_yaml: str | Path,
    output_dir: str | Path,
    config: MaskBuildConfig | None = None,
) -> SemanticFilterMaskResult:
    cfg = config or MaskBuildConfig()
    static_map = load_static_map_info(static_map_yaml)
    semantic_map = parse_semantic_map(semantic_data)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    keepout_rows = [[0 for _ in range(static_map.width)] for _ in range(static_map.height)]
    unrestricted_speed = _encode_speed(cfg.unrestricted_speed_mps, cfg)
    speed_rows = [
        [unrestricted_speed for _ in range(static_map.width)]
        for _ in range(static_map.height)
    ]

    for zone in semantic_map.zones.values():
        if len(zone.polygon) < 3:
            continue
        if zone.type == "forbidden":
            _fill_polygon(keepout_rows, static_map, zone.polygon, 100)
        elif zone.max_speed_mps is not None:
            _fill_polygon(
                speed_rows,
                static_map,
                zone.polygon,
                _encode_speed(zone.max_speed_mps, cfg),
                combine_min_nonzero=True,
            )

    for edge in semantic_map.edges.values():
        if not edge.enabled or edge.max_speed_mps is None:
            continue
        from_node = semantic_map.nodes.get(edge.from_id)
        to_node = semantic_map.nodes.get(edge.to_id)
        if from_node is None or to_node is None:
            continue
        _fill_route_corridor(
            speed_rows,
            static_map,
            from_node,
            to_node,
            edge,
            max(0.0, cfg.route_corridor_width_m),
            _encode_speed(edge.max_speed_mps, cfg),
        )

    map_id = semantic_map.map_id or static_map.yaml_path.stem
    keepout_pgm = output / f"{map_id}_keepout_filter.pgm"
    keepout_yaml = output / f"{map_id}_keepout_filter.yaml"
    speed_pgm = output / f"{map_id}_speed_filter.pgm"
    speed_yaml = output / f"{map_id}_speed_filter.yaml"

    write_pgm(keepout_pgm, keepout_rows)
    write_pgm(speed_pgm, speed_rows)
    _write_mask_yaml(keepout_yaml, keepout_pgm, static_map)
    _write_mask_yaml(speed_yaml, speed_pgm, static_map)

    return SemanticFilterMaskResult(
        keepout_pgm=keepout_pgm,
        keepout_yaml=keepout_yaml,
        speed_pgm=speed_pgm,
        speed_yaml=speed_yaml,
    )


def load_static_map_info(path: str | Path) -> StaticMapInfo:
    yaml_path = Path(path).expanduser()
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    image_path = Path(str(data.get("image", ""))).expanduser()
    if not image_path.is_absolute():
        image_path = yaml_path.parent / image_path
    width, height = read_pgm_size(image_path)
    origin = data.get("origin", [0.0, 0.0, 0.0])
    origin_yaw = float(origin[2]) if len(origin) >= 3 else 0.0
    if abs(origin_yaw) > 1e-9:
        raise ValueError("semantic filter masks require map YAML origin yaw to be 0.0")
    return StaticMapInfo(
        yaml_path=yaml_path,
        image_path=image_path,
        width=width,
        height=height,
        resolution=float(data.get("resolution", 0.05)),
        origin_x=float(origin[0]) if len(origin) >= 1 else 0.0,
        origin_y=float(origin[1]) if len(origin) >= 2 else 0.0,
        origin_yaw=origin_yaw,
    )


def read_pgm_size(path: str | Path) -> tuple[int, int]:
    pixels = load_pgm_pixels(path)
    return pixels.width, pixels.height


def load_pgm_pixels(path: str | Path) -> PgmPixels:
    pgm_path = Path(path)
    raw = pgm_path.read_bytes()
    tokens, data_offset = _pgm_header_tokens(raw)
    if len(tokens) < 4 or tokens[0] not in ("P2", "P5"):
        raise ValueError(f"unsupported PGM file: {pgm_path}")
    magic = tokens[0]
    width = int(tokens[1])
    height = int(tokens[2])
    max_value = int(tokens[3])
    if width <= 0 or height <= 0 or max_value <= 0:
        raise ValueError(f"invalid PGM geometry: {pgm_path}")

    if magic == "P2":
        values = [int(token) for token in raw[data_offset:].decode("ascii").split()]
    else:
        values = list(raw[data_offset : data_offset + width * height])
    if len(values) < width * height:
        raise ValueError(f"PGM data shorter than expected: {pgm_path}")

    image_rows = [
        values[row * width : (row + 1) * width]
        for row in range(height)
    ]
    grid_rows = tuple(tuple(int(v) for v in row) for row in reversed(image_rows))
    return PgmPixels(width=width, height=height, rows=grid_rows)


def write_pgm(path: str | Path, rows: list[list[int]]) -> None:
    pgm_path = Path(path)
    pgm_path.parent.mkdir(parents=True, exist_ok=True)
    height = len(rows)
    width = len(rows[0]) if height else 0
    with pgm_path.open("w", encoding="ascii", newline="\n") as handle:
        handle.write(f"P2\n{width} {height}\n100\n")
        for row in reversed(rows):
            handle.write(" ".join(str(max(0, min(100, int(value)))) for value in row))
            handle.write("\n")


def _pgm_header_tokens(raw: bytes) -> tuple[list[str], int]:
    tokens: list[str] = []
    index = 0
    while index < len(raw) and len(tokens) < 4:
        while index < len(raw) and chr(raw[index]).isspace():
            index += 1
        if index < len(raw) and raw[index] == ord("#"):
            while index < len(raw) and raw[index] not in (10, 13):
                index += 1
            continue
        start = index
        while index < len(raw) and not chr(raw[index]).isspace():
            index += 1
        if start != index:
            tokens.append(raw[start:index].decode("ascii"))
    while index < len(raw) and chr(raw[index]).isspace():
        index += 1
    return tokens, index


def _write_mask_yaml(path: Path, image_path: Path, static_map: StaticMapInfo) -> None:
    data = {
        "image": image_path.name,
        "mode": "raw",
        "resolution": static_map.resolution,
        "origin": [static_map.origin_x, static_map.origin_y, 0.0],
        "negate": 0,
        "occupied_thresh": 1.0,
        "free_thresh": 0.0,
    }
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _fill_polygon(
    rows: list[list[int]],
    static_map: StaticMapInfo,
    polygon: tuple[tuple[float, float], ...],
    value: int,
    *,
    combine_min_nonzero: bool = False,
) -> None:
    for y in range(static_map.height):
        for x in range(static_map.width):
            wx, wy = _grid_center_to_world(static_map, x, y)
            if _point_in_polygon(wx, wy, polygon):
                _set_cell(rows, x, y, value, combine_min_nonzero=combine_min_nonzero)


def _fill_route_corridor(
    rows: list[list[int]],
    static_map: StaticMapInfo,
    from_node: RouteNode,
    to_node: RouteNode,
    edge: RouteEdge,
    corridor_width_m: float,
    value: int,
) -> None:
    del edge
    radius = max(static_map.resolution * 0.5, corridor_width_m * 0.5)
    ax, ay = from_node.pose.x, from_node.pose.y
    bx, by = to_node.pose.x, to_node.pose.y
    for y in range(static_map.height):
        for x in range(static_map.width):
            wx, wy = _grid_center_to_world(static_map, x, y)
            if _point_to_segment_distance(wx, wy, ax, ay, bx, by) <= radius:
                _set_cell(rows, x, y, value, combine_min_nonzero=True)


def _grid_center_to_world(static_map: StaticMapInfo, x: int, y: int) -> tuple[float, float]:
    return (
        static_map.origin_x + (x + 0.5) * static_map.resolution,
        static_map.origin_y + (y + 0.5) * static_map.resolution,
    )


def _point_in_polygon(x: float, y: float, polygon: tuple[tuple[float, float], ...]) -> bool:
    inside = False
    j = len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        intersects = (yi > y) != (yj > y)
        if intersects:
            x_at_y = (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi
            if x < x_at_y:
                inside = not inside
        j = i
    return inside


def _point_to_segment_distance(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    dx = bx - ax
    dy = by - ay
    length_sq = dx * dx + dy * dy
    if length_sq <= 1e-12:
        return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return ((px - proj_x) ** 2 + (py - proj_y) ** 2) ** 0.5


def _encode_speed(speed_mps: float, config: MaskBuildConfig) -> int:
    if speed_mps <= 0.0:
        return 0
    resolution = max(0.001, config.speed_resolution_mps)
    return max(1, min(100, int(round(speed_mps / resolution))))


def _set_cell(
    rows: list[list[int]],
    x: int,
    y: int,
    value: int,
    *,
    combine_min_nonzero: bool,
) -> None:
    if not combine_min_nonzero or rows[y][x] == 0:
        rows[y][x] = value
    elif value > 0:
        rows[y][x] = min(rows[y][x], value)
