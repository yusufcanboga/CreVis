"""Small GeoJSON helpers for section point/line exports."""

from __future__ import annotations


LEGACY_AS_EAST = "legacy-as-east"
LEGACY_WEST_POSITIVE = "legacy-west-positive"
EAST_POSITIVE = "east-positive"


def normalize_lon_east_180(lon_deg: float) -> float:
    return ((lon_deg + 180.0) % 360.0) - 180.0


def legacy_lon_west360_to_geojson_east180(lon_west_360: float) -> float:
    return normalize_lon_east_180(-lon_west_360)


def legacy_lon_to_geojson_lon(
    lon_legacy: float,
    convention: str = LEGACY_AS_EAST,
) -> float:
    if convention == LEGACY_AS_EAST:
        return normalize_lon_east_180(lon_legacy)
    if convention == LEGACY_WEST_POSITIVE:
        return legacy_lon_west360_to_geojson_east180(lon_legacy)
    raise ValueError(f"Unknown longitude convention: {convention}")


def lon360_to_180(lon_deg_360: float) -> float:
    return normalize_lon_east_180(lon_deg_360)


def point_feature(
    lon_deg_360: float,
    lat_deg: float,
    properties: dict[str, object],
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [_to_geojson_lon(lon_deg_360, longitude_convention), lat_deg],
        },
        "properties": dict(properties),
    }


def line_feature(
    points_lonlat_360: list[tuple[float, float]],
    properties: dict[str, object],
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [_to_geojson_lon(lon_deg_360, longitude_convention), lat_deg]
                for lon_deg_360, lat_deg in points_lonlat_360
            ],
        },
        "properties": dict(properties),
    }


def unwrap_lon_sequence(lons_360: list[float]) -> list[float]:
    """Return a continuous longitude sequence with minimum adjacent jumps."""

    if not lons_360:
        return []

    unwrapped = [float(lons_360[0])]
    for lon in lons_360[1:]:
        candidate = float(lon)
        previous = unwrapped[-1]
        while candidate - previous > 180.0:
            candidate -= 360.0
        while candidate - previous < -180.0:
            candidate += 360.0
        unwrapped.append(candidate)
    return unwrapped


def split_line_at_dateline(points_lonlat: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """Split continuous lon/lat points into dateline-safe line segments."""

    if len(points_lonlat) <= 1:
        return [points_lonlat]

    segments: list[list[tuple[float, float]]] = [[_wrap_point(points_lonlat[0])]]
    previous_lon, previous_lat = points_lonlat[0]

    for current_lon, current_lat in points_lonlat[1:]:
        boundary = _crossed_dateline_boundary(previous_lon, current_lon)
        if boundary is None:
            segments[-1].append(_wrap_point((current_lon, current_lat)))
        else:
            fraction = (boundary - previous_lon) / (current_lon - previous_lon)
            crossing_lat = previous_lat + fraction * (current_lat - previous_lat)
            if current_lon > previous_lon:
                segment_end = 180.0
                next_start = -180.0
            else:
                segment_end = -180.0
                next_start = 180.0
            segments[-1].append((segment_end, crossing_lat))
            segments.append([(next_start, crossing_lat), _wrap_point((current_lon, current_lat))])
        previous_lon, previous_lat = current_lon, current_lat

    return [segment for segment in segments if len(segment) >= 2]


def line_features_dateline_safe(
    points_lonlat_360: list[tuple[float, float]],
    properties: dict[str, object],
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    """Build one or more LineString features after longitude unwrapping."""

    if len(points_lonlat_360) < 2:
        return []

    east_lons = [
        _to_geojson_lon(lon, longitude_convention)
        for lon, _lat in points_lonlat_360
    ]
    unwrapped_lons = unwrap_lon_sequence(east_lons)
    continuous_points = [
        (lon, lat)
        for lon, (_original_lon, lat) in zip(unwrapped_lons, points_lonlat_360)
    ]
    segments = split_line_at_dateline(continuous_points)
    features = []
    for index, segment in enumerate(segments):
        segment_properties = dict(properties)
        segment_properties["segment_index"] = index
        segment_properties["segment_count"] = len(segments)
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lon, lat in segment],
                },
                "properties": segment_properties,
            }
        )
    return features


def line_features_dateline_safe_from_east_points(
    points_lonlat_east: list[tuple[float, float]],
    properties: dict[str, object],
) -> list[dict[str, object]]:
    """Build LineString features from already east-positive lon/lat points."""

    if len(points_lonlat_east) < 2:
        return []

    unwrapped_lons = unwrap_lon_sequence([lon for lon, _lat in points_lonlat_east])
    continuous_points = [
        (lon, lat)
        for lon, (_original_lon, lat) in zip(unwrapped_lons, points_lonlat_east)
    ]
    segments = split_line_at_dateline(continuous_points)
    features = []
    for index, segment in enumerate(segments):
        segment_properties = dict(properties)
        segment_properties["segment_index"] = index
        segment_properties["segment_count"] = len(segments)
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lon, lat in segment],
                },
                "properties": segment_properties,
            }
        )
    return features


def feature_collection(features: list[dict[str, object]]) -> dict[str, object]:
    return {"type": "FeatureCollection", "features": list(features)}


def max_linestring_longitude_jump(feature_collection_geojson: dict[str, object]) -> float:
    max_jump = 0.0
    for feature in feature_collection_geojson.get("features", []):
        geometry = feature.get("geometry", {})
        if geometry.get("type") != "LineString":
            continue
        coordinates = geometry.get("coordinates", [])
        for previous, current in zip(coordinates, coordinates[1:]):
            max_jump = max(max_jump, abs(float(current[0]) - float(previous[0])))
    return max_jump


def _wrap_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    return normalize_lon_east_180(lon), lat


def _to_geojson_lon(lon: float, longitude_convention: str) -> float:
    if longitude_convention == EAST_POSITIVE:
        return normalize_lon_east_180(lon)
    return legacy_lon_to_geojson_lon(lon, longitude_convention)


def _crossed_dateline_boundary(previous_lon: float, current_lon: float) -> float | None:
    low = min(previous_lon, current_lon)
    high = max(previous_lon, current_lon)
    start_index = int((low - 180.0) // 360.0)
    end_index = int((high - 180.0) // 360.0)
    for index in range(start_index, end_index + 2):
        boundary = 180.0 + 360.0 * index
        if low < boundary < high:
            return boundary
    return None
