"""Diagnostic GeoJSON features for first-visibility head geometry."""

from __future__ import annotations

import math

from .geojson_exporter import (
    LEGACY_AS_EAST,
    legacy_lon_to_geojson_lon,
    line_features_dateline_safe,
    line_features_dateline_safe_from_east_points,
    point_feature,
    unwrap_lon_sequence,
)


def select_head_sections(
    sections: list[dict[str, object]],
    count: int = 4,
) -> list[dict[str, object]]:
    """Return the first count dense sections, or all available sections."""

    if count < 1:
        raise ValueError("count must be at least 1")
    return list(sections[:count])


def build_head_diagnostic_features(
    sections: list[dict[str, object]],
    count: int = 4,
    longitude_convention: str = LEGACY_AS_EAST,
    include_head_tangents: bool = False,
) -> list[dict[str, object]]:
    """Build diagnostic features for the local section0 head geometry."""

    selected = select_head_sections(sections, count)
    if not selected:
        return []

    features: list[dict[str, object]] = []
    features.extend(_point_features(selected, longitude_convention))
    features.extend(_branch_polyline_features(selected, longitude_convention))
    features.extend(_triplet_features(selected, longitude_convention))
    if include_head_tangents:
        features.extend(_tangent_features(selected, longitude_convention))
    features.append(
        point_feature(
            float(selected[0]["lon0_deg_360"]),
            float(selected[0]["lat0_deg"]),
            {
                "geometry_role": "first_visibility_marker",
                "source": "dense_legacy_sections",
                "section_index": selected[0]["index"],
                "time_utc": _format_time(selected[0]),
            },
            longitude_convention=longitude_convention,
        )
    )
    return features


def _point_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for ordinal, section in enumerate(sections):
        for branch, lon_key, lat_key in _BRANCHES:
            features.append(
                point_feature(
                    float(section[lon_key]),
                    float(section[lat_key]),
                    {
                        "geometry_role": "head_diagnostic_point",
                        "section_index": section["index"],
                        "branch": branch,
                        "point_role": "section0_anchor" if ordinal == 0 else "sectionN_sample",
                        "time_utc": _format_time(section),
                        "source": "dense_legacy_sections",
                        "longitude_convention": longitude_convention,
                        "experimental": True,
                    },
                    longitude_convention=longitude_convention,
                )
            )
    return features


def _branch_polyline_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    section_range = _section_range(sections)
    for branch, lon_key, lat_key in _BRANCHES:
        features.extend(
            line_features_dateline_safe(
                [(float(section[lon_key]), float(section[lat_key])) for section in sections],
                {
                    "geometry_role": "head_diagnostic_polyline",
                    "branch": branch,
                    "section_range": section_range,
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _triplet_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for section in sections:
        features.extend(
            line_features_dateline_safe(
                [
                    (float(section["lon2_deg_360"]), float(section["lat2_deg"])),
                    (float(section["lon0_deg_360"]), float(section["lat0_deg"])),
                    (float(section["lon1_deg_360"]), float(section["lat1_deg"])),
                ],
                {
                    "geometry_role": "head_diagnostic_triplet",
                    "section_index": section["index"],
                    "path": "upper_center_lower",
                    "time_utc": _format_time(section),
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _tangent_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    if len(sections) < 2:
        return []

    base_width = max(
        _distance(
            _east_point(sections[0], "lon2_deg_360", "lat2_deg", longitude_convention),
            _east_point(sections[0], "lon1_deg_360", "lat1_deg", longitude_convention),
        ),
        1e-9,
    )
    tangent_length = base_width * 0.5
    features = []
    for branch, lon_key, lat_key in _BRANCHES:
        p0, p1 = _aligned_head_pair(sections, lon_key, lat_key, longitude_convention)
        direction = _normalize((p0[0] - p1[0], p0[1] - p1[1]))
        end = (
            p0[0] + direction[0] * tangent_length,
            _clamp_lat(p0[1] + direction[1] * tangent_length),
        )
        features.extend(
            line_features_dateline_safe_from_east_points(
                [p0, end],
                {
                    "geometry_role": "head_diagnostic_tangent",
                    "branch": branch,
                    "section_index": sections[0]["index"],
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
            )
        )
    return features


def _aligned_head_pair(
    sections: list[dict[str, object]],
    lon_key: str,
    lat_key: str,
    longitude_convention: str,
) -> tuple[tuple[float, float], tuple[float, float]]:
    lons = unwrap_lon_sequence(
        [
            legacy_lon_to_geojson_lon(float(sections[0][lon_key]), longitude_convention),
            legacy_lon_to_geojson_lon(float(sections[1][lon_key]), longitude_convention),
        ]
    )
    return (lons[0], float(sections[0][lat_key])), (lons[1], float(sections[1][lat_key]))


def _east_point(
    section: dict[str, object],
    lon_key: str,
    lat_key: str,
    longitude_convention: str,
) -> tuple[float, float]:
    return (
        legacy_lon_to_geojson_lon(float(section[lon_key]), longitude_convention),
        float(section[lat_key]),
    )


def _normalize(vector: tuple[float, float]) -> tuple[float, float]:
    x, y = vector
    length = math.hypot(x, y)
    if not math.isfinite(length) or length == 0.0:
        return 0.0, 0.0
    return x / length, y / length


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clamp_lat(lat: float) -> float:
    if not math.isfinite(lat):
        raise ValueError("latitude must be finite")
    return max(-90.0, min(90.0, lat))


def _format_time(section: dict[str, object]) -> str:
    value = section["time_utc"]
    return value.isoformat().replace("+00:00", "Z")


def _section_range(sections: list[dict[str, object]]) -> str:
    return f"{sections[0]['index']}..{sections[-1]['index']}"


_BRANCHES = (
    ("upper_lat2", "lon2_deg_360", "lat2_deg"),
    ("center_lat0", "lon0_deg_360", "lat0_deg"),
    ("lower_lat1", "lon1_deg_360", "lat1_deg"),
)
