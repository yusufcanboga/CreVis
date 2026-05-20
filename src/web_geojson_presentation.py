"""Presentation-only GeoJSON helpers for the Flask map UI."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from math import isfinite, sqrt

from .astro_adapter import datetime_to_julian_day, sun_moon_state
from .geojson_exporter import normalize_lon_east_180


def prepare_web_map_geojson(
    feature_collection_geojson: dict[str, object],
    include_fill: bool = True,
    fill_source_collection_geojson: dict[str, object] | None = None,
    displayed_boundary: str | None = None,
) -> dict[str, object]:
    """Return a presentation-safe collection for the Leaflet UI."""

    collection = deepcopy(feature_collection_geojson)
    collection = add_sun_moon_position_features(collection)
    if include_fill:
        collection = add_visibility_fill_polygon(
            collection,
            fill_source_collection_geojson=fill_source_collection_geojson,
            displayed_boundary=displayed_boundary,
        )
    else:
        properties = dict(collection.get("properties", {}))
        properties["visibility_fill_polygon_added"] = False
        properties["total_feature_count"] = len(collection.get("features", []))
        collection["properties"] = properties

    return add_world_copy_features(collection)


def remove_floating_boundary_segments(feature_collection_geojson: dict[str, object]) -> dict[str, object]:
    """Deprecated no-op kept for compatibility with older tests/imports."""

    collection = deepcopy(feature_collection_geojson)
    _refresh_counts(collection, floating_segments_removed=0)
    return collection


def add_world_copy_features(
    feature_collection_geojson: dict[str, object],
    offsets: tuple[int, ...] = (-360, 0, 360),
) -> dict[str, object]:
    """Add presentation-only longitude-offset copies for Leaflet world wrap."""

    collection = deepcopy(feature_collection_geojson)
    features = collection.get("features", [])
    if not isinstance(features, list):
        return collection

    new_features = list(features)
    added = 0
    for feature in features:
        if not _should_world_copy(feature):
            continue
        for offset in offsets:
            if offset == 0:
                continue
            copied = _copy_feature_with_lon_offset(feature, float(offset))
            if copied is not None:
                new_features.append(copied)
                added += 1

    collection["features"] = new_features
    properties = dict(collection.get("properties", {}))
    properties["world_copy_offsets"] = [offset for offset in offsets if offset != 0]
    properties["world_copy_feature_count"] = added
    properties["total_feature_count"] = len(new_features)
    collection["properties"] = properties
    return collection


def add_visibility_fill_polygon(
    feature_collection_geojson: dict[str, object],
    fill_source_collection_geojson: dict[str, object] | None = None,
    displayed_boundary: str | None = None,
) -> dict[str, object]:
    """
    Add a visualization-only visibility fill polygon when it is safe to do so.

    The original features are preserved. If a safe ring cannot be derived, the
    input collection is returned as a deep copy without a fill feature.
    """

    collection = deepcopy(feature_collection_geojson)
    features = collection.get("features", [])
    if not isinstance(features, list):
        return collection
    properties = dict(collection.get("properties", {}))

    fill_source = "displayed_boundary"
    ring = None
    if fill_source_collection_geojson is not None:
        ring = build_fill_ring_from_standard_boundary_continuous(collection)
        if ring is not None:
            fill_source = "standard_boundary_continuous"
        else:
            ring = build_fill_ring_from_raw_visibility_limits(fill_source_collection_geojson)
            fill_source = "raw_visibility_limits"
    if ring is None:
        raw_ring = build_fill_ring_from_raw_visibility_limits(collection)
        if raw_ring is not None:
            ring = raw_ring
            fill_source = "raw_visibility_limits"
    if ring is None:
        ring = _ring_from_standard_boundary(features)
    if ring is None:
        fallback = build_display_envelope_fill(collection, displayed_boundary=displayed_boundary)
        if fallback is not None:
            features.insert(0, fallback)
            collection["features"] = features
            properties["visibility_fill_polygon_added"] = True
            properties["visibility_fill_polygon_fill_source"] = fallback["properties"]["fill_source"]
            properties["total_feature_count"] = len(features)
            collection["properties"] = properties
            return collection
    if not _safe_continuous_ring(ring):
        properties["visibility_fill_polygon_added"] = False
        properties["visibility_fill_polygon_skip_reason"] = "unsafe_dateline_geometry"
        properties["total_feature_count"] = len(features)
        collection["properties"] = properties
        return collection

    fill_feature = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [ring],
        },
        "properties": {
            "geometry_role": "visibility_fill_polygon",
            "visualization_only": True,
            "fill_source": fill_source,
            "displayed_boundary": displayed_boundary,
            "longitude_frame": (
                "local_unwrapped"
                if fill_source == "standard_boundary_continuous"
                else "geojson_normalized"
            ),
            "fill_fallback_reason": (
                "standard_boundary_continuous_failed"
                if fill_source == "raw_visibility_limits"
                and fill_source_collection_geojson is not None
                else None
            ),
            "note": "Derived from boundary features for map presentation",
        },
    }
    features.insert(0, fill_feature)
    collection["features"] = features
    properties["visibility_fill_polygon_added"] = True
    properties["total_feature_count"] = len(features)
    collection["properties"] = properties
    return collection


def build_display_envelope_fill(
    feature_collection_geojson: dict[str, object],
    displayed_boundary: str | None = None,
) -> dict[str, object] | None:
    """Build a coarse presentation fill from visible boundary extent."""

    points = _collect_boundary_points_for_display_fill(feature_collection_geojson)
    if len(points) < 2:
        return None
    if not _safe_point_extent(points):
        points = _largest_boundary_segment_points(feature_collection_geojson)
        if not points or not _safe_point_extent(points):
            return None

    ring = _build_lon_bin_envelope_ring(points)
    fill_source = "display_envelope_fallback"
    if ring is None:
        ring = _build_bbox_ring(points)
        fill_source = "display_bbox_fallback"
    if not _safe_continuous_ring(ring):
        return None
    return {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [ring],
        },
        "properties": {
            "geometry_role": "visibility_fill_polygon",
            "visualization_only": True,
            "fill_source": fill_source,
            "displayed_boundary": displayed_boundary,
            "longitude_frame": "local_unwrapped",
            "note": "Presentation fallback derived from visible boundary extent",
        },
    }


def add_sun_moon_position_features(feature_collection_geojson: dict[str, object]) -> dict[str, object]:
    """Add presentation-only Sun and Moon subpoint markers at first visibility."""

    collection = deepcopy(feature_collection_geojson)
    features = collection.get("features", [])
    if not isinstance(features, list):
        return collection

    marker = _first_visibility_marker(features)
    if marker is None:
        return collection
    time_utc = marker.get("properties", {}).get("time_utc")
    if not isinstance(time_utc, str):
        return collection

    try:
        dt_utc = datetime.fromisoformat(time_utc.replace("Z", "+00:00"))
        positions = sun_moon_subpoints(dt_utc)
    except Exception:
        return collection

    features.extend(
        [
            _position_feature(
                "sun_position",
                "Sun position",
                positions["sun_position"]["lon"],
                positions["sun_position"]["lat"],
                time_utc,
            ),
            _position_feature(
                "moon_position",
                "Moon position",
                positions["moon_position"]["lon"],
                positions["moon_position"]["lat"],
                time_utc,
            ),
        ]
    )
    collection["features"] = features
    properties = dict(collection.get("properties", {}))
    properties["sun_position"] = positions["sun_position"]
    properties["moon_position"] = positions["moon_position"]
    properties["sun_moon_position_time_utc"] = time_utc
    properties["total_feature_count"] = len(features)
    collection["properties"] = properties
    return collection


def sun_moon_subpoints(dt_utc: datetime) -> dict[str, dict[str, float]]:
    """Compute simple geocentric Sun/Moon subpoints for map markers."""

    state = sun_moon_state(dt_utc)
    gmst = _greenwich_sidereal_time_deg(dt_utc)
    return {
        "sun_position": {
            "lon": normalize_lon_east_180(float(state["sun_ra_deg"]) - gmst),
            "lat": float(state["sun_dec_deg"]),
        },
        "moon_position": {
            "lon": normalize_lon_east_180(float(state["moon_ra_deg"]) - gmst),
            "lat": float(state["moon_dec_deg"]),
        },
    }


def _should_world_copy(feature: dict[str, object]) -> bool:
    properties = feature.get("properties", {})
    role = str(properties.get("geometry_role", ""))
    if properties.get("world_copy") is True:
        return False
    if "diagnostic" in role or "debug" in role:
        return False
    if role in {
        "visibility_fill_polygon",
        "tangent_head_closure_local_frame_boundary_candidate",
        "dual_boundary_candidate",
        "clean_boundary_candidate",
        "boundary_perimeter_candidate",
        "dense_boundary_perimeter_candidate",
        "smooth_dense_boundary_candidate",
        "nose_cap_boundary_candidate",
        "multi_nose_cap_boundary_candidate",
        "boundary_construction_candidate",
    }:
        return True
    if "boundary" in role or "trajectory" in role or "limit" in role:
        geometry_type = feature.get("geometry", {}).get("type")
        return geometry_type in {"LineString", "MultiLineString", "Polygon", "MultiPolygon"}
    return False


def _copy_feature_with_lon_offset(
    feature: dict[str, object],
    offset: float,
) -> dict[str, object] | None:
    geometry = feature.get("geometry", {})
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if geometry_type not in {"Point", "LineString", "MultiLineString", "Polygon", "MultiPolygon"}:
        return None
    copied = deepcopy(feature)
    copied["geometry"]["coordinates"] = _offset_coordinates(coordinates, geometry_type, offset)
    properties = dict(copied.get("properties", {}))
    properties["world_copy"] = True
    properties["world_copy_offset"] = offset
    properties["visualization_only"] = True
    copied["properties"] = properties
    return copied


def _offset_coordinates(coordinates: object, geometry_type: str, offset: float) -> object:
    if geometry_type == "Point":
        return _offset_position(coordinates, offset)
    if geometry_type == "LineString":
        return [_offset_position(position, offset) for position in coordinates]
    if geometry_type == "MultiLineString":
        return [
            [_offset_position(position, offset) for position in line]
            for line in coordinates
        ]
    if geometry_type == "Polygon":
        return [
            [_offset_position(position, offset) for position in ring]
            for ring in coordinates
        ]
    if geometry_type == "MultiPolygon":
        return [
            [
                [_offset_position(position, offset) for position in ring]
                for ring in polygon
            ]
            for polygon in coordinates
        ]
    return coordinates


def _offset_position(position: object, offset: float) -> list[float]:
    values = list(position)
    values[0] = float(values[0]) + offset
    return values


def _ring_from_standard_boundary(features: list[dict[str, object]]) -> list[list[float]] | None:
    boundary_parts = []
    for feature in features:
        properties = feature.get("properties", {})
        if properties.get("geometry_role") != "tangent_head_closure_local_frame_boundary_candidate":
            continue
        geometry = feature.get("geometry", {})
        if geometry.get("type") != "LineString":
            continue
        coordinates = _coordinates_2d(geometry.get("coordinates", []))
        if coordinates:
            boundary_parts.append((int(properties.get("segment_index", 0)), coordinates))

    if not boundary_parts:
        return None
    if len(boundary_parts) != 1:
        return None
    ring = list(boundary_parts[0][1])
    if len(ring) < 3:
        return None
    return _close_ring(ring)


def build_fill_ring_from_raw_visibility_limits(
    feature_collection_geojson: dict[str, object],
) -> list[list[float]] | None:
    """Build a presentation fill ring from raw dual-boundary upper/lower lines."""

    features = feature_collection_geojson.get("features", [])
    if not isinstance(features, list):
        return None
    return _ring_from_raw_limits(features)


def unwrap_line_coordinates(
    coordinates: list[list[float]],
    reference_lon: float | None = None,
) -> list[list[float]]:
    """Unwrap a LineString into a continuous longitude frame."""

    if not coordinates:
        return []
    unwrapped: list[list[float]] = []
    previous_lon = float(reference_lon) if reference_lon is not None else float(coordinates[0][0])
    for index, coordinate in enumerate(coordinates):
        lon = float(coordinate[0])
        lat = float(coordinate[1])
        if index == 0 and reference_lon is None:
            candidate = lon
        else:
            candidate = lon
            while candidate - previous_lon > 180.0:
                candidate -= 360.0
            while candidate - previous_lon < -180.0:
                candidate += 360.0
        unwrapped.append([candidate, lat])
        previous_lon = candidate
    return unwrapped


def build_fill_ring_from_standard_boundary_continuous(
    feature_collection_geojson: dict[str, object],
) -> list[list[float]] | None:
    """Try to derive a fill ring from standard boundary in local longitude space."""

    features = feature_collection_geojson.get("features", [])
    if not isinstance(features, list):
        return None
    segments = []
    for feature in features:
        properties = feature.get("properties", {})
        if properties.get("geometry_role") != "tangent_head_closure_local_frame_boundary_candidate":
            continue
        if properties.get("world_copy") is True:
            continue
        geometry = feature.get("geometry", {})
        if geometry.get("type") != "LineString":
            continue
        coordinates = _coordinates_2d(geometry.get("coordinates", []))
        if len(coordinates) >= 2:
            segments.append(unwrap_line_coordinates(coordinates))

    if not segments:
        return None
    path = _join_unwrapped_segments(segments)
    if path is None or len(path) < 3:
        return None
    ring = _close_ring(_dedupe_adjacent(path))
    if _safe_continuous_ring(ring):
        return ring
    return None


def _join_unwrapped_segments(segments: list[list[list[float]]]) -> list[list[float]] | None:
    remaining = [list(segment) for segment in segments if len(segment) >= 2]
    if not remaining:
        return None
    path = remaining.pop(0)
    while remaining:
        best_index = None
        best_points = None
        best_distance = None
        for index, segment in enumerate(remaining):
            candidates = [
                _align_segment_to_lon(segment, path[-1][0]),
                list(reversed(_align_segment_to_lon(segment, path[-1][0]))),
            ]
            for candidate in candidates:
                distance = _point_distance(path[-1], candidate[0])
                if best_distance is None or distance < best_distance:
                    best_distance = distance
                    best_index = index
                    best_points = candidate
        if best_index is None or best_points is None:
            return None
        if best_distance is not None and best_distance > 80.0:
            return None
        path.extend(best_points[1:] if path[-1] == best_points[0] else best_points)
        remaining.pop(best_index)
    return path


def _align_segment_to_lon(segment: list[list[float]], reference_lon: float) -> list[list[float]]:
    aligned = []
    shift = 0.0
    first_lon = float(segment[0][0])
    while first_lon + shift - reference_lon > 180.0:
        shift -= 360.0
    while first_lon + shift - reference_lon < -180.0:
        shift += 360.0
    for lon, lat in segment:
        aligned.append([float(lon) + shift, float(lat)])
    return aligned


def _safe_continuous_ring(ring: list[list[float]] | None) -> bool:
    if ring is None or len(ring) < 4:
        return False
    lons = [float(point[0]) for point in ring]
    lats = [float(point[1]) for point in ring]
    if max(lons) - min(lons) > 360.0:
        return False
    if max(lats) - min(lats) > 170.0:
        return False
    for lon, lat in ring:
        if not isfinite(lon) or not isfinite(lat):
            return False
        if lat < -90.0 or lat > 90.0:
            return False
    for previous, current in zip(ring, ring[1:]):
        jump = abs(float(current[0]) - float(previous[0]))
        if jump > 180.0 and jump < 359.999:
            return False
    return _shoelace_area(ring) > 1e-6


def _collect_boundary_points_for_display_fill(
    feature_collection_geojson: dict[str, object],
) -> list[list[float]]:
    features = feature_collection_geojson.get("features", [])
    if not isinstance(features, list):
        return []
    points: list[list[float]] = []
    for feature in features:
        properties = feature.get("properties", {})
        role = str(properties.get("geometry_role", ""))
        if properties.get("world_copy") is True:
            continue
        if "diagnostic" in role or "debug" in role:
            continue
        if role not in {
            "tangent_head_closure_local_frame_boundary_candidate",
            "dual_boundary_candidate",
        } and "boundary" not in role:
            continue
        geometry = feature.get("geometry", {})
        geometry_type = geometry.get("type")
        if geometry_type == "LineString":
            points.extend(_coordinates_2d(geometry.get("coordinates", [])))
        elif geometry_type == "MultiLineString":
            for line in geometry.get("coordinates", []):
                points.extend(_coordinates_2d(line))
    return points


def _largest_boundary_segment_points(
    feature_collection_geojson: dict[str, object],
) -> list[list[float]]:
    features = feature_collection_geojson.get("features", [])
    if not isinstance(features, list):
        return []
    best: list[list[float]] = []
    best_length = 0.0
    for feature in features:
        properties = feature.get("properties", {})
        role = str(properties.get("geometry_role", ""))
        if properties.get("world_copy") is True or "diagnostic" in role or "debug" in role:
            continue
        if role not in {
            "tangent_head_closure_local_frame_boundary_candidate",
            "dual_boundary_candidate",
        } and "boundary" not in role:
            continue
        geometry = feature.get("geometry", {})
        if geometry.get("type") != "LineString":
            continue
        coordinates = _coordinates_2d(geometry.get("coordinates", []))
        length = _path_length(coordinates)
        if length > best_length:
            best = coordinates
            best_length = length
    return best


def _safe_point_extent(points: list[list[float]]) -> bool:
    if not points:
        return False
    lons = [float(point[0]) for point in points]
    lats = [float(point[1]) for point in points]
    if max(lons) - min(lons) > 360.0:
        return False
    if max(lats) - min(lats) > 170.0:
        return False
    return all(isfinite(lon) and isfinite(lat) for lon, lat in points)


def _build_lon_bin_envelope_ring(
    points: list[list[float]],
    bin_count: int = 28,
) -> list[list[float]] | None:
    if len(points) < 6:
        return None
    lons = [float(point[0]) for point in points]
    lats = [float(point[1]) for point in points]
    min_lon = min(lons)
    max_lon = max(lons)
    min_lat = min(lats)
    max_lat = max(lats)
    lon_span = max_lon - min_lon
    lat_span = max_lat - min_lat
    if lon_span <= 0.0 or lat_span <= 0.0:
        return None
    bins: list[list[float]] = [[] for _ in range(bin_count)]
    for lon, lat in points:
        index = min(bin_count - 1, int(((float(lon) - min_lon) / lon_span) * bin_count))
        bins[index].append(float(lat))

    upper = []
    lower = []
    lat_padding = min(8.0, max(0.75, lat_span * 0.08))
    for index, lat_values in enumerate(bins):
        if not lat_values:
            continue
        center_lon = min_lon + ((index + 0.5) / bin_count) * lon_span
        upper.append([center_lon, max(lat_values) + lat_padding])
        lower.append([center_lon, min(lat_values) - lat_padding])
    if len(upper) < 3 or len(lower) < 3:
        return None
    return _close_ring(upper + list(reversed(lower)))


def _build_bbox_ring(points: list[list[float]]) -> list[list[float]] | None:
    lons = [float(point[0]) for point in points]
    lats = [float(point[1]) for point in points]
    min_lon = min(lons)
    max_lon = max(lons)
    min_lat = min(lats)
    max_lat = max(lats)
    lat_span = max_lat - min_lat
    if lat_span <= 0.0:
        return None
    lon_padding = 0.0
    lat_padding = min(8.0, max(1.0, lat_span * 0.10))
    return _close_ring(
        [
            [-180.0 + lon_padding, max_lat + lat_padding],
            [180.0 - lon_padding, max_lat + lat_padding],
            [180.0 - lon_padding, min_lat - lat_padding],
            [-180.0 + lon_padding, min_lat - lat_padding],
        ]
    )


def _minimal_span_points(points: list[list[float]]) -> list[list[float]]:
    if not points:
        return []
    variants = []
    for offset_negative in (False, True):
        adjusted = []
        for lon, lat in points:
            candidate_lon = float(lon)
            if offset_negative and candidate_lon < 0.0:
                candidate_lon += 360.0
            adjusted.append([candidate_lon, float(lat)])
        lons = [point[0] for point in adjusted]
        variants.append((max(lons) - min(lons), adjusted))
    return min(variants, key=lambda item: item[0])[1]


def _dedupe_adjacent(points: list[list[float]]) -> list[list[float]]:
    deduped = []
    for point in points:
        if not deduped or deduped[-1] != point:
            deduped.append(point)
    return deduped


def _point_distance(a: list[float], b: list[float]) -> float:
    return sqrt((float(a[0]) - float(b[0])) ** 2 + (float(a[1]) - float(b[1])) ** 2)


def _shoelace_area(ring: list[list[float]]) -> float:
    area = 0.0
    for previous, current in zip(ring, ring[1:]):
        area += float(previous[0]) * float(current[1])
        area -= float(current[0]) * float(previous[1])
    return abs(area) / 2.0


def _ring_from_raw_limits(features: list[dict[str, object]]) -> list[list[float]] | None:
    upper_parts: list[tuple[int, list[list[float]]]] = []
    lower_parts: list[tuple[int, list[list[float]]]] = []
    for feature in features:
        properties = feature.get("properties", {})
        if properties.get("geometry_role") != "dual_boundary_candidate":
            continue
        geometry = feature.get("geometry", {})
        if geometry.get("type") != "LineString":
            continue
        coordinates = _coordinates_2d(geometry.get("coordinates", []))
        if not coordinates:
            continue
        segment_index = int(properties.get("segment_index", 0))
        if properties.get("boundary_role") == "upper_lat2":
            upper_parts.append((segment_index, coordinates))
        elif properties.get("boundary_role") == "lower_lat1":
            lower_parts.append((segment_index, coordinates))

    if not upper_parts or not lower_parts:
        return None

    pair = _best_overlapping_segment_pair(upper_parts, lower_parts)
    if pair is None:
        return None
    upper, lower = pair
    upper = unwrap_line_coordinates(upper)
    lower = _align_segment_to_lon(unwrap_line_coordinates(lower), upper[0][0])
    if len(upper) < 2 or len(lower) < 2:
        return None
    ring = _close_ring(list(upper) + list(reversed(lower)))
    if not _safe_continuous_ring(ring):
        return None
    return ring


def _best_overlapping_segment_pair(
    upper_parts: list[tuple[int, list[list[float]]]],
    lower_parts: list[tuple[int, list[list[float]]]],
) -> tuple[list[list[float]], list[list[float]]] | None:
    best_pair = None
    best_score = None
    for _upper_index, upper in upper_parts:
        for _lower_index, lower in lower_parts:
            if len(upper) < 2 or len(lower) < 2:
                continue
            upper_range = _lon_range(upper)
            lower_range = _lon_range(lower)
            overlap = max(
                0.0,
                min(upper_range[1], lower_range[1])
                - max(upper_range[0], lower_range[0]),
            )
            centroid_gap = abs(_centroid_lon(upper) - _centroid_lon(lower))
            length_score = _path_length(upper) + _path_length(lower)
            score = (-overlap, centroid_gap, -length_score)
            if best_score is None or score < best_score:
                best_score = score
                best_pair = (upper, lower)
    return best_pair


def _features_by_role(features: list[dict[str, object]], role: str) -> list[dict[str, object]]:
    return [
        feature
        for feature in features
        if feature.get("properties", {}).get("geometry_role") == role
    ]


def _longest_feature(features: list[dict[str, object]]) -> dict[str, object]:
    return max(
        features,
        key=lambda feature: _path_length(
            _coordinates_2d(feature.get("geometry", {}).get("coordinates", []))
        ),
    )


def _path_length(coordinates: list[list[float]]) -> float:
    total = 0.0
    for previous, current in zip(coordinates, coordinates[1:]):
        total += sqrt(
            (float(current[0]) - float(previous[0])) ** 2
            + (float(current[1]) - float(previous[1])) ** 2
        )
    return total


def _lon_range(coordinates: list[list[float]]) -> tuple[float, float]:
    lons = [float(coordinate[0]) for coordinate in coordinates]
    return min(lons), max(lons)


def _centroid_lon(coordinates: list[list[float]]) -> float:
    return sum(float(coordinate[0]) for coordinate in coordinates) / len(coordinates)


def _first_visibility_marker(features: list[dict[str, object]]) -> dict[str, object] | None:
    for feature in features:
        if feature.get("properties", {}).get("geometry_role") == "first_visibility_marker":
            return feature
    return None


def _position_feature(
    role: str,
    label: str,
    lon: float,
    lat: float,
    time_utc: str,
) -> dict[str, object]:
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [lon, lat],
        },
        "properties": {
            "geometry_role": role,
            "label": label,
            "time_utc": time_utc,
            "visualization_only": True,
        },
    }


def _greenwich_sidereal_time_deg(dt_utc: datetime) -> float:
    jd = datetime_to_julian_day(dt_utc)
    t = (jd - 2451545.0) / 36525.0
    gmst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t * t
        - (t * t * t) / 38710000.0
    )
    return gmst % 360.0


def _coordinates_2d(coordinates: object) -> list[list[float]]:
    clean: list[list[float]] = []
    if not isinstance(coordinates, list):
        return clean
    for coordinate in coordinates:
        if not isinstance(coordinate, (list, tuple)) or len(coordinate) < 2:
            return []
        lon = float(coordinate[0])
        lat = float(coordinate[1])
        if not isfinite(lon) or not isfinite(lat):
            return []
        clean.append([lon, lat])
    return clean


def _close_ring(coordinates: list[list[float]]) -> list[list[float]]:
    if not coordinates:
        return coordinates
    if coordinates[0] != coordinates[-1]:
        coordinates = list(coordinates) + [list(coordinates[0])]
    return coordinates


def _safe_ring(ring: list[list[float]] | None) -> bool:
    if ring is None or len(ring) < 4:
        return False
    for lon, lat in ring:
        if not isfinite(lon) or not isfinite(lat):
            return False
        if lon < -180.0 or lon > 180.0 or lat < -90.0 or lat > 90.0:
            return False
    for previous, current in zip(ring, ring[1:]):
        if abs(float(current[0]) - float(previous[0])) > 180.0:
            return False
    return True


def _refresh_counts(collection: dict[str, object], floating_segments_removed: int = 0) -> None:
    properties = dict(collection.get("properties", {}))
    properties["floating_boundary_segments_removed"] = floating_segments_removed
    properties["total_feature_count"] = len(collection.get("features", []))
    collection["properties"] = properties
