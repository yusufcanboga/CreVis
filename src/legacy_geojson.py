"""Export AY_ALGORITMA-style legacy sections as simple GeoJSON."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from .dense_legacy_sections import build_dense_legacy_sections
from .adaptive_apex_sections import (
    DEFAULT_APEX_MINUTES,
    build_adaptive_apex_offsets_minutes,
    generate_adaptive_apex_sections,
)
from .geojson_exporter import (
    feature_collection,
    LEGACY_AS_EAST,
    LEGACY_WEST_POSITIVE,
    line_feature,
    line_features_dateline_safe,
    line_features_dateline_safe_from_east_points,
    max_linestring_longitude_jump,
    normalize_lon_east_180,
    point_feature,
    legacy_lon_to_geojson_lon,
    unwrap_lon_sequence,
)
from .legacy_sections import build_legacy_sections
from .reference_first_visibility import find_first_visibility_by_elongation_threshold
from .smooth_boundary import densify_polyline
from .nose_cap import build_multi_section_nose_cap, build_parabolic_nose_cap
from .parabolic_envelope import build_parabolic_envelope_points
from .apex_closure import (
    estimate_apex_from_upper_lower,
    estimate_tangent_from_tail,
    quadratic_or_cubic_apex_cap,
)
from .head_cap import build_rounded_head_cap
from .soft_head import build_soft_head_cap, estimate_soft_head_point
from .local_head_cap import build_local_head_cap
from .tangent_head_closure import build_tangent_head_closure
from .parabola_boundary import build_parabola_sample_grid
from .parabola_envelope import build_parabola_envelope_boundary
from .head_diagnostic import build_head_diagnostic_features
from .local_longitude_frame import (
    max_adjacent_lon_jump as local_max_adjacent_lon_jump,
    normalize_lon_180,
    unwrap_sections_for_local_head,
)
from .visibility_separator_diagnostic import (
    build_separator_diagnostic_grid,
    build_vertical_scan_diagnostic,
)
from .cumulative_mask_diagnostic import (
    build_cumulative_mask_diagnostic,
    cell_polygon_coordinates,
)
from .parabola_fit_diagnostic import build_parabola_fit_diagnostic_features
from .tangent_head_closure_local_frame import build_tangent_head_closure_local_frame
from .tangent_head_presets import (
    TANGENT_HEAD_LOCAL_FRAME_PRESETS,
    get_tangent_head_local_frame_preset,
)

BOUNDARY_CONSTRUCTIONS = (
    "existing-perimeter",
    "forward-perimeter",
    "upper-only",
    "center-only",
    "lower-only",
    "upper-center-lower-trajectories",
    "section-envelope",
)


def build_section_points_geojson(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    features = []
    for section in sections:
        for role in ("lat2", "lat0", "lat1"):
            suffix = role[-1]
            features.append(
                point_feature(
                    float(section[f"lon{suffix}_deg_360"]),
                    float(section[f"{role}_deg"]),
                    _base_properties(section)
                    | {
                        "point_role": role,
                    },
                    longitude_convention=longitude_convention,
                )
            )
    return features


def build_section_lines_geojson(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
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
                _base_properties(section)
                | {
                    "geometry_role": "section_triplet_line",
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def build_boundary_skeleton_geojson(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    trajectories = [
        ("lat2_upper", "lat2_deg", "lon2_deg_360"),
        ("lat0_center", "lat0_deg", "lon0_deg_360"),
        ("lat1_lower", "lat1_deg", "lon1_deg_360"),
    ]
    features = []
    for trajectory_role, lat_key, lon_key in trajectories:
        points = [
            (float(section[lon_key]), float(section[lat_key]))
            for section in sections
        ]
        features.extend(
            line_features_dateline_safe(
                points,
                {
                    "geometry_role": "boundary_skeleton",
                    "trajectory_role": trajectory_role,
                    "section_count": len(sections),
                    "source": "legacy_sections",
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def build_legacy_geojson(
    conjunction_dt_utc: datetime,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    sections = build_legacy_sections(conjunction_dt_utc)
    return build_debug_sections_geojson(sections, longitude_convention=longitude_convention)


def build_debug_sections_geojson(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    features = []
    point_features = build_section_points_geojson(sections, longitude_convention)
    section_line_features = build_section_lines_geojson(sections, longitude_convention)
    skeleton_features = build_boundary_skeleton_geojson(sections, longitude_convention)
    features.extend(point_features)
    features.extend(section_line_features)
    features.extend(skeleton_features)
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "point_feature_count": len(point_features),
        "section_triplet_line_count": len(section_line_features),
        "boundary_skeleton_feature_count": len(skeleton_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
    }
    return collection


def build_clean_boundary_geojson(
    sections: list[dict[str, object]],
    include_debug: bool = False,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    features = []
    upper_features = line_features_dateline_safe(
        [(float(section["lon2_deg_360"]), float(section["lat2_deg"])) for section in sections],
        {
            "geometry_role": "clean_boundary_candidate",
            "boundary_role": "upper_lat2",
            "source": "legacy_sections",
        },
        longitude_convention=longitude_convention,
    )
    lower_features = line_features_dateline_safe(
        [(float(section["lon1_deg_360"]), float(section["lat1_deg"])) for section in sections],
        {
            "geometry_role": "clean_boundary_candidate",
            "boundary_role": "lower_lat1",
            "source": "legacy_sections",
        },
        longitude_convention=longitude_convention,
    )
    marker_features = []
    if sections:
        first = sections[0]
        marker_features.append(
            point_feature(
                float(first["lon0_deg_360"]),
                float(first["lat0_deg"]),
                {
                    "geometry_role": "first_visibility_marker",
                    "source": "legacy_sections",
                    "section_index": first["index"],
                    "time_utc": first["time_utc"].isoformat().replace("+00:00", "Z"),
                },
                longitude_convention=longitude_convention,
            )
        )

    features.extend(upper_features)
    features.extend(lower_features)
    features.extend(marker_features)

    debug_feature_count = 0
    if include_debug:
        debug_features = []
        debug_features.extend(build_boundary_skeleton_geojson(sections, longitude_convention))
        debug_features.extend(build_section_points_geojson(sections, longitude_convention))
        debug_features.extend(build_section_lines_geojson(sections, longitude_convention))
        debug_feature_count = len(debug_features)
        features.extend(debug_features)

    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "clean-boundary",
        "clean_boundary_feature_count": len(upper_features) + len(lower_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "debug_feature_count": debug_feature_count,
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
    }
    return collection


def build_boundary_perimeter_points(sections: list[dict[str, object]]) -> list[tuple[float, float]]:
    """Return ordered points for a single boundary perimeter candidate."""

    if not sections:
        return []

    points: list[tuple[float, float]] = []
    for section in reversed(sections):
        points.append((float(section["lon2_deg_360"]), float(section["lat2_deg"])))

    first = sections[0]
    points.append((float(first["lon0_deg_360"]), float(first["lat0_deg"])))
    points.append((float(first["lon1_deg_360"]), float(first["lat1_deg"])))

    for section in sections[1:]:
        points.append((float(section["lon1_deg_360"]), float(section["lat1_deg"])))

    return _dedupe_adjacent_points(points)


def build_perimeter_boundary_geojson(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    perimeter_features = line_features_dateline_safe(
        build_boundary_perimeter_points(sections),
        {
            "geometry_role": "boundary_perimeter_candidate",
            "source": "legacy_sections",
            "section_count": len(sections),
            "construction": "upper_reversed__section0_nose__lower_forward",
        },
        longitude_convention=longitude_convention,
    )
    marker_features = _first_visibility_marker_features(
        sections,
        longitude_convention=longitude_convention,
    )
    features = perimeter_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "perimeter-boundary",
        "perimeter_boundary_feature_count": len(perimeter_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
    }
    return collection


def build_dense_perimeter_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    perimeter_features = line_features_dateline_safe(
        build_boundary_perimeter_points(sections),
        {
            "geometry_role": "dense_boundary_perimeter_candidate",
            "source": "dense_legacy_sections",
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "section_count": len(sections),
            "construction": "upper_reversed__section0_nose__lower_forward",
        },
        longitude_convention=longitude_convention,
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = perimeter_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "dense-perimeter-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "dense_perimeter_boundary_feature_count": len(perimeter_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
    }
    return collection


def build_smooth_dense_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    samples_per_segment: int = 12,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    perimeter_points = build_boundary_perimeter_points(sections)
    east_points = [
        (legacy_lon_to_geojson_lon(lon, longitude_convention), lat)
        for lon, lat in perimeter_points
    ]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in east_points])
    continuous_points = [
        (lon, lat)
        for lon, (_original_lon, lat) in zip(continuous_lons, east_points)
    ]
    smooth_points = densify_polyline(
        continuous_points,
        samples_per_segment=samples_per_segment,
    )
    smooth_features = line_features_dateline_safe_from_east_points(
        smooth_points,
        {
            "geometry_role": "smooth_dense_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "smoothing": "catmull_rom",
            "samples_per_segment": samples_per_segment,
            "section_count": len(sections),
            "construction": "upper_reversed__section0_nose__lower_forward",
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = smooth_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "smooth-dense-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_segment": samples_per_segment,
        "smoothing": "catmull_rom",
        "smooth_boundary_feature_count": len(smooth_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "smooth_coordinate_count": sum(
            len(feature["geometry"]["coordinates"]) for feature in smooth_features
        ),
    }
    return collection


def build_nose_cap_boundary_points(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
    nose_samples: int = 32,
) -> list[tuple[float, float]]:
    if not sections:
        return []

    upper_points_legacy = [
        (float(section["lon2_deg_360"]), float(section["lat2_deg"]))
        for section in reversed(sections)
    ]
    lower_points_legacy = [
        (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
        for section in sections[1:]
    ]
    first = sections[0]
    legacy_points = upper_points_legacy + [
        (float(first["lon0_deg_360"]), float(first["lat0_deg"])),
        (float(first["lon1_deg_360"]), float(first["lat1_deg"])),
    ] + lower_points_legacy

    east_lons = [
        legacy_lon_to_geojson_lon(lon, longitude_convention)
        for lon, _lat in legacy_points
    ]
    continuous_lons = unwrap_lon_sequence(east_lons)
    continuous_points = [
        (lon, lat)
        for lon, (_legacy_lon, lat) in zip(continuous_lons, legacy_points)
    ]

    upper_count = len(upper_points_legacy)
    upper_part = continuous_points[:upper_count]
    nose_cap = build_parabolic_nose_cap(
        upper_part[-1],
        continuous_points[upper_count],
        continuous_points[upper_count + 1],
        samples=nose_samples,
    )
    lower_part = continuous_points[upper_count + 2 :]
    return upper_part[:-1] + nose_cap + lower_part


def build_nose_cap_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    nose_samples: int = 24,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    nose_features = line_features_dateline_safe_from_east_points(
        build_nose_cap_boundary_points(
            sections,
            longitude_convention=longitude_convention,
            nose_samples=nose_samples,
        ),
        {
            "geometry_role": "nose_cap_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "nose_method": "quadratic_bezier",
            "nose_samples": nose_samples,
            "section_count": len(sections),
            "construction": "upper_reversed__section0_bezier_nose__lower_forward",
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = nose_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "nose-cap-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "nose_method": "quadratic_bezier",
        "nose_samples": nose_samples,
        "nose_boundary_feature_count": len(nose_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "nose_coordinate_count": sum(
            len(feature["geometry"]["coordinates"]) for feature in nose_features
        ),
    }
    return collection


def build_multi_nose_cap_boundary_points(
    sections: list[dict[str, object]],
    longitude_convention: str = LEGACY_AS_EAST,
    nose_section_count: int = 3,
    nose_samples: int = 32,
) -> list[tuple[float, float]]:
    if not sections:
        return []
    if nose_section_count < 2:
        raise ValueError("nose_section_count must be at least 2")
    if len(sections) < nose_section_count:
        raise ValueError("not enough sections for requested nose_section_count")

    upper_outer_legacy = [
        (float(section["lon2_deg_360"]), float(section["lat2_deg"]))
        for section in reversed(sections[nose_section_count:])
    ]
    lower_outer_legacy = [
        (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
        for section in sections[nose_section_count:]
    ]
    upper_outer = [
        (legacy_lon_to_geojson_lon(lon, longitude_convention), lat)
        for lon, lat in upper_outer_legacy
    ]
    lower_outer = [
        (legacy_lon_to_geojson_lon(lon, longitude_convention), lat)
        for lon, lat in lower_outer_legacy
    ]
    nose_cap = build_multi_section_nose_cap(
        sections,
        nose_section_count=nose_section_count,
        samples=nose_samples,
        longitude_convention=longitude_convention,
    )

    combined = upper_outer + nose_cap + lower_outer
    if not combined:
        return []
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in combined])
    continuous_points = [
        (lon, lat)
        for lon, (_original_lon, lat) in zip(continuous_lons, combined)
    ]
    return _dedupe_adjacent_points(continuous_points)


def build_multi_nose_cap_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    nose_section_count: int = 3,
    nose_samples: int = 32,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    multi_nose_features = line_features_dateline_safe_from_east_points(
        build_multi_nose_cap_boundary_points(
            sections,
            longitude_convention=longitude_convention,
            nose_section_count=nose_section_count,
            nose_samples=nose_samples,
        ),
        {
            "geometry_role": "multi_nose_cap_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "nose_method": "local_catmull_rom",
            "nose_section_count": nose_section_count,
            "nose_samples": nose_samples,
            "section_count": len(sections),
            "construction": "upper_outer__multi_section_nose__lower_outer",
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = multi_nose_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "multi-nose-cap-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "nose_method": "local_catmull_rom",
        "nose_section_count": nose_section_count,
        "nose_samples": nose_samples,
        "multi_nose_boundary_feature_count": len(multi_nose_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "multi_nose_coordinate_count": sum(
            len(feature["geometry"]["coordinates"]) for feature in multi_nose_features
        ),
    }
    return collection


def build_boundary_construction_points(
    sections: list[dict[str, object]],
    boundary_construction: str = "existing-perimeter",
) -> list[tuple[float, float]]:
    if boundary_construction == "existing-perimeter":
        return build_boundary_perimeter_points(sections)
    if boundary_construction == "forward-perimeter":
        return _forward_perimeter_points(sections)
    if boundary_construction == "upper-only":
        return _trajectory_points(sections, "lon2_deg_360", "lat2_deg")
    if boundary_construction == "center-only":
        return _trajectory_points(sections, "lon0_deg_360", "lat0_deg")
    if boundary_construction == "lower-only":
        return _trajectory_points(sections, "lon1_deg_360", "lat1_deg")
    if boundary_construction == "section-envelope":
        return _section_envelope_points(sections)
    if boundary_construction == "upper-center-lower-trajectories":
        raise ValueError("upper-center-lower-trajectories is a multi-line construction")
    raise ValueError(f"Unknown boundary construction: {boundary_construction}")


def build_boundary_alternatives_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    boundary_construction: str = "existing-perimeter",
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    if boundary_construction not in BOUNDARY_CONSTRUCTIONS:
        raise ValueError(f"Unknown boundary construction: {boundary_construction}")

    candidate_features: list[dict[str, object]] = []
    if boundary_construction == "upper-center-lower-trajectories":
        trajectories = [
            ("upper_lat2", "lon2_deg_360", "lat2_deg"),
            ("center_lat0", "lon0_deg_360", "lat0_deg"),
            ("lower_lat1", "lon1_deg_360", "lat1_deg"),
        ]
        for trajectory_role, lon_key, lat_key in trajectories:
            candidate_features.extend(
                line_features_dateline_safe(
                    _trajectory_points(sections, lon_key, lat_key),
                    _boundary_construction_properties(
                        sections,
                        interval_minutes,
                        duration_hours,
                        boundary_construction,
                        longitude_convention,
                    )
                    | {
                        "geometry_role": "boundary_construction_trajectory",
                        "trajectory_role": trajectory_role,
                    },
                    longitude_convention=longitude_convention,
                )
            )
    else:
        candidate_features = line_features_dateline_safe(
            build_boundary_construction_points(sections, boundary_construction),
            _boundary_construction_properties(
                sections,
                interval_minutes,
                duration_hours,
                boundary_construction,
                longitude_convention,
            )
            | {
                "geometry_role": "boundary_construction_candidate",
            },
            longitude_convention=longitude_convention,
        )

    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = candidate_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "boundary-alternatives",
        "boundary_construction": boundary_construction,
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "boundary_construction_feature_count": len(candidate_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
    }
    return collection


def build_dual_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    include_center_debug: bool = False,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    upper_features = line_features_dateline_safe(
        _trajectory_points(sections, "lon2_deg_360", "lat2_deg"),
        _dual_boundary_properties(
            sections,
            interval_minutes,
            duration_hours,
            "upper_lat2",
            longitude_convention,
        )
        | {
            "geometry_role": "dual_boundary_candidate",
        },
        longitude_convention=longitude_convention,
    )
    lower_features = line_features_dateline_safe(
        _trajectory_points(sections, "lon1_deg_360", "lat1_deg"),
        _dual_boundary_properties(
            sections,
            interval_minutes,
            duration_hours,
            "lower_lat1",
            longitude_convention,
        )
        | {
            "geometry_role": "dual_boundary_candidate",
        },
        longitude_convention=longitude_convention,
    )
    center_debug_features: list[dict[str, object]] = []
    if include_center_debug:
        center_debug_features = line_features_dateline_safe(
            _trajectory_points(sections, "lon0_deg_360", "lat0_deg"),
            _dual_boundary_properties(
                sections,
                interval_minutes,
                duration_hours,
                "center_lat0",
                longitude_convention,
            )
            | {
                "geometry_role": "dual_boundary_debug",
            },
            longitude_convention=longitude_convention,
        )

    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = upper_features + lower_features + center_debug_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "dual-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "upper_boundary_feature_count": len(upper_features),
        "lower_boundary_feature_count": len(lower_features),
        "center_debug_feature_count": len(center_debug_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "include_center_debug": include_center_debug,
        "longitude_convention": longitude_convention,
    }
    return collection


def build_adaptive_apex_boundary_geojson(
    sections: list[dict[str, object]],
    apex_minutes: list[int],
    regular_interval_minutes: int,
    duration_hours: int,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    upper_features = line_features_dateline_safe(
        _trajectory_points(sections, "lon2_deg_360", "lat2_deg"),
        {
            "geometry_role": "adaptive_apex_boundary_candidate",
            "branch": "upper_lat2",
            "source": "adaptive_apex_sections",
            "longitude_convention": longitude_convention,
            "duration_hours": duration_hours,
            "regular_interval_minutes": regular_interval_minutes,
            "apex_minutes": list(apex_minutes),
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
        longitude_convention=longitude_convention,
    )
    lower_features = line_features_dateline_safe(
        _trajectory_points(sections, "lon1_deg_360", "lat1_deg"),
        {
            "geometry_role": "adaptive_apex_boundary_candidate",
            "branch": "lower_lat1",
            "source": "adaptive_apex_sections",
            "longitude_convention": longitude_convention,
            "duration_hours": duration_hours,
            "regular_interval_minutes": regular_interval_minutes,
            "apex_minutes": list(apex_minutes),
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
        longitude_convention=longitude_convention,
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="adaptive_apex_sections",
        longitude_convention=longitude_convention,
    )
    raw_jumps, local_jumps = _raw_local_branch_jumps(sections, longitude_convention)
    features = upper_features + lower_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "adaptive-apex-boundary",
        "duration_hours": duration_hours,
        "regular_interval_minutes": regular_interval_minutes,
        "apex_minutes": list(apex_minutes),
        "boundary_feature_count": len(upper_features) + len(lower_features),
        "upper_point_count": len(sections),
        "lower_point_count": len(sections),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "raw_max_adjacent_lon_jump": raw_jumps,
        "local_max_adjacent_lon_jump": local_jumps,
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_adaptive_apex_debug_geojson(
    sections: list[dict[str, object]],
    apex_minutes: list[int],
    regular_interval_minutes: int,
    duration_hours: int,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    point_features = []
    for section in sections:
        for branch, lon_key, lat_key in (
            ("upper_lat2", "lon2_deg_360", "lat2_deg"),
            ("center_lat0", "lon0_deg_360", "lat0_deg"),
            ("lower_lat1", "lon1_deg_360", "lat1_deg"),
        ):
            point_features.append(
                point_feature(
                    float(section[lon_key]),
                    float(section[lat_key]),
                    {
                        "geometry_role": "adaptive_apex_section_point",
                        "section_index": section["index"],
                        "offset_minutes": section["offset_minutes"],
                        "branch": branch,
                        "time_utc": section["time_utc"].isoformat().replace("+00:00", "Z"),
                        "source": "adaptive_apex_sections",
                        "longitude_convention": longitude_convention,
                        "experimental": True,
                    },
                    longitude_convention=longitude_convention,
                )
            )
    trajectory_features = []
    for branch, lon_key, lat_key in (
        ("upper_lat2", "lon2_deg_360", "lat2_deg"),
        ("center_lat0", "lon0_deg_360", "lat0_deg"),
        ("lower_lat1", "lon1_deg_360", "lat1_deg"),
    ):
        trajectory_features.extend(
            line_features_dateline_safe(
                _trajectory_points(sections, lon_key, lat_key),
                {
                    "geometry_role": "adaptive_apex_trajectory",
                    "branch": branch,
                    "source": "adaptive_apex_sections",
                    "duration_hours": duration_hours,
                    "regular_interval_minutes": regular_interval_minutes,
                    "apex_minutes": list(apex_minutes),
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    triplet_features = []
    triplet_count = min(len(apex_minutes), len(sections))
    for section in sections[:triplet_count]:
        triplet_features.extend(
            line_features_dateline_safe(
                [
                    (float(section["lon2_deg_360"]), float(section["lat2_deg"])),
                    (float(section["lon0_deg_360"]), float(section["lat0_deg"])),
                    (float(section["lon1_deg_360"]), float(section["lat1_deg"])),
                ],
                {
                    "geometry_role": "adaptive_apex_triplet",
                    "section_index": section["index"],
                    "offset_minutes": section["offset_minutes"],
                    "path": "upper_center_lower",
                    "time_utc": section["time_utc"].isoformat().replace("+00:00", "Z"),
                    "source": "adaptive_apex_sections",
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    marker_features = _first_visibility_marker_features(
        sections,
        source="adaptive_apex_sections",
        longitude_convention=longitude_convention,
    )
    features = point_features + trajectory_features + triplet_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "adaptive-apex-debug",
        "duration_hours": duration_hours,
        "regular_interval_minutes": regular_interval_minutes,
        "apex_minutes": list(apex_minutes),
        "point_feature_count": len(point_features),
        "trajectory_feature_count": len(trajectory_features),
        "triplet_feature_count": len(triplet_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabolic_envelope_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    samples_per_section: int = 8,
    envelope_strength: float = 1.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    envelope_features = line_features_dateline_safe_from_east_points(
        build_parabolic_envelope_points(
            sections,
            samples_per_section=samples_per_section,
            envelope_strength=envelope_strength,
            longitude_convention=longitude_convention,
        ),
        {
            "geometry_role": "parabolic_envelope_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "envelope_method": "center_blended_smoothstep",
            "envelope_strength": envelope_strength,
            "samples_per_section": samples_per_section,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = envelope_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "parabolic-envelope-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "envelope_method": "center_blended_smoothstep",
        "envelope_strength": envelope_strength,
        "samples_per_section": samples_per_section,
        "parabolic_envelope_feature_count": len(envelope_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
        "envelope_coordinate_count": sum(
            len(feature["geometry"]["coordinates"]) for feature in envelope_features
        ),
    }
    return collection


def build_apex_closure_boundary_points(
    sections: list[dict[str, object]],
    tail_count: int = 3,
    apex_samples: int = 48,
    apex_fallback_scale: float = 1.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> tuple[list[tuple[float, float]], tuple[float, float], str]:
    if len(sections) < 2:
        raise ValueError("at least two sections are required")

    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_points[index][0]) for index, (lon, _lat) in enumerate(lower_points)]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    apex, apex_method = estimate_apex_from_upper_lower(
        upper_points,
        lower_points,
        tail_count=tail_count,
        fallback_scale=apex_fallback_scale,
    )
    upper_tangent = estimate_tangent_from_tail(upper_points, tail_count=tail_count)
    lower_tangent = estimate_tangent_from_tail(lower_points, tail_count=tail_count)
    end_distance = max(_point_distance(upper_points[-1], lower_points[-1]), 1e-9)
    control_distance = min(
        _point_distance(upper_points[-1], apex),
        _point_distance(lower_points[-1], apex),
        end_distance,
    ) / 2.0
    upper_tangent_point = (
        upper_points[-1][0] + upper_tangent[0] * control_distance,
        upper_points[-1][1] + upper_tangent[1] * control_distance,
    )
    lower_tangent_point = (
        lower_points[-1][0] + lower_tangent[0] * control_distance,
        lower_points[-1][1] + lower_tangent[1] * control_distance,
    )
    cap = quadratic_or_cubic_apex_cap(
        upper_points[-1],
        upper_tangent_point,
        apex,
        lower_tangent_point,
        lower_points[-1],
        samples=apex_samples,
    )
    points = upper_points + cap[1:] + list(reversed(lower_points[:-1]))
    return _dedupe_adjacent_points(points), apex, apex_method


def build_apex_closure_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    tail_count: int = 3,
    apex_samples: int = 48,
    apex_fallback_scale: float = 1.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    closure_points, apex, apex_method = build_apex_closure_boundary_points(
        sections,
        tail_count=tail_count,
        apex_samples=apex_samples,
        apex_fallback_scale=apex_fallback_scale,
        longitude_convention=longitude_convention,
    )
    closure_features = line_features_dateline_safe_from_east_points(
        closure_points,
        {
            "geometry_role": "apex_closure_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "closure_method": "tail_tangent_apex",
            "apex_method": apex_method,
            "tail_count": tail_count,
            "apex_samples": apex_samples,
            "apex_fallback_scale": apex_fallback_scale,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    apex_feature = point_feature(
        apex[0],
        apex[1],
        {
            "geometry_role": "apex_debug_point",
            "source": "apex_closure",
            "tail_count": tail_count,
            "apex_method": apex_method,
        },
        longitude_convention="east-positive",
    )
    features = closure_features + [apex_feature] + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "apex-closure-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "closure_method": "tail_tangent_apex",
        "apex_method": apex_method,
        "tail_count": tail_count,
        "apex_samples": apex_samples,
        "apex_fallback_scale": apex_fallback_scale,
        "apex_closure_feature_count": len(closure_features),
        "apex_debug_point_feature_count": 1,
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
        "apex_lonlat": [normalize_lon_east_180(apex[0]), apex[1]],
    }
    return collection


def build_head_cap_boundary_points(
    sections: list[dict[str, object]],
    head_cap_samples: int = 48,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    if len(sections) < 2:
        raise ValueError("at least two sections are required")

    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    center_points = _continuous_east_trajectory_points(
        sections,
        "lon0_deg_360",
        "lat0_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    center0 = center_points[0]
    upper0 = upper_points[0]
    lower0 = (
        _align_lon_to_reference(lower_points[0][0], center0[0]),
        lower_points[0][1],
    )
    upper0 = (
        _align_lon_to_reference(upper0[0], center0[0]),
        upper0[1],
    )
    cap = build_rounded_head_cap(
        upper0,
        center0,
        lower0,
        samples=head_cap_samples,
    )
    upper_reversed = list(reversed(upper_points))
    cap_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_reversed[-1][0]) for lon, _lat in cap]
    )
    cap = [(lon, lat) for lon, (_old_lon, lat) in zip(cap_lons, cap)]
    lower_lons = unwrap_lon_sequence(
        [
            _align_lon_to_reference(lon, cap[-1][0] if index == 0 else lower_points[index - 1][0])
            for index, (lon, _lat) in enumerate(lower_points)
        ]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    points = upper_reversed[:-1] + cap + lower_points[1:]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in points])
    return _dedupe_adjacent_points(
        [
            (lon, lat)
            for lon, (_old_lon, lat) in zip(continuous_lons, points)
        ]
    )


def build_head_cap_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    head_cap_samples: int = 48,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    head_cap_features = line_features_dateline_safe_from_east_points(
        build_head_cap_boundary_points(
            sections,
            head_cap_samples=head_cap_samples,
            longitude_convention=longitude_convention,
        ),
        {
            "geometry_role": "head_cap_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "head_cap_method": "cubic_rounded_center",
            "head_cap_samples": head_cap_samples,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = head_cap_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "head-cap-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "head_cap_method": "cubic_rounded_center",
        "head_cap_samples": head_cap_samples,
        "head_cap_feature_count": len(head_cap_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_soft_head_boundary_points(
    sections: list[dict[str, object]],
    head_count: int = 3,
    soft_head_samples: int = 64,
    soft_head_tangent_scale: float = 0.35,
    soft_head_max_distance_factor: float = 4.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> tuple[list[tuple[float, float]], tuple[float, float], str]:
    if len(sections) < 2:
        raise ValueError("at least two sections are required")

    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    center_points = _continuous_east_trajectory_points(
        sections,
        "lon0_deg_360",
        "lat0_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    center_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_points[index][0]) for index, (lon, _lat) in enumerate(center_points)]
    )
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_points[index][0]) for index, (lon, _lat) in enumerate(lower_points)]
    )
    center_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(center_lons, center_points)
    ]
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    soft_head, head_method = estimate_soft_head_point(
        upper_points,
        center_points,
        lower_points,
        head_count=head_count,
        max_distance_factor=soft_head_max_distance_factor,
    )
    cap = build_soft_head_cap(
        upper_points[0],
        upper_points[1],
        center_points[0],
        soft_head,
        lower_points[0],
        lower_points[1],
        samples=soft_head_samples,
        tangent_scale=soft_head_tangent_scale,
    )
    upper_reversed = list(reversed(upper_points))
    cap_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_reversed[-1][0]) for lon, _lat in cap]
    )
    cap = [(lon, lat) for lon, (_old_lon, lat) in zip(cap_lons, cap)]
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, cap[-1][0]) if index == 0 else lon for index, (lon, _lat) in enumerate(lower_points)]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    points = upper_reversed[:-1] + cap + lower_points[1:]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in points])
    points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(continuous_lons, points)
    ]
    return _dedupe_adjacent_points(points), soft_head, head_method


def build_soft_head_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    head_count: int = 3,
    soft_head_samples: int = 64,
    soft_head_tangent_scale: float = 0.35,
    soft_head_max_distance_factor: float = 4.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    points, soft_head, head_method = build_soft_head_boundary_points(
        sections,
        head_count=head_count,
        soft_head_samples=soft_head_samples,
        soft_head_tangent_scale=soft_head_tangent_scale,
        soft_head_max_distance_factor=soft_head_max_distance_factor,
        longitude_convention=longitude_convention,
    )
    soft_head_features = line_features_dateline_safe_from_east_points(
        points,
        {
            "geometry_role": "soft_head_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "head_method": head_method,
            "head_count": head_count,
            "soft_head_samples": soft_head_samples,
            "soft_head_tangent_scale": soft_head_tangent_scale,
            "soft_head_max_distance_factor": soft_head_max_distance_factor,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    soft_head_feature = point_feature(
        soft_head[0],
        soft_head[1],
        {
            "geometry_role": "soft_head_debug_point",
            "source": "soft_head",
            "head_method": head_method,
            "head_count": head_count,
        },
        longitude_convention="east-positive",
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = soft_head_features + [soft_head_feature] + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "soft-head-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "head_method": head_method,
        "head_count": head_count,
        "soft_head_samples": soft_head_samples,
        "soft_head_tangent_scale": soft_head_tangent_scale,
        "soft_head_max_distance_factor": soft_head_max_distance_factor,
        "soft_head_feature_count": len(soft_head_features),
        "soft_head_debug_point_feature_count": 1,
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
        "soft_head_lonlat": [normalize_lon_east_180(soft_head[0]), soft_head[1]],
    }
    return collection


def build_local_head_cap_boundary_points(
    sections: list[dict[str, object]],
    local_head_samples: int = 64,
    local_head_tangent_scale: float = 0.25,
    local_head_center_pull: float = 0.35,
    local_head_max_radius_factor: float = 1.5,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    if len(sections) < 2:
        raise ValueError("at least two sections are required")

    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    center_points = _continuous_east_trajectory_points(
        sections,
        "lon0_deg_360",
        "lat0_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    center0 = center_points[0]
    upper0 = (_align_lon_to_reference(upper_points[0][0], center0[0]), upper_points[0][1])
    upper1 = (_align_lon_to_reference(upper_points[1][0], upper0[0]), upper_points[1][1])
    lower0 = (_align_lon_to_reference(lower_points[0][0], center0[0]), lower_points[0][1])
    lower1 = (_align_lon_to_reference(lower_points[1][0], lower0[0]), lower_points[1][1])
    cap = build_local_head_cap(
        upper0,
        upper1,
        center0,
        lower0,
        lower1,
        samples=local_head_samples,
        tangent_scale=local_head_tangent_scale,
        center_pull=local_head_center_pull,
        max_radius_factor=local_head_max_radius_factor,
    )
    upper_reversed = list(reversed(upper_points))
    cap_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_reversed[-1][0]) for lon, _lat in cap]
    )
    cap = [(lon, lat) for lon, (_old_lon, lat) in zip(cap_lons, cap)]
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, cap[-1][0]) if index == 0 else lon for index, (lon, _lat) in enumerate(lower_points)]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    points = upper_reversed[:-1] + cap + lower_points[1:]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in points])
    points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(continuous_lons, points)
    ]
    return _dedupe_adjacent_points(points)


def build_local_head_cap_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    local_head_samples: int = 64,
    local_head_tangent_scale: float = 0.25,
    local_head_center_pull: float = 0.35,
    local_head_max_radius_factor: float = 1.5,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    local_head_features = line_features_dateline_safe_from_east_points(
        build_local_head_cap_boundary_points(
            sections,
            local_head_samples=local_head_samples,
            local_head_tangent_scale=local_head_tangent_scale,
            local_head_center_pull=local_head_center_pull,
            local_head_max_radius_factor=local_head_max_radius_factor,
            longitude_convention=longitude_convention,
        ),
        {
            "geometry_role": "local_head_cap_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "head_method": "local_bounded_cubic_bezier",
            "local_head_samples": local_head_samples,
            "local_head_tangent_scale": local_head_tangent_scale,
            "local_head_center_pull": local_head_center_pull,
            "local_head_max_radius_factor": local_head_max_radius_factor,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = local_head_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "local-head-cap-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "head_method": "local_bounded_cubic_bezier",
        "local_head_samples": local_head_samples,
        "local_head_tangent_scale": local_head_tangent_scale,
        "local_head_center_pull": local_head_center_pull,
        "local_head_max_radius_factor": local_head_max_radius_factor,
        "local_head_feature_count": len(local_head_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_tangent_head_closure_boundary_points(
    sections: list[dict[str, object]],
    tangent_head_samples: int = 64,
    tangent_head_tangent_scale: float = 0.42,
    tangent_head_nose_forward_scale: float = 0.35,
    tangent_head_center_pull: float = 0.15,
    tangent_head_max_radius_factor: float = 1.8,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    if len(sections) < 3:
        raise ValueError("at least three sections are required")

    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    center_points = _continuous_east_trajectory_points(
        sections,
        "lon0_deg_360",
        "lat0_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    center0 = center_points[0]
    upper0 = (_align_lon_to_reference(upper_points[0][0], center0[0]), upper_points[0][1])
    upper1 = (_align_lon_to_reference(upper_points[1][0], upper0[0]), upper_points[1][1])
    upper2 = (_align_lon_to_reference(upper_points[2][0], upper1[0]), upper_points[2][1])
    lower0 = (_align_lon_to_reference(lower_points[0][0], center0[0]), lower_points[0][1])
    lower1 = (_align_lon_to_reference(lower_points[1][0], lower0[0]), lower_points[1][1])
    lower2 = (_align_lon_to_reference(lower_points[2][0], lower1[0]), lower_points[2][1])
    cap = build_tangent_head_closure(
        upper0,
        upper1,
        upper2,
        center0,
        lower0,
        lower1,
        lower2,
        samples=tangent_head_samples,
        tangent_scale=tangent_head_tangent_scale,
        nose_forward_scale=tangent_head_nose_forward_scale,
        center_pull=tangent_head_center_pull,
        max_radius_factor=tangent_head_max_radius_factor,
    )
    upper_reversed = list(reversed(upper_points))
    cap_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_reversed[-1][0]) for lon, _lat in cap]
    )
    cap = [(lon, lat) for lon, (_old_lon, lat) in zip(cap_lons, cap)]
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, cap[-1][0]) if index == 0 else lon for index, (lon, _lat) in enumerate(lower_points)]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    points = upper_reversed[:-1] + cap + lower_points[1:]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in points])
    points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(continuous_lons, points)
    ]
    return _dedupe_adjacent_points(points)


def build_tangent_head_closure_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    tangent_head_samples: int = 64,
    tangent_head_tangent_scale: float = 0.42,
    tangent_head_nose_forward_scale: float = 0.35,
    tangent_head_center_pull: float = 0.15,
    tangent_head_max_radius_factor: float = 1.8,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    tangent_head_features = line_features_dateline_safe_from_east_points(
        build_tangent_head_closure_boundary_points(
            sections,
            tangent_head_samples=tangent_head_samples,
            tangent_head_tangent_scale=tangent_head_tangent_scale,
            tangent_head_nose_forward_scale=tangent_head_nose_forward_scale,
            tangent_head_center_pull=tangent_head_center_pull,
            tangent_head_max_radius_factor=tangent_head_max_radius_factor,
            longitude_convention=longitude_convention,
        ),
        {
            "geometry_role": "tangent_head_closure_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "head_method": "local_tangent_cubic_bezier",
            "tangent_head_samples": tangent_head_samples,
            "tangent_head_tangent_scale": tangent_head_tangent_scale,
            "tangent_head_nose_forward_scale": tangent_head_nose_forward_scale,
            "tangent_head_center_pull": tangent_head_center_pull,
            "tangent_head_max_radius_factor": tangent_head_max_radius_factor,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = tangent_head_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "tangent-head-closure-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "head_method": "local_tangent_cubic_bezier",
        "tangent_head_samples": tangent_head_samples,
        "tangent_head_tangent_scale": tangent_head_tangent_scale,
        "tangent_head_nose_forward_scale": tangent_head_nose_forward_scale,
        "tangent_head_center_pull": tangent_head_center_pull,
        "tangent_head_max_radius_factor": tangent_head_max_radius_factor,
        "tangent_head_feature_count": len(tangent_head_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_tangent_head_closure_local_frame_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    tangent_head_samples: int = 64,
    tangent_head_tangent_scale: float = 0.42,
    tangent_head_nose_forward_scale: float = 0.35,
    tangent_head_center_pull: float = 0.15,
    tangent_head_max_radius_factor: float = 1.8,
    local_frame_reference: str = "center0",
    longitude_convention: str = LEGACY_AS_EAST,
    tangent_head_preset: str | None = None,
) -> dict[str, object]:
    result = build_tangent_head_closure_local_frame(
        sections,
        samples=tangent_head_samples,
        tangent_scale=tangent_head_tangent_scale,
        nose_forward_scale=tangent_head_nose_forward_scale,
        center_pull=tangent_head_center_pull,
        max_radius_factor=tangent_head_max_radius_factor,
        local_frame_reference=local_frame_reference,
        longitude_convention=longitude_convention,
    )
    local_frame_features = line_features_dateline_safe_from_east_points(
        result["points"],
        {
            "geometry_role": "tangent_head_closure_local_frame_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "local_frame": "unwrapped_longitude",
            "local_frame_reference": local_frame_reference,
            "tangent_head_preset": tangent_head_preset,
            "reference_lon": result["reference_lon"],
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "head_method": "local_frame_tangent_cubic_bezier",
            "tangent_head_samples": tangent_head_samples,
            "tangent_head_tangent_scale": tangent_head_tangent_scale,
            "tangent_head_nose_forward_scale": tangent_head_nose_forward_scale,
            "tangent_head_center_pull": tangent_head_center_pull,
            "tangent_head_max_radius_factor": tangent_head_max_radius_factor,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = local_frame_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "tangent-head-closure-local-frame",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "head_method": "local_frame_tangent_cubic_bezier",
        "local_frame": "unwrapped_longitude",
        "local_frame_reference": local_frame_reference,
        "tangent_head_preset": tangent_head_preset,
        "reference_lon": result["reference_lon"],
        "raw_max_adjacent_lon_jump": result["raw_max_adjacent_lon_jump"],
        "local_max_adjacent_lon_jump": result["local_max_adjacent_lon_jump"],
        "tangent_head_samples": tangent_head_samples,
        "tangent_head_tangent_scale": tangent_head_tangent_scale,
        "tangent_head_nose_forward_scale": tangent_head_nose_forward_scale,
        "tangent_head_center_pull": tangent_head_center_pull,
        "tangent_head_max_radius_factor": tangent_head_max_radius_factor,
        "tangent_head_local_frame_feature_count": len(local_frame_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabola_sampled_debug_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    parabola_samples_per_section: int = 21,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    sample_grid = build_parabola_sample_grid(
        sections,
        samples_per_section=parabola_samples_per_section,
        longitude_convention=longitude_convention,
    )
    section_features = []
    for row in sample_grid:
        section_features.extend(
            line_features_dateline_safe_from_east_points(
                row["samples"],
                {
                    "geometry_role": "parabola_section_sample_debug",
                    "section_index": row["section_index"],
                    "source": "dense_legacy_sections",
                    "samples_per_section": parabola_samples_per_section,
                    "experimental": True,
                },
            )
        )
    trajectory_features = []
    trajectories = [
        ("upper_lat2", "lon2_deg_360", "lat2_deg"),
        ("center_lat0", "lon0_deg_360", "lat0_deg"),
        ("lower_lat1", "lon1_deg_360", "lat1_deg"),
    ]
    for trajectory_role, lon_key, lat_key in trajectories:
        trajectory_features.extend(
            line_features_dateline_safe(
                _trajectory_points(sections, lon_key, lat_key),
                {
                    "geometry_role": "parabola_control_trajectory_debug",
                    "trajectory_role": trajectory_role,
                    "source": "dense_legacy_sections",
                    "samples_per_section": parabola_samples_per_section,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = section_features + trajectory_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "parabola-sampled-debug",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_section": parabola_samples_per_section,
        "section_sample_feature_count": len(section_features),
        "control_trajectory_feature_count": len(trajectory_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabola_sampled_boundary_points(
    sections: list[dict[str, object]],
    parabola_samples_per_section: int = 21,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    if len(sections) < 2:
        raise ValueError("at least two sections are required")
    upper_points = _continuous_east_trajectory_points(
        sections,
        "lon2_deg_360",
        "lat2_deg",
        longitude_convention,
    )
    lower_points = _continuous_east_trajectory_points(
        sections,
        "lon1_deg_360",
        "lat1_deg",
        longitude_convention,
    )
    sample_grid = build_parabola_sample_grid(
        sections,
        samples_per_section=parabola_samples_per_section,
        longitude_convention=longitude_convention,
    )
    section0_samples = sample_grid[0]["samples"]
    upper_reversed = list(reversed(upper_points))
    sample_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, upper_reversed[-1][0]) for lon, _lat in section0_samples]
    )
    section0_samples = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(sample_lons, section0_samples)
    ]
    lower_lons = unwrap_lon_sequence(
        [_align_lon_to_reference(lon, section0_samples[-1][0]) if index == 0 else lon for index, (lon, _lat) in enumerate(lower_points)]
    )
    lower_points = [
        (lon, lat)
        for lon, (_old_lon, lat) in zip(lower_lons, lower_points)
    ]
    points = upper_reversed[:-1] + section0_samples + lower_points[1:]
    continuous_lons = unwrap_lon_sequence([lon for lon, _lat in points])
    return _dedupe_adjacent_points(
        [
            (lon, lat)
            for lon, (_old_lon, lat) in zip(continuous_lons, points)
        ]
    )


def build_parabola_sampled_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    parabola_samples_per_section: int = 21,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    boundary_features = line_features_dateline_safe_from_east_points(
        build_parabola_sampled_boundary_points(
            sections,
            parabola_samples_per_section=parabola_samples_per_section,
            longitude_convention=longitude_convention,
        ),
        {
            "geometry_role": "parabola_sampled_boundary_candidate",
            "source": "dense_legacy_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "samples_per_section": parabola_samples_per_section,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = boundary_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "parabola-sampled-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_section": parabola_samples_per_section,
        "boundary_feature_count": len(boundary_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabola_envelope_boundary_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    parabola_samples_per_section: int = 21,
    envelope_lon_bin_degrees: float = 2.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    envelope = build_parabola_envelope_boundary(
        sections,
        samples_per_section=parabola_samples_per_section,
        lon_bin_degrees=envelope_lon_bin_degrees,
        longitude_convention=longitude_convention,
    )
    upper_features = line_features_dateline_safe_from_east_points(
        envelope["upper"],
        {
            "geometry_role": "parabola_envelope_boundary_candidate",
            "envelope_role": "upper_max_lat_by_lon_bin",
            "source": "parabola_sampled_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "samples_per_section": parabola_samples_per_section,
            "lon_bin_degrees": envelope_lon_bin_degrees,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    lower_features = line_features_dateline_safe_from_east_points(
        envelope["lower"],
        {
            "geometry_role": "parabola_envelope_boundary_candidate",
            "envelope_role": "lower_min_lat_by_lon_bin",
            "source": "parabola_sampled_sections",
            "longitude_convention": longitude_convention,
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "samples_per_section": parabola_samples_per_section,
            "lon_bin_degrees": envelope_lon_bin_degrees,
            "section_count": len(sections),
            "experimental": True,
            "canonical": False,
        },
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = upper_features + lower_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "parabola-envelope-boundary",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_section": parabola_samples_per_section,
        "lon_bin_degrees": envelope_lon_bin_degrees,
        "upper_envelope_feature_count": len(upper_features),
        "lower_envelope_feature_count": len(lower_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabola_envelope_debug_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    parabola_samples_per_section: int = 21,
    envelope_lon_bin_degrees: float = 2.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    sample_grid = build_parabola_sample_grid(
        sections,
        samples_per_section=parabola_samples_per_section,
        longitude_convention=longitude_convention,
    )
    envelope = build_parabola_envelope_boundary(
        sections,
        samples_per_section=parabola_samples_per_section,
        lon_bin_degrees=envelope_lon_bin_degrees,
        longitude_convention=longitude_convention,
    )
    section_features = []
    for row in sample_grid:
        section_features.extend(
            line_features_dateline_safe_from_east_points(
                row["samples"],
                {
                    "geometry_role": "parabola_envelope_debug",
                    "debug_role": "sample_section",
                    "section_index": row["section_index"],
                    "source": "parabola_sampled_sections",
                    "samples_per_section": parabola_samples_per_section,
                    "lon_bin_degrees": envelope_lon_bin_degrees,
                    "experimental": True,
                },
            )
        )
    trajectory_features = []
    for debug_role, lon_key, lat_key in (
        ("raw_upper_lat2", "lon2_deg_360", "lat2_deg"),
        ("raw_lower_lat1", "lon1_deg_360", "lat1_deg"),
    ):
        trajectory_features.extend(
            line_features_dateline_safe(
                _trajectory_points(sections, lon_key, lat_key),
                {
                    "geometry_role": "parabola_envelope_debug",
                    "debug_role": debug_role,
                    "source": "dense_legacy_sections",
                    "samples_per_section": parabola_samples_per_section,
                    "lon_bin_degrees": envelope_lon_bin_degrees,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    envelope_features = []
    for debug_role, points in (
        ("upper_envelope", envelope["upper"]),
        ("lower_envelope", envelope["lower"]),
    ):
        envelope_features.extend(
            line_features_dateline_safe_from_east_points(
                points,
                {
                    "geometry_role": "parabola_envelope_debug",
                    "debug_role": debug_role,
                    "source": "parabola_sampled_sections",
                    "samples_per_section": parabola_samples_per_section,
                    "lon_bin_degrees": envelope_lon_bin_degrees,
                    "experimental": True,
                },
            )
        )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = section_features + trajectory_features + envelope_features + marker_features
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "mode": "parabola-envelope-debug",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_section": parabola_samples_per_section,
        "lon_bin_degrees": envelope_lon_bin_degrees,
        "debug_sample_section_feature_count": len(section_features),
        "raw_trajectory_feature_count": len(trajectory_features),
        "envelope_feature_count": len(envelope_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_head_diagnostic_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    diagnostic_sections: int = 4,
    include_head_tangents: bool = False,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    features = build_head_diagnostic_features(
        sections,
        count=diagnostic_sections,
        longitude_convention=longitude_convention,
        include_head_tangents=include_head_tangents,
    )
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "diagnostic_section_count": min(diagnostic_sections, len(sections)),
        "mode": "head-diagnostic",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "point_feature_count": _count_features(features, "head_diagnostic_point"),
        "polyline_feature_count": _count_features(features, "head_diagnostic_polyline"),
        "triplet_feature_count": _count_features(features, "head_diagnostic_triplet"),
        "tangent_feature_count": _count_features(features, "head_diagnostic_tangent"),
        "first_visibility_marker_feature_count": _count_features(features, "first_visibility_marker"),
        "total_feature_count": len(features),
        "include_head_tangents": include_head_tangents,
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_local_frame_diagnostic_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    diagnostic_sections: int = 4,
    local_frame_reference: str = "center0",
    include_local_frame_tangents: bool = False,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    rows = unwrap_sections_for_local_head(
        sections,
        reference=local_frame_reference,
        count=diagnostic_sections,
        longitude_convention=longitude_convention,
    )
    features = []
    features.extend(_local_frame_point_features(rows, local_frame_reference, longitude_convention))
    raw_jumps = _local_frame_branch_jumps(rows, frame="raw")
    local_jumps = _local_frame_branch_jumps(rows, frame="local")
    features.extend(
        _local_frame_polyline_features(
            rows,
            raw_jumps,
            local_jumps,
            local_frame_reference,
            longitude_convention,
        )
    )
    if include_local_frame_tangents:
        features.extend(
            _local_frame_tangent_features(
                rows,
                raw_jumps,
                local_jumps,
                local_frame_reference,
                longitude_convention,
            )
        )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features.extend(marker_features)
    collection = feature_collection(features)
    collection["properties"] = {
        "section_count": len(sections),
        "diagnostic_section_count": len(rows),
        "mode": "local-frame-diagnostic",
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "local_frame_reference": local_frame_reference,
        "point_feature_count": _count_features(features, "local_frame_diagnostic_point"),
        "polyline_feature_count": _count_features(features, "local_frame_diagnostic_polyline"),
        "tangent_feature_count": _count_features(features, "local_frame_diagnostic_tangent"),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "raw_max_adjacent_lon_jump": raw_jumps,
        "local_max_adjacent_lon_jump": local_jumps,
        "include_local_frame_tangents": include_local_frame_tangents,
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_separator_diagnostic_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    separator_diagnostic_sections: int = 13,
    include_vertical_scan: bool = False,
    vertical_scan_samples: int = 41,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """Build diagnostic GeoJSON for LAT2/LAT0/LAT1 separator interpretation."""

    selected = list(sections[:separator_diagnostic_sections])
    grid = build_separator_diagnostic_grid(selected)
    features: list[dict[str, object]] = []
    point_features = _separator_point_features(grid, longitude_convention)
    trajectory_features = _separator_trajectory_features(selected, longitude_convention)
    triplet_features = _separator_triplet_features(selected, longitude_convention)
    vertical_scan_features: list[dict[str, object]] = []
    if include_vertical_scan:
        vertical_scan_features = _separator_vertical_scan_features(
            selected,
            samples_per_section=vertical_scan_samples,
            longitude_convention=longitude_convention,
        )
    marker_features = _first_visibility_marker_features(
        selected,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )

    features.extend(point_features)
    features.extend(trajectory_features)
    features.extend(triplet_features)
    features.extend(vertical_scan_features)
    features.extend(marker_features)

    collection = feature_collection(features)
    collection["properties"] = {
        "mode": "separator-diagnostic",
        "section_count": len(sections),
        "diagnostic_section_count": len(selected),
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "longitude_convention": longitude_convention,
        "include_vertical_scan": include_vertical_scan,
        "vertical_scan_samples": vertical_scan_samples,
        "point_feature_count": len(point_features),
        "trajectory_feature_count": len(trajectory_features),
        "triplet_feature_count": len(triplet_features),
        "vertical_scan_feature_count": len(vertical_scan_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "experimental": True,
        "canonical": False,
    }
    if grid:
        spans = [float(row["upper_lower_span"]) for row in grid]
        collection["properties"]["upper_lower_span_min"] = min(spans)
        collection["properties"]["upper_lower_span_max"] = max(spans)
        collection["properties"]["first_section_upper_lower_span"] = spans[0]
    return collection


def build_cumulative_mask_diagnostic_geojson(
    sections: list[dict[str, object]],
    mask_lon_step: float = 2.0,
    mask_lat_step: float = 2.0,
    mask_min_lat: float = -80.0,
    mask_max_lat: float = 80.0,
    mask_interval_minutes: int = 60,
    duration_hours: int = 12,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """Build a coarse cumulative mask diagnostic from LAT2/LAT1 limits."""

    mask = build_cumulative_mask_diagnostic(
        sections,
        lon_step=mask_lon_step,
        lat_step=mask_lat_step,
        min_lat=mask_min_lat,
        max_lat=mask_max_lat,
        longitude_convention=longitude_convention,
    )
    grid = mask["grid"]
    visible_cells = sorted(mask["visible_cells"])
    boundary_cells = sorted(mask["boundary_cells"])

    visible_features = [
        _mask_cell_feature(
            cell,
            grid,
            {
                "geometry_role": "cumulative_mask_visible_cell",
                "source": "separator_latitude_limits",
                "mask_lon_step": mask_lon_step,
                "mask_lat_step": mask_lat_step,
                "experimental": True,
            },
        )
        for cell in visible_cells
    ]
    boundary_features = [
        _mask_cell_feature(
            cell,
            grid,
            {
                "geometry_role": "cumulative_mask_boundary_cell",
                "source": "cumulative_mask",
                "mask_lon_step": mask_lon_step,
                "mask_lat_step": mask_lat_step,
                "experimental": True,
            },
        )
        for cell in boundary_cells
    ]
    trajectory_features = _cumulative_mask_debug_trajectory_features(
        sections,
        longitude_convention=longitude_convention,
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )

    features = []
    features.extend(visible_features)
    features.extend(boundary_features)
    features.extend(trajectory_features)
    features.extend(marker_features)
    collection = feature_collection(features)
    collection["properties"] = {
        "mode": "cumulative-mask-diagnostic",
        "section_count": len(sections),
        "mask_lon_step": mask_lon_step,
        "mask_lat_step": mask_lat_step,
        "mask_min_lat": mask_min_lat,
        "mask_max_lat": mask_max_lat,
        "mask_interval_minutes": mask_interval_minutes,
        "duration_hours": duration_hours,
        "paint_sample_count": len(mask["samples"]),
        "visible_cell_count": len(visible_features),
        "boundary_cell_count": len(boundary_features),
        "raw_trajectory_feature_count": len(trajectory_features),
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    return collection


def build_parabola_fit_diagnostic_geojson(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    parabola_fit_sections: int = 4,
    parabola_fit_samples: int = 64,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """Build diagnostic GeoJSON for local lon=f(lat) quadratic triplet fits."""

    fit_features, rows = build_parabola_fit_diagnostic_features(
        sections,
        count=parabola_fit_sections,
        samples_per_curve=parabola_fit_samples,
        longitude_convention=longitude_convention,
    )
    marker_features = _first_visibility_marker_features(
        sections,
        source="dense_legacy_sections",
        longitude_convention=longitude_convention,
    )
    features = list(fit_features) + marker_features
    vertex_count = _count_features(features, "parabola_fit_vertex")
    near_linear_count = sum(1 for row in rows if row["near_linear"])
    collection = feature_collection(features)
    collection["properties"] = {
        "mode": "parabola-fit-diagnostic",
        "section_count": len(sections),
        "diagnostic_section_count": len(rows),
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "samples_per_curve": parabola_fit_samples,
        "vertex_feature_count": vertex_count,
        "near_linear_section_count": near_linear_count,
        "first_visibility_marker_feature_count": len(marker_features),
        "total_feature_count": len(features),
        "longitude_convention": longitude_convention,
        "experimental": True,
        "canonical": False,
    }
    if rows:
        first = rows[0]
        collection["properties"]["section0_vertex_lonlat"] = (
            None
            if first["vertex_local_lon"] is None or first["vertex_lat"] is None
            else [normalize_lon_180(float(first["vertex_local_lon"])), float(first["vertex_lat"])]
        )
        collection["properties"]["section0_vertex_relative_to_best"] = first[
            "vertex_relative_to_best_lon"
        ]
        collection["properties"]["section0_vertex_distance_from_best_lon_deg"] = first[
            "vertex_distance_from_best_lon_deg"
        ]
        collection["properties"]["section0_inside_upper_lower_lat_range"] = first[
            "inside_upper_lower_lat_range"
        ]
        collection["properties"]["section0_coefficients"] = {
            "a": first["coeffs"][0],
            "b": first["coeffs"][1],
            "c": first["coeffs"][2],
        }
    return collection


def parse_utc_datetime(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_geojson_for_mode(
    conjunction_dt_utc: datetime,
    mode: str = "dense-perimeter-boundary",
    interval_minutes: int = 60,
    duration_hours: int = 30,
    longitude_convention: str = LEGACY_AS_EAST,
    include_debug: bool = False,
    include_center_debug: bool = False,
    samples_per_segment: int = 12,
    nose_samples: int = 24,
    nose_section_count: int = 3,
    boundary_construction: str = "existing-perimeter",
    envelope_strength: float = 1.0,
    samples_per_section: int = 8,
    tail_count: int = 3,
    apex_samples: int = 48,
    apex_fallback_scale: float = 1.0,
    head_cap_samples: int = 48,
    head_count: int = 3,
    soft_head_samples: int = 64,
    soft_head_tangent_scale: float = 0.35,
    soft_head_max_distance_factor: float = 4.0,
    local_head_samples: int = 64,
    local_head_tangent_scale: float = 0.25,
    local_head_center_pull: float = 0.35,
    local_head_max_radius_factor: float = 1.5,
    tangent_head_samples: int = 64,
    tangent_head_tangent_scale: float = 0.42,
    tangent_head_nose_forward_scale: float = 0.35,
    tangent_head_center_pull: float = 0.15,
    tangent_head_max_radius_factor: float = 1.8,
    parabola_samples_per_section: int = 21,
    envelope_lon_bin_degrees: float = 2.0,
    diagnostic_sections: int = 4,
    include_head_tangents: bool = False,
    separator_diagnostic_sections: int = 13,
    include_vertical_scan: bool = False,
    vertical_scan_samples: int = 41,
    local_frame_reference: str = "center0",
    include_local_frame_tangents: bool = False,
    tangent_head_preset: str | None = None,
    tangent_head_preset_overrides: set[str] | None = None,
    apex_minutes: list[int] | None = None,
    regular_interval_minutes: int = 60,
    mask_lon_step: float = 2.0,
    mask_lat_step: float = 2.0,
    mask_min_lat: float = -80.0,
    mask_max_lat: float = 80.0,
    mask_interval_minutes: int = 60,
    mask_duration_hours: int | None = None,
    parabola_fit_sections: int = 4,
    parabola_fit_samples: int = 64,
) -> dict[str, object]:
    if mode == "tangent-head-closure-local-frame" and tangent_head_preset is not None:
        explicit_values = {
            "samples": tangent_head_samples,
            "tangent_scale": tangent_head_tangent_scale,
            "nose_forward_scale": tangent_head_nose_forward_scale,
            "center_pull": tangent_head_center_pull,
            "max_radius_factor": tangent_head_max_radius_factor,
        }
        overrides = tangent_head_preset_overrides or set()
        preset = get_tangent_head_local_frame_preset(tangent_head_preset)
        tangent_head_samples = int(preset["samples"])
        tangent_head_tangent_scale = float(preset["tangent_scale"])
        tangent_head_nose_forward_scale = float(preset["nose_forward_scale"])
        tangent_head_center_pull = float(preset["center_pull"])
        tangent_head_max_radius_factor = float(preset["max_radius_factor"])
        if "samples" in overrides:
            tangent_head_samples = int(explicit_values["samples"])
        if "tangent_scale" in overrides:
            tangent_head_tangent_scale = float(explicit_values["tangent_scale"])
        if "nose_forward_scale" in overrides:
            tangent_head_nose_forward_scale = float(explicit_values["nose_forward_scale"])
        if "center_pull" in overrides:
            tangent_head_center_pull = float(explicit_values["center_pull"])
        if "max_radius_factor" in overrides:
            tangent_head_max_radius_factor = float(explicit_values["max_radius_factor"])

    if mode in (
        "dense-perimeter-boundary",
        "smooth-dense-boundary",
        "nose-cap-boundary",
        "multi-nose-cap-boundary",
        "boundary-alternatives",
        "dual-boundary",
        "parabolic-envelope-boundary",
        "apex-closure-boundary",
        "head-cap-boundary",
        "soft-head-boundary",
        "local-head-cap-boundary",
        "tangent-head-closure-boundary",
        "tangent-head-closure-local-frame",
        "parabola-sampled-debug",
        "parabola-sampled-boundary",
        "parabola-envelope-boundary",
        "parabola-envelope-debug",
        "head-diagnostic",
        "separator-diagnostic",
        "parabola-fit-diagnostic",
        "local-frame-diagnostic",
    ):
        sections = build_dense_legacy_sections(
            conjunction_dt_utc,
            interval_minutes=interval_minutes,
            duration_hours=duration_hours,
        )
        if mode == "smooth-dense-boundary":
            return build_smooth_dense_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                samples_per_segment=samples_per_segment,
                longitude_convention=longitude_convention,
            )
        if mode == "nose-cap-boundary":
            return build_nose_cap_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                nose_samples=nose_samples,
                longitude_convention=longitude_convention,
            )
        if mode == "multi-nose-cap-boundary":
            return build_multi_nose_cap_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                nose_section_count=nose_section_count,
                nose_samples=nose_samples,
                longitude_convention=longitude_convention,
            )
        if mode == "boundary-alternatives":
            return build_boundary_alternatives_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                boundary_construction=boundary_construction,
                longitude_convention=longitude_convention,
            )
        if mode == "dual-boundary":
            return build_dual_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                include_center_debug=include_center_debug,
                longitude_convention=longitude_convention,
            )
        if mode == "parabolic-envelope-boundary":
            return build_parabolic_envelope_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                samples_per_section=samples_per_section,
                envelope_strength=envelope_strength,
                longitude_convention=longitude_convention,
            )
        if mode == "apex-closure-boundary":
            return build_apex_closure_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                tail_count=tail_count,
                apex_samples=apex_samples,
                apex_fallback_scale=apex_fallback_scale,
                longitude_convention=longitude_convention,
            )
        if mode == "head-cap-boundary":
            return build_head_cap_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                head_cap_samples=head_cap_samples,
                longitude_convention=longitude_convention,
            )
        if mode == "soft-head-boundary":
            return build_soft_head_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                head_count=head_count,
                soft_head_samples=soft_head_samples,
                soft_head_tangent_scale=soft_head_tangent_scale,
                soft_head_max_distance_factor=soft_head_max_distance_factor,
                longitude_convention=longitude_convention,
            )
        if mode == "local-head-cap-boundary":
            return build_local_head_cap_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                local_head_samples=local_head_samples,
                local_head_tangent_scale=local_head_tangent_scale,
                local_head_center_pull=local_head_center_pull,
                local_head_max_radius_factor=local_head_max_radius_factor,
                longitude_convention=longitude_convention,
            )
        if mode == "tangent-head-closure-boundary":
            return build_tangent_head_closure_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                tangent_head_samples=tangent_head_samples,
                tangent_head_tangent_scale=tangent_head_tangent_scale,
                tangent_head_nose_forward_scale=tangent_head_nose_forward_scale,
                tangent_head_center_pull=tangent_head_center_pull,
                tangent_head_max_radius_factor=tangent_head_max_radius_factor,
                longitude_convention=longitude_convention,
            )
        if mode == "tangent-head-closure-local-frame":
            return build_tangent_head_closure_local_frame_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                tangent_head_samples=tangent_head_samples,
                tangent_head_tangent_scale=tangent_head_tangent_scale,
                tangent_head_nose_forward_scale=tangent_head_nose_forward_scale,
                tangent_head_center_pull=tangent_head_center_pull,
                tangent_head_max_radius_factor=tangent_head_max_radius_factor,
                local_frame_reference=local_frame_reference,
                longitude_convention=longitude_convention,
                tangent_head_preset=tangent_head_preset,
            )
        if mode == "parabola-sampled-debug":
            return build_parabola_sampled_debug_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                parabola_samples_per_section=parabola_samples_per_section,
                longitude_convention=longitude_convention,
            )
        if mode == "parabola-sampled-boundary":
            return build_parabola_sampled_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                parabola_samples_per_section=parabola_samples_per_section,
                longitude_convention=longitude_convention,
            )
        if mode == "parabola-envelope-boundary":
            return build_parabola_envelope_boundary_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                parabola_samples_per_section=parabola_samples_per_section,
                envelope_lon_bin_degrees=envelope_lon_bin_degrees,
                longitude_convention=longitude_convention,
            )
        if mode == "parabola-envelope-debug":
            return build_parabola_envelope_debug_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                parabola_samples_per_section=parabola_samples_per_section,
                envelope_lon_bin_degrees=envelope_lon_bin_degrees,
                longitude_convention=longitude_convention,
            )
        if mode == "head-diagnostic":
            return build_head_diagnostic_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                diagnostic_sections=diagnostic_sections,
                include_head_tangents=include_head_tangents,
                longitude_convention=longitude_convention,
            )
        if mode == "separator-diagnostic":
            return build_separator_diagnostic_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                separator_diagnostic_sections=separator_diagnostic_sections,
                include_vertical_scan=include_vertical_scan,
                vertical_scan_samples=vertical_scan_samples,
                longitude_convention=longitude_convention,
            )
        if mode == "parabola-fit-diagnostic":
            return build_parabola_fit_diagnostic_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                parabola_fit_sections=parabola_fit_sections,
                parabola_fit_samples=parabola_fit_samples,
                longitude_convention=longitude_convention,
            )
        if mode == "local-frame-diagnostic":
            return build_local_frame_diagnostic_geojson(
                sections,
                interval_minutes=interval_minutes,
                duration_hours=duration_hours,
                diagnostic_sections=diagnostic_sections,
                local_frame_reference=local_frame_reference,
                include_local_frame_tangents=include_local_frame_tangents,
                longitude_convention=longitude_convention,
            )
        return build_dense_perimeter_boundary_geojson(
            sections,
            interval_minutes=interval_minutes,
            duration_hours=duration_hours,
            longitude_convention=longitude_convention,
        )

    if mode == "cumulative-mask-diagnostic":
        resolved_duration_hours = mask_duration_hours or duration_hours
        sections = build_dense_legacy_sections(
            conjunction_dt_utc,
            interval_minutes=mask_interval_minutes,
            duration_hours=resolved_duration_hours,
        )
        return build_cumulative_mask_diagnostic_geojson(
            sections,
            mask_lon_step=mask_lon_step,
            mask_lat_step=mask_lat_step,
            mask_min_lat=mask_min_lat,
            mask_max_lat=mask_max_lat,
            mask_interval_minutes=mask_interval_minutes,
            duration_hours=resolved_duration_hours,
            longitude_convention=longitude_convention,
        )

    if mode in ("adaptive-apex-boundary", "adaptive-apex-debug"):
        first = find_first_visibility_by_elongation_threshold(conjunction_dt_utc)
        if first is None:
            raise RuntimeError("First visibility not found")
        adaptive_apex_minutes = apex_minutes or list(DEFAULT_APEX_MINUTES)
        sections = generate_adaptive_apex_sections(
            first["time_utc"],
            duration_hours=duration_hours,
            regular_interval_minutes=regular_interval_minutes,
            apex_minutes=adaptive_apex_minutes,
        )
        offsets = build_adaptive_apex_offsets_minutes(
            apex_minutes=adaptive_apex_minutes,
            regular_interval_minutes=regular_interval_minutes,
            duration_hours=duration_hours,
        )
        if mode == "adaptive-apex-boundary":
            return build_adaptive_apex_boundary_geojson(
                sections,
                apex_minutes=offsets,
                regular_interval_minutes=regular_interval_minutes,
                duration_hours=duration_hours,
                longitude_convention=longitude_convention,
            )
        return build_adaptive_apex_debug_geojson(
            sections,
            apex_minutes=offsets,
            regular_interval_minutes=regular_interval_minutes,
            duration_hours=duration_hours,
            longitude_convention=longitude_convention,
        )

    sections = build_legacy_sections(conjunction_dt_utc)
    if mode == "debug-sections":
        collection = build_debug_sections_geojson(
            sections,
            longitude_convention=longitude_convention,
        )
        collection["properties"]["mode"] = "debug-sections"
        return collection
    if mode == "perimeter-boundary":
        return build_perimeter_boundary_geojson(
            sections,
            longitude_convention=longitude_convention,
        )
    if mode == "clean-boundary":
        return build_clean_boundary_geojson(
            sections,
            include_debug=include_debug,
            longitude_convention=longitude_convention,
        )
    raise ValueError(f"Unknown mode: {mode}")


def _base_properties(section: dict[str, object]) -> dict[str, object]:
    return {
        "section_index": section["index"],
        "section_label": section["label"],
        "time_utc": section["time_utc"].isoformat().replace("+00:00", "Z"),
        "distant_deg": section["distant_deg"],
        "moon_altitude_deg": section["moon_altitude_deg"],
    }


def _first_visibility_marker_features(
    sections: list[dict[str, object]],
    source: str = "legacy_sections",
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    if not sections:
        return []
    first = sections[0]
    return [
        point_feature(
            float(first["lon0_deg_360"]),
            float(first["lat0_deg"]),
                {
                    "geometry_role": "first_visibility_marker",
                    "source": source,
                    "section_index": first["index"],
                    "time_utc": first["time_utc"].isoformat().replace("+00:00", "Z"),
                },
                longitude_convention=longitude_convention,
            )
        ]


def _dedupe_adjacent_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    deduped: list[tuple[float, float]] = []
    for point in points:
        if not deduped or point != deduped[-1]:
            deduped.append(point)
    return deduped


def _trajectory_points(
    sections: list[dict[str, object]],
    lon_key: str,
    lat_key: str,
) -> list[tuple[float, float]]:
    return [(float(section[lon_key]), float(section[lat_key])) for section in sections]


def _forward_perimeter_points(sections: list[dict[str, object]]) -> list[tuple[float, float]]:
    if not sections:
        return []

    points = _trajectory_points(sections, "lon2_deg_360", "lat2_deg")
    last = sections[-1]
    points.append((float(last["lon0_deg_360"]), float(last["lat0_deg"])))
    points.append((float(last["lon1_deg_360"]), float(last["lat1_deg"])))
    for section in reversed(sections[:-1]):
        points.append((float(section["lon1_deg_360"]), float(section["lat1_deg"])))
    return _dedupe_adjacent_points(points)


def _section_envelope_points(sections: list[dict[str, object]]) -> list[tuple[float, float]]:
    upper = _trajectory_points(sections, "lon2_deg_360", "lat2_deg")
    lower_reversed = [
        (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
        for section in reversed(sections)
    ]
    return _dedupe_adjacent_points(upper + lower_reversed)


def _boundary_construction_properties(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    boundary_construction: str,
    longitude_convention: str,
) -> dict[str, object]:
    return {
        "boundary_construction": boundary_construction,
        "source": "dense_legacy_sections",
        "longitude_convention": longitude_convention,
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "section_count": len(sections),
    }


def _dual_boundary_properties(
    sections: list[dict[str, object]],
    interval_minutes: int,
    duration_hours: int,
    boundary_role: str,
    longitude_convention: str,
) -> dict[str, object]:
    return {
        "boundary_role": boundary_role,
        "source": "dense_legacy_sections",
        "longitude_convention": longitude_convention,
        "interval_minutes": interval_minutes,
        "duration_hours": duration_hours,
        "section_count": len(sections),
    }


def _continuous_east_trajectory_points(
    sections: list[dict[str, object]],
    lon_key: str,
    lat_key: str,
    longitude_convention: str,
) -> list[tuple[float, float]]:
    east_lons = [
        legacy_lon_to_geojson_lon(float(section[lon_key]), longitude_convention)
        for section in sections
    ]
    continuous_lons = unwrap_lon_sequence(east_lons)
    return [
        (lon, float(section[lat_key]))
        for lon, section in zip(continuous_lons, sections)
    ]


def _align_lon_to_reference(lon: float, reference_lon: float) -> float:
    aligned = float(lon)
    while aligned - reference_lon > 180.0:
        aligned -= 360.0
    while aligned - reference_lon < -180.0:
        aligned += 360.0
    return aligned


def _point_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _local_frame_point_features(
    rows: list[dict[str, object]],
    local_frame_reference: str,
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for row in rows:
        for branch, raw_key, local_key in _LOCAL_FRAME_BRANCHES:
            raw_lon, raw_lat = row[raw_key]
            local_lon, local_lat = row[local_key]
            base = {
                "geometry_role": "local_frame_diagnostic_point",
                "section_index": row["section_index"],
                "branch": branch,
                "raw_lon": raw_lon,
                "lat": raw_lat,
                "longitude_convention": longitude_convention,
                "experimental": True,
            }
            features.append(
                point_feature(
                    raw_lon,
                    raw_lat,
                    base | {"frame": "raw_normalized", "local_lon": None},
                    longitude_convention="east-positive",
                )
            )
            features.append(
                point_feature(
                    normalize_lon_180(local_lon),
                    local_lat,
                    base
                    | {
                        "frame": "local_unwrapped",
                        "local_lon": local_lon,
                        "reference_lon": row["reference_lon"],
                        "local_frame_reference": local_frame_reference,
                    },
                    longitude_convention="east-positive",
                )
            )
    return features


def _local_frame_polyline_features(
    rows: list[dict[str, object]],
    raw_jumps: dict[str, float],
    local_jumps: dict[str, float],
    local_frame_reference: str,
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for branch, raw_key, local_key in _LOCAL_FRAME_BRANCHES:
        for frame, key in (("raw_normalized", raw_key), ("local_unwrapped", local_key)):
            points = [
                row[key] if frame == "raw_normalized" else (normalize_lon_180(row[key][0]), row[key][1])
                for row in rows
            ]
            features.extend(
                line_features_dateline_safe(
                    points,
                    {
                        "geometry_role": "local_frame_diagnostic_polyline",
                        "frame": frame,
                        "branch": branch,
                        "local_frame_reference": local_frame_reference,
                        "max_adjacent_lon_jump_raw": raw_jumps[branch],
                        "max_adjacent_lon_jump_local": local_jumps[branch],
                        "source": "dense_legacy_sections",
                        "longitude_convention": longitude_convention,
                        "experimental": True,
                    },
                    longitude_convention="east-positive",
                )
            )
    return features


def _local_frame_tangent_features(
    rows: list[dict[str, object]],
    raw_jumps: dict[str, float],
    local_jumps: dict[str, float],
    local_frame_reference: str,
    longitude_convention: str,
) -> list[dict[str, object]]:
    if len(rows) < 2:
        return []
    base_width = max(
        _point_distance(rows[0]["lower"], rows[0]["upper"]),
        1e-9,
    )
    tangent_length = base_width * 0.5
    features = []
    for branch, raw_key, local_key in _LOCAL_FRAME_BRANCHES:
        for frame, key in (("raw_normalized", raw_key), ("local_unwrapped", local_key)):
            start = rows[0][key]
            next_point = rows[1][key]
            dx = start[0] - next_point[0]
            dy = start[1] - next_point[1]
            unit_x, unit_y = _unit_vector(dx, dy)
            end = (
                start[0] + unit_x * tangent_length,
                max(-90.0, min(90.0, start[1] + unit_y * tangent_length)),
            )
            geometry_points = [
                (normalize_lon_180(start[0]), start[1]) if frame == "local_unwrapped" else start,
                (normalize_lon_180(end[0]), end[1]) if frame == "local_unwrapped" else end,
            ]
            features.extend(
                line_features_dateline_safe(
                    geometry_points,
                    {
                        "geometry_role": "local_frame_diagnostic_tangent",
                        "frame": frame,
                        "branch": branch,
                        "section_index": rows[0]["section_index"],
                        "local_frame_reference": local_frame_reference,
                        "tangent_dx": dx,
                        "tangent_dy": dy,
                        "tangent_length": tangent_length,
                        "max_adjacent_lon_jump_raw": raw_jumps[branch],
                        "max_adjacent_lon_jump_local": local_jumps[branch],
                        "source": "dense_legacy_sections",
                        "longitude_convention": longitude_convention,
                        "experimental": True,
                    },
                    longitude_convention="east-positive",
                )
            )
    return features


def _local_frame_branch_jumps(rows: list[dict[str, object]], frame: str) -> dict[str, float]:
    jumps = {}
    for branch, raw_key, local_key in _LOCAL_FRAME_BRANCHES:
        key = raw_key if frame == "raw" else local_key
        jumps[branch] = local_max_adjacent_lon_jump([row[key] for row in rows])
    return jumps


def _raw_local_branch_jumps(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> tuple[dict[str, float], dict[str, float]]:
    rows = unwrap_sections_for_local_head(
        sections,
        reference="center0",
        count=min(4, len(sections)),
        longitude_convention=longitude_convention,
    )
    return _local_frame_branch_jumps(rows, "raw"), _local_frame_branch_jumps(rows, "local")


def _separator_point_features(
    grid: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for row in grid:
        for branch, key, interpreted_role in _SEPARATOR_BRANCHES:
            point = row[key]
            features.append(
                point_feature(
                    float(point["lon"]),
                    float(point["lat"]),
                    {
                        "geometry_role": "separator_diagnostic_point",
                        "section_index": row["section_index"],
                        "branch": branch,
                        "interpreted_role": interpreted_role,
                        "time_utc": row["time_utc"],
                        "upper_delta_lat_from_best": row["upper_delta_lat_from_best"],
                        "lower_delta_lat_from_best": row["lower_delta_lat_from_best"],
                        "upper_lower_span": row["upper_lower_span"],
                        "source": "dense_legacy_sections",
                        "longitude_convention": longitude_convention,
                        "experimental": True,
                    },
                    longitude_convention=longitude_convention,
                )
            )
    return features


def _separator_trajectory_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for branch, lon_key, lat_key, interpreted_role in _SEPARATOR_TRAJECTORIES:
        features.extend(
            line_features_dateline_safe(
                [(float(section[lon_key]), float(section[lat_key])) for section in sections],
                {
                    "geometry_role": "separator_diagnostic_trajectory",
                    "branch": branch,
                    "interpreted_role": interpreted_role,
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _separator_triplet_features(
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
                    "geometry_role": "separator_diagnostic_triplet",
                    "section_index": section["index"],
                    "path": "upper_best_lower",
                    "time_utc": section["time_utc"].isoformat().replace("+00:00", "Z"),
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _separator_vertical_scan_features(
    sections: list[dict[str, object]],
    samples_per_section: int,
    longitude_convention: str,
) -> list[dict[str, object]]:
    rows = build_vertical_scan_diagnostic(
        sections,
        samples_per_section=samples_per_section,
    )
    features = []
    for row in rows:
        features.extend(
            line_features_dateline_safe(
                row["samples"],
                {
                    "geometry_role": "separator_vertical_scan_candidate",
                    "section_index": row["section_index"],
                    "samples": samples_per_section,
                    "scan_role": "lower_best_upper_candidate",
                    "note": "diagnostic_only_not_visibility_function",
                    "time_utc": row["time_utc"],
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _mask_cell_feature(
    cell: tuple[int, int],
    grid: dict[str, object],
    properties: dict[str, object],
) -> dict[str, object]:
    lon_index, lat_index = cell
    return {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [cell_polygon_coordinates(cell, grid)],
        },
        "properties": dict(properties)
        | {
            "lon_index": lon_index,
            "lat_index": lat_index,
        },
    }


def _cumulative_mask_debug_trajectory_features(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[dict[str, object]]:
    features = []
    for branch, lon_key, lat_key in (
        ("upper_lat2", "lon2_deg_360", "lat2_deg"),
        ("best_lat0", "lon0_deg_360", "lat0_deg"),
        ("lower_lat1", "lon1_deg_360", "lat1_deg"),
    ):
        features.extend(
            line_features_dateline_safe(
                [(float(section[lon_key]), float(section[lat_key])) for section in sections],
                {
                    "geometry_role": "cumulative_mask_debug_trajectory",
                    "branch": branch,
                    "source": "dense_legacy_sections",
                    "longitude_convention": longitude_convention,
                    "experimental": True,
                },
                longitude_convention=longitude_convention,
            )
        )
    return features


def _unit_vector(dx: float, dy: float) -> tuple[float, float]:
    length = (dx * dx + dy * dy) ** 0.5
    if length == 0.0:
        return 0.0, 0.0
    return dx / length, dy / length


def _count_features(features: list[dict[str, object]], geometry_role: str) -> int:
    return sum(
        1
        for feature in features
        if feature.get("properties", {}).get("geometry_role") == geometry_role
    )


_LOCAL_FRAME_BRANCHES = (
    ("upper_lat2", "raw_upper", "upper"),
    ("center_lat0", "raw_center", "center"),
    ("lower_lat1", "raw_lower", "lower"),
)

_SEPARATOR_BRANCHES = (
    ("upper_lat2", "upper", "upper_visibility_limit"),
    ("best_lat0", "best", "best_visibility_point"),
    ("lower_lat1", "lower", "lower_visibility_limit"),
)

_SEPARATOR_TRAJECTORIES = (
    ("upper_lat2", "lon2_deg_360", "lat2_deg", "upper_visibility_limit"),
    ("best_lat0", "lon0_deg_360", "lat0_deg", "best_visibility_point"),
    ("lower_lat1", "lon1_deg_360", "lat1_deg", "lower_visibility_limit"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export legacy section points and triplet lines as GeoJSON.")
    parser.add_argument("--conjunction", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--mode",
        choices=(
            "clean-boundary",
            "debug-sections",
            "perimeter-boundary",
            "dense-perimeter-boundary",
            "smooth-dense-boundary",
            "nose-cap-boundary",
            "multi-nose-cap-boundary",
            "boundary-alternatives",
            "dual-boundary",
            "parabolic-envelope-boundary",
            "apex-closure-boundary",
            "head-cap-boundary",
            "soft-head-boundary",
            "local-head-cap-boundary",
            "tangent-head-closure-boundary",
            "tangent-head-closure-local-frame",
            "parabola-sampled-debug",
            "parabola-sampled-boundary",
            "parabola-envelope-boundary",
            "parabola-envelope-debug",
            "head-diagnostic",
            "separator-diagnostic",
            "parabola-fit-diagnostic",
            "local-frame-diagnostic",
            "cumulative-mask-diagnostic",
            "adaptive-apex-boundary",
            "adaptive-apex-debug",
        ),
        default="perimeter-boundary",
    )
    parser.add_argument("--include-debug", action="store_true")
    parser.add_argument("--include-center-debug", action="store_true")
    parser.add_argument("--interval-minutes", type=int, default=60)
    parser.add_argument("--duration-hours", type=int, default=30)
    parser.add_argument("--samples-per-segment", type=int, default=12)
    parser.add_argument("--samples-per-section", type=int, default=8)
    parser.add_argument("--envelope-strength", type=float, default=1.0)
    parser.add_argument("--tail-count", type=int, default=3)
    parser.add_argument("--apex-samples", type=int, default=48)
    parser.add_argument("--apex-fallback-scale", type=float, default=1.0)
    parser.add_argument("--head-cap-samples", type=int, default=48)
    parser.add_argument("--head-count", type=int, default=3)
    parser.add_argument("--soft-head-samples", type=int, default=64)
    parser.add_argument("--soft-head-tangent-scale", type=float, default=0.35)
    parser.add_argument("--soft-head-max-distance-factor", type=float, default=4.0)
    parser.add_argument("--local-head-samples", type=int, default=64)
    parser.add_argument("--local-head-tangent-scale", type=float, default=0.25)
    parser.add_argument("--local-head-center-pull", type=float, default=0.35)
    parser.add_argument("--local-head-max-radius-factor", type=float, default=1.5)
    parser.add_argument("--tangent-head-samples", type=int, default=64)
    parser.add_argument("--tangent-head-tangent-scale", type=float, default=0.42)
    parser.add_argument("--tangent-head-nose-forward-scale", type=float, default=0.35)
    parser.add_argument("--tangent-head-center-pull", type=float, default=0.15)
    parser.add_argument("--tangent-head-max-radius-factor", type=float, default=1.8)
    parser.add_argument(
        "--tangent-head-preset",
        choices=tuple(TANGENT_HEAD_LOCAL_FRAME_PRESETS.keys()),
        default=None,
    )
    parser.add_argument("--parabola-samples-per-section", type=int, default=21)
    parser.add_argument("--envelope-lon-bin-degrees", type=float, default=2.0)
    parser.add_argument("--diagnostic-sections", type=int, default=4)
    parser.add_argument("--include-head-tangents", action="store_true")
    parser.add_argument("--separator-diagnostic-sections", type=int, default=13)
    parser.add_argument("--include-vertical-scan", action="store_true")
    parser.add_argument("--vertical-scan-samples", type=int, default=41)
    parser.add_argument("--apex-minutes", default=",".join(str(value) for value in DEFAULT_APEX_MINUTES))
    parser.add_argument("--regular-interval-minutes", type=int, default=60)
    parser.add_argument("--mask-lon-step", type=float, default=2.0)
    parser.add_argument("--mask-lat-step", type=float, default=2.0)
    parser.add_argument("--mask-min-lat", type=float, default=-80.0)
    parser.add_argument("--mask-max-lat", type=float, default=80.0)
    parser.add_argument("--mask-interval-minutes", type=int, default=60)
    parser.add_argument("--mask-duration-hours", type=int, default=None)
    parser.add_argument("--parabola-fit-sections", type=int, default=4)
    parser.add_argument("--parabola-fit-samples", type=int, default=64)
    parser.add_argument(
        "--local-frame-reference",
        choices=("center0", "upper0", "auto"),
        default="center0",
    )
    parser.add_argument("--include-local-frame-tangents", action="store_true")
    parser.add_argument("--nose-samples", type=int, default=32)
    parser.add_argument("--nose-section-count", type=int, default=3)
    parser.add_argument(
        "--boundary-construction",
        choices=BOUNDARY_CONSTRUCTIONS,
        default="existing-perimeter",
    )
    parser.add_argument(
        "--longitude-convention",
        choices=(LEGACY_AS_EAST, LEGACY_WEST_POSITIVE),
        default=LEGACY_AS_EAST,
    )
    args = parser.parse_args()

    collection = build_geojson_for_mode(
        parse_utc_datetime(args.conjunction),
        mode=args.mode,
        interval_minutes=args.interval_minutes,
        duration_hours=args.duration_hours,
        longitude_convention=args.longitude_convention,
        include_debug=args.include_debug,
        include_center_debug=args.include_center_debug,
        samples_per_segment=args.samples_per_segment,
        nose_samples=args.nose_samples,
        nose_section_count=args.nose_section_count,
        boundary_construction=args.boundary_construction,
        envelope_strength=args.envelope_strength,
        samples_per_section=args.samples_per_section,
        tail_count=args.tail_count,
        apex_samples=args.apex_samples,
        apex_fallback_scale=args.apex_fallback_scale,
        head_cap_samples=args.head_cap_samples,
        head_count=args.head_count,
        soft_head_samples=args.soft_head_samples,
        soft_head_tangent_scale=args.soft_head_tangent_scale,
        soft_head_max_distance_factor=args.soft_head_max_distance_factor,
        local_head_samples=args.local_head_samples,
        local_head_tangent_scale=args.local_head_tangent_scale,
        local_head_center_pull=args.local_head_center_pull,
        local_head_max_radius_factor=args.local_head_max_radius_factor,
        tangent_head_samples=args.tangent_head_samples,
        tangent_head_tangent_scale=args.tangent_head_tangent_scale,
        tangent_head_nose_forward_scale=args.tangent_head_nose_forward_scale,
        tangent_head_center_pull=args.tangent_head_center_pull,
        tangent_head_max_radius_factor=args.tangent_head_max_radius_factor,
        parabola_samples_per_section=args.parabola_samples_per_section,
        envelope_lon_bin_degrees=args.envelope_lon_bin_degrees,
        diagnostic_sections=args.diagnostic_sections,
        include_head_tangents=args.include_head_tangents,
        separator_diagnostic_sections=args.separator_diagnostic_sections,
        include_vertical_scan=args.include_vertical_scan,
        vertical_scan_samples=args.vertical_scan_samples,
        local_frame_reference=args.local_frame_reference,
        include_local_frame_tangents=args.include_local_frame_tangents,
        tangent_head_preset=args.tangent_head_preset,
        tangent_head_preset_overrides=_tangent_head_cli_overrides(sys.argv[1:]),
        apex_minutes=_parse_apex_minutes(args.apex_minutes),
        regular_interval_minutes=args.regular_interval_minutes,
        mask_lon_step=args.mask_lon_step,
        mask_lat_step=args.mask_lat_step,
        mask_min_lat=args.mask_min_lat,
        mask_max_lat=args.mask_max_lat,
        mask_interval_minutes=args.mask_interval_minutes,
        mask_duration_hours=args.mask_duration_hours,
        parabola_fit_sections=args.parabola_fit_sections,
        parabola_fit_samples=args.parabola_fit_samples,
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    max_lon_jump = max_linestring_longitude_jump(collection)

    print(f"Section count: {collection['properties']['section_count']}")
    print(f"Mode: {collection['properties']['mode']}")
    print(f"Chosen/default longitude convention: {LEGACY_AS_EAST}")
    print(f"Longitude convention: {collection['properties']['longitude_convention']}")
    if args.mode == "debug-sections":
        print(f"Point features: {collection['properties']['point_feature_count']}")
        print(f"Section triplet line features: {collection['properties']['section_triplet_line_count']}")
        print(f"Boundary skeleton features: {collection['properties']['boundary_skeleton_feature_count']}")
    elif args.mode == "perimeter-boundary":
        print(f"Perimeter boundary features: {collection['properties']['perimeter_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "dense-perimeter-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Dense perimeter boundary features: {collection['properties']['dense_perimeter_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "smooth-dense-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Smoothing: {collection['properties']['smoothing']}")
        print(f"Samples per segment: {collection['properties']['samples_per_segment']}")
        print(f"Smooth boundary features: {collection['properties']['smooth_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "nose-cap-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Nose method: {collection['properties']['nose_method']}")
        print(f"Nose samples: {collection['properties']['nose_samples']}")
        print(f"Nose boundary features: {collection['properties']['nose_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "multi-nose-cap-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Nose method: {collection['properties']['nose_method']}")
        print(f"Nose section count: {collection['properties']['nose_section_count']}")
        print(f"Nose samples: {collection['properties']['nose_samples']}")
        print(f"Multi-nose boundary features: {collection['properties']['multi_nose_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "boundary-alternatives":
        print(f"Boundary construction: {collection['properties']['boundary_construction']}")
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Boundary construction features: {collection['properties']['boundary_construction_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "dual-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Upper boundary features: {collection['properties']['upper_boundary_feature_count']}")
        print(f"Lower boundary features: {collection['properties']['lower_boundary_feature_count']}")
        print(f"Center debug features: {collection['properties']['center_debug_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabolic-envelope-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Envelope method: {collection['properties']['envelope_method']}")
        print(f"Envelope strength: {collection['properties']['envelope_strength']}")
        print(f"Samples per section: {collection['properties']['samples_per_section']}")
        print(f"Parabolic envelope features: {collection['properties']['parabolic_envelope_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "apex-closure-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Closure method: {collection['properties']['closure_method']}")
        print(f"Apex method: {collection['properties']['apex_method']}")
        print(f"Tail count: {collection['properties']['tail_count']}")
        print(f"Apex samples: {collection['properties']['apex_samples']}")
        print(f"Apex closure features: {collection['properties']['apex_closure_feature_count']}")
        print(f"Apex debug point features: {collection['properties']['apex_debug_point_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "head-cap-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Head cap method: {collection['properties']['head_cap_method']}")
        print(f"Head cap samples: {collection['properties']['head_cap_samples']}")
        print(f"Head cap features: {collection['properties']['head_cap_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "soft-head-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Head method: {collection['properties']['head_method']}")
        print(f"Head count: {collection['properties']['head_count']}")
        print(f"Soft head samples: {collection['properties']['soft_head_samples']}")
        print(f"Soft head tangent scale: {collection['properties']['soft_head_tangent_scale']}")
        print(f"Soft head features: {collection['properties']['soft_head_feature_count']}")
        print(f"Soft head debug point features: {collection['properties']['soft_head_debug_point_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "local-head-cap-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Head method: {collection['properties']['head_method']}")
        print(f"Local head samples: {collection['properties']['local_head_samples']}")
        print(f"Local head tangent scale: {collection['properties']['local_head_tangent_scale']}")
        print(f"Local head center pull: {collection['properties']['local_head_center_pull']}")
        print(f"Local head max radius factor: {collection['properties']['local_head_max_radius_factor']}")
        print(f"Local head features: {collection['properties']['local_head_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "tangent-head-closure-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Head method: {collection['properties']['head_method']}")
        print(f"Tangent head samples: {collection['properties']['tangent_head_samples']}")
        print(f"Tangent head tangent scale: {collection['properties']['tangent_head_tangent_scale']}")
        print(f"Tangent head nose forward scale: {collection['properties']['tangent_head_nose_forward_scale']}")
        print(f"Tangent head center pull: {collection['properties']['tangent_head_center_pull']}")
        print(f"Tangent head max radius factor: {collection['properties']['tangent_head_max_radius_factor']}")
        print(f"Tangent head features: {collection['properties']['tangent_head_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "tangent-head-closure-local-frame":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Head method: {collection['properties']['head_method']}")
        print(f"Local frame reference: {collection['properties']['local_frame_reference']}")
        print(f"Tangent head preset: {collection['properties']['tangent_head_preset']}")
        raw_jumps = collection["properties"]["raw_max_adjacent_lon_jump"]
        local_jumps = collection["properties"]["local_max_adjacent_lon_jump"]
        for branch in ("upper_lat2", "center_lat0", "lower_lat1"):
            print(f"Raw max adjacent lon jump {branch}: {raw_jumps[branch]:.6f} deg")
            print(f"Local max adjacent lon jump {branch}: {local_jumps[branch]:.6f} deg")
        print(f"Tangent head samples: {collection['properties']['tangent_head_samples']}")
        print(f"Tangent head tangent scale: {collection['properties']['tangent_head_tangent_scale']}")
        print(f"Tangent head nose forward scale: {collection['properties']['tangent_head_nose_forward_scale']}")
        print(f"Tangent head center pull: {collection['properties']['tangent_head_center_pull']}")
        print(f"Tangent head max radius factor: {collection['properties']['tangent_head_max_radius_factor']}")
        print(f"Tangent head local-frame features: {collection['properties']['tangent_head_local_frame_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabola-sampled-debug":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Samples per section: {collection['properties']['samples_per_section']}")
        print(f"Section sample features: {collection['properties']['section_sample_feature_count']}")
        print(f"Control trajectory features: {collection['properties']['control_trajectory_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabola-sampled-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Samples per section: {collection['properties']['samples_per_section']}")
        print(f"Boundary features: {collection['properties']['boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabola-envelope-boundary":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Samples per section: {collection['properties']['samples_per_section']}")
        print(f"Lon bin degrees: {collection['properties']['lon_bin_degrees']}")
        print(f"Upper envelope features: {collection['properties']['upper_envelope_feature_count']}")
        print(f"Lower envelope features: {collection['properties']['lower_envelope_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabola-envelope-debug":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Samples per section: {collection['properties']['samples_per_section']}")
        print(f"Lon bin degrees: {collection['properties']['lon_bin_degrees']}")
        print(f"Debug sample section features: {collection['properties']['debug_sample_section_feature_count']}")
        print(f"Raw trajectory features: {collection['properties']['raw_trajectory_feature_count']}")
        print(f"Envelope features: {collection['properties']['envelope_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "head-diagnostic":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Diagnostic section count: {collection['properties']['diagnostic_section_count']}")
        print(f"Point features: {collection['properties']['point_feature_count']}")
        print(f"Polyline features: {collection['properties']['polyline_feature_count']}")
        print(f"Triplet features: {collection['properties']['triplet_feature_count']}")
        print(f"Tangent features: {collection['properties']['tangent_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "separator-diagnostic":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Diagnostic section count: {collection['properties']['diagnostic_section_count']}")
        print(f"Vertical scan included: {collection['properties']['include_vertical_scan']}")
        print(f"Vertical scan samples: {collection['properties']['vertical_scan_samples']}")
        print(f"Point features: {collection['properties']['point_feature_count']}")
        print(f"Trajectory features: {collection['properties']['trajectory_feature_count']}")
        print(f"Triplet features: {collection['properties']['triplet_feature_count']}")
        print(f"Vertical scan features: {collection['properties']['vertical_scan_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "local-frame-diagnostic":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Diagnostic section count: {collection['properties']['diagnostic_section_count']}")
        print(f"Local frame reference: {collection['properties']['local_frame_reference']}")
        print(f"Point features: {collection['properties']['point_feature_count']}")
        print(f"Polyline features: {collection['properties']['polyline_feature_count']}")
        print(f"Tangent features: {collection['properties']['tangent_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
        raw_jumps = collection["properties"]["raw_max_adjacent_lon_jump"]
        local_jumps = collection["properties"]["local_max_adjacent_lon_jump"]
        for branch in ("upper_lat2", "center_lat0", "lower_lat1"):
            print(f"Raw max adjacent lon jump {branch}: {raw_jumps[branch]:.6f} deg")
            print(f"Local max adjacent lon jump {branch}: {local_jumps[branch]:.6f} deg")
    elif args.mode == "adaptive-apex-boundary":
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Apex minutes: {collection['properties']['apex_minutes']}")
        print(f"Regular interval minutes: {collection['properties']['regular_interval_minutes']}")
        print(f"Boundary features: {collection['properties']['boundary_feature_count']}")
        print(f"Upper point count: {collection['properties']['upper_point_count']}")
        print(f"Lower point count: {collection['properties']['lower_point_count']}")
        raw_jumps = collection["properties"]["raw_max_adjacent_lon_jump"]
        local_jumps = collection["properties"]["local_max_adjacent_lon_jump"]
        for branch in ("upper_lat2", "center_lat0", "lower_lat1"):
            print(f"Raw max adjacent lon jump {branch}: {raw_jumps[branch]:.6f} deg")
            print(f"Local max adjacent lon jump {branch}: {local_jumps[branch]:.6f} deg")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "adaptive-apex-debug":
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Apex minutes: {collection['properties']['apex_minutes']}")
        print(f"Regular interval minutes: {collection['properties']['regular_interval_minutes']}")
        print(f"Point features: {collection['properties']['point_feature_count']}")
        print(f"Triplet features: {collection['properties']['triplet_feature_count']}")
        print(f"Trajectory features: {collection['properties']['trajectory_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "cumulative-mask-diagnostic":
        print(f"Grid lon step: {collection['properties']['mask_lon_step']}")
        print(f"Grid lat step: {collection['properties']['mask_lat_step']}")
        print(f"Mask min lat: {collection['properties']['mask_min_lat']}")
        print(f"Mask max lat: {collection['properties']['mask_max_lat']}")
        print(f"Mask interval minutes: {collection['properties']['mask_interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Paint samples: {collection['properties']['paint_sample_count']}")
        print(f"Painted visible cells: {collection['properties']['visible_cell_count']}")
        print(f"Boundary cells: {collection['properties']['boundary_cell_count']}")
        print(f"Raw trajectory features: {collection['properties']['raw_trajectory_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    elif args.mode == "parabola-fit-diagnostic":
        print(f"Interval minutes: {collection['properties']['interval_minutes']}")
        print(f"Duration hours: {collection['properties']['duration_hours']}")
        print(f"Diagnostic section count: {collection['properties']['diagnostic_section_count']}")
        print(f"Samples per curve: {collection['properties']['samples_per_curve']}")
        print(f"Vertex features: {collection['properties']['vertex_feature_count']}")
        print(f"Near-linear sections: {collection['properties']['near_linear_section_count']}")
        print(f"Section0 vertex lon/lat: {collection['properties']['section0_vertex_lonlat']}")
        print(f"Section0 vertex relative to best: {collection['properties']['section0_vertex_relative_to_best']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    else:
        print(f"Clean boundary features: {collection['properties']['clean_boundary_feature_count']}")
        print(f"First visibility marker features: {collection['properties']['first_visibility_marker_feature_count']}")
    print(f"Total features: {collection['properties']['total_feature_count']}")
    print(f"Max longitude jump in output LineStrings: {max_lon_jump:.6f} deg")
    marker = _first_marker_lonlat(collection)
    if marker is not None:
        print(f"First marker lon/lat: {marker[0]:.6f}, {marker[1]:.6f}")
    apex = collection["properties"].get("apex_lonlat")
    if apex is not None:
        print(f"Apex lon/lat: {apex[0]:.6f}, {apex[1]:.6f}")
    soft_head = collection["properties"].get("soft_head_lonlat")
    if soft_head is not None:
        print(f"Soft head lon/lat: {soft_head[0]:.6f}, {soft_head[1]:.6f}")
    print(f"Output: {output_path}")


def _first_marker_lonlat(collection: dict[str, object]) -> list[float] | None:
    for feature in collection.get("features", []):
        if feature.get("properties", {}).get("geometry_role") == "first_visibility_marker":
            return feature["geometry"]["coordinates"]
    return None


def _tangent_head_cli_overrides(argv: list[str]) -> set[str]:
    flag_to_key = {
        "--tangent-head-samples": "samples",
        "--tangent-head-tangent-scale": "tangent_scale",
        "--tangent-head-nose-forward-scale": "nose_forward_scale",
        "--tangent-head-center-pull": "center_pull",
        "--tangent-head-max-radius-factor": "max_radius_factor",
    }
    overrides = set()
    for arg in argv:
        flag = arg.split("=", 1)[0]
        if flag in flag_to_key:
            overrides.add(flag_to_key[flag])
    return overrides


def _parse_apex_minutes(value: str) -> list[int]:
    if not value.strip():
        return list(DEFAULT_APEX_MINUTES)
    return [int(part.strip()) for part in value.split(",") if part.strip()]


if __name__ == "__main__":
    main()
