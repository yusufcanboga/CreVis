"""Batch dense perimeter GeoJSON generation for visual comparison."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .geojson_exporter import LEGACY_AS_EAST, max_linestring_longitude_jump
from .legacy_geojson import (
    BOUNDARY_CONSTRUCTIONS,
    build_geojson_for_mode,
    parse_utc_datetime,
)
from .tangent_head_presets import TANGENT_HEAD_LOCAL_FRAME_PRESETS
from .adaptive_apex_sections import DEFAULT_APEX_MINUTES


BATCH_VARIANTS = [
    (60, 12),
    (60, 18),
    (60, 24),
    (60, 30),
    (30, 12),
    (30, 18),
    (30, 24),
]


def build_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    for interval_minutes, duration_hours in BATCH_VARIANTS:
        collection = build_geojson_for_mode(
            conjunction,
            mode="dense-perimeter-boundary",
            interval_minutes=interval_minutes,
            duration_hours=duration_hours,
            longitude_convention=LEGACY_AS_EAST,
        )
        output_path = output_dir / (
            f"{prefix}_dense_perimeter_{interval_minutes}m_{duration_hours}h.geojson"
        )
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summary = {
            "output_path": str(output_path),
            "interval_minutes": interval_minutes,
            "duration_hours": duration_hours,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
        }
        summaries.append(summary)
    return summaries


def build_boundary_alternatives_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    for boundary_construction in BOUNDARY_CONSTRUCTIONS:
        collection = build_geojson_for_mode(
            conjunction,
            mode="boundary-alternatives",
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            boundary_construction=boundary_construction,
        )
        output_path = output_dir / (
            f"{prefix}_boundary_{boundary_construction.replace('-', '_')}.geojson"
        )
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "boundary_construction": boundary_construction,
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
            }
        )
    return summaries


def build_dual_boundary_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("dual_boundary", False),
        ("dual_boundary_with_center", True),
    ]
    summaries = []
    for suffix, include_center_debug in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode="dual-boundary",
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            include_center_debug=include_center_debug,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": "dual-boundary",
                "include_center_debug": include_center_debug,
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
            }
        )
    return summaries


def build_parabolic_envelope_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="parabolic-envelope-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        envelope_strength=1.0,
        samples_per_section=8,
    )
    output_path = output_dir / f"{prefix}_parabolic_envelope_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "parabolic-envelope-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "envelope_strength": collection["properties"]["envelope_strength"],
            "samples_per_section": collection["properties"]["samples_per_section"],
        }
    ]


def build_apex_closure_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="apex-closure-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tail_count=3,
        apex_samples=48,
        apex_fallback_scale=1.0,
    )
    output_path = output_dir / f"{prefix}_apex_closure_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "apex-closure-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "tail_count": collection["properties"]["tail_count"],
            "apex_samples": collection["properties"]["apex_samples"],
            "apex_lonlat": collection["properties"]["apex_lonlat"],
        }
    ]


def build_head_cap_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="head-cap-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        head_cap_samples=48,
    )
    output_path = output_dir / f"{prefix}_head_cap_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "head-cap-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "head_cap_samples": collection["properties"]["head_cap_samples"],
        }
    ]


def build_soft_head_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="soft-head-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        head_count=3,
        soft_head_samples=64,
        soft_head_tangent_scale=0.35,
        soft_head_max_distance_factor=4.0,
    )
    output_path = output_dir / f"{prefix}_soft_head_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "soft-head-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "head_method": collection["properties"]["head_method"],
            "head_count": collection["properties"]["head_count"],
            "soft_head_samples": collection["properties"]["soft_head_samples"],
            "soft_head_tangent_scale": collection["properties"]["soft_head_tangent_scale"],
            "soft_head_lonlat": collection["properties"]["soft_head_lonlat"],
        }
    ]


def build_local_head_cap_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="local-head-cap-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        local_head_samples=64,
        local_head_tangent_scale=0.25,
        local_head_center_pull=0.35,
        local_head_max_radius_factor=1.5,
    )
    output_path = output_dir / f"{prefix}_local_head_cap_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "local-head-cap-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "local_head_samples": collection["properties"]["local_head_samples"],
            "local_head_tangent_scale": collection["properties"]["local_head_tangent_scale"],
            "local_head_center_pull": collection["properties"]["local_head_center_pull"],
            "local_head_max_radius_factor": collection["properties"]["local_head_max_radius_factor"],
        }
    ]


def build_tangent_head_closure_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="tangent-head-closure-boundary",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_samples=64,
        tangent_head_tangent_scale=0.42,
        tangent_head_nose_forward_scale=0.35,
        tangent_head_center_pull=0.15,
        tangent_head_max_radius_factor=1.8,
    )
    output_path = output_dir / f"{prefix}_tangent_head_closure_boundary.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "tangent-head-closure-boundary",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "tangent_head_samples": collection["properties"]["tangent_head_samples"],
            "tangent_head_tangent_scale": collection["properties"]["tangent_head_tangent_scale"],
            "tangent_head_nose_forward_scale": collection["properties"]["tangent_head_nose_forward_scale"],
            "tangent_head_center_pull": collection["properties"]["tangent_head_center_pull"],
            "tangent_head_max_radius_factor": collection["properties"]["tangent_head_max_radius_factor"],
        }
    ]


def build_tangent_head_closure_local_frame_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="tangent-head-closure-local-frame",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_samples=64,
        tangent_head_tangent_scale=0.42,
        tangent_head_nose_forward_scale=0.35,
        tangent_head_center_pull=0.15,
        tangent_head_max_radius_factor=1.8,
        local_frame_reference="center0",
    )
    output_path = output_dir / f"{prefix}_tangent_head_closure_local_frame.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "tangent-head-closure-local-frame",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "local_frame_reference": collection["properties"]["local_frame_reference"],
            "raw_max_adjacent_lon_jump": collection["properties"]["raw_max_adjacent_lon_jump"],
            "local_max_adjacent_lon_jump": collection["properties"]["local_max_adjacent_lon_jump"],
            "tangent_head_samples": collection["properties"]["tangent_head_samples"],
            "tangent_head_tangent_scale": collection["properties"]["tangent_head_tangent_scale"],
            "tangent_head_nose_forward_scale": collection["properties"]["tangent_head_nose_forward_scale"],
            "tangent_head_center_pull": collection["properties"]["tangent_head_center_pull"],
            "tangent_head_max_radius_factor": collection["properties"]["tangent_head_max_radius_factor"],
        }
    ]


def build_tangent_head_local_frame_presets_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    manifest = {
        "prefix": prefix,
        "conjunction": conjunction.isoformat().replace("+00:00", "Z"),
        "mode": "tangent-head-closure-local-frame",
        "presets": [],
    }
    for preset_name, params in TANGENT_HEAD_LOCAL_FRAME_PRESETS.items():
        collection = build_geojson_for_mode(
            conjunction,
            mode="tangent-head-closure-local-frame",
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            local_frame_reference="center0",
            tangent_head_preset=preset_name,
        )
        output_path = output_dir / f"{prefix}_tangent_head_local_frame_{preset_name}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summary = {
            "output_path": str(output_path),
            "mode": "tangent-head-closure-local-frame",
            "preset": preset_name,
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "local_frame_reference": collection["properties"]["local_frame_reference"],
            "raw_max_adjacent_lon_jump": collection["properties"]["raw_max_adjacent_lon_jump"],
            "local_max_adjacent_lon_jump": collection["properties"]["local_max_adjacent_lon_jump"],
            "params": dict(params),
        }
        summaries.append(summary)
        manifest["presets"].append(
            {
                "name": preset_name,
                "output": str(output_path),
                "features": summary["feature_count"],
                "max_geojson_jump": summary["max_lon_jump"],
                "first_marker": marker,
                "raw_jumps": summary["raw_max_adjacent_lon_jump"],
                "local_jumps": summary["local_max_adjacent_lon_jump"],
                "params": dict(params),
            }
        )
    manifest_path = output_dir / f"{prefix}_tangent_head_local_frame_presets_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    for summary in summaries:
        summary["manifest_path"] = str(manifest_path)
    return summaries


def build_adaptive_apex_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("adaptive_apex_boundary", "adaptive-apex-boundary"),
        ("adaptive_apex_debug", "adaptive-apex-debug"),
    ]
    summaries = []
    for suffix, mode in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode=mode,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            apex_minutes=list(DEFAULT_APEX_MINUTES),
            regular_interval_minutes=60,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": mode,
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
                "apex_minutes": collection["properties"]["apex_minutes"],
                "regular_interval_minutes": collection["properties"]["regular_interval_minutes"],
            }
        )
    return summaries


def build_parabola_sampled_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("parabola_sampled_debug", "parabola-sampled-debug"),
        ("parabola_sampled_boundary", "parabola-sampled-boundary"),
    ]
    summaries = []
    for suffix, mode in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode=mode,
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            parabola_samples_per_section=21,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": mode,
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
                "samples_per_section": collection["properties"]["samples_per_section"],
            }
        )
    return summaries


def build_parabola_envelope_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("parabola_envelope_boundary", "parabola-envelope-boundary"),
        ("parabola_envelope_debug", "parabola-envelope-debug"),
    ]
    summaries = []
    for suffix, mode in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode=mode,
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            parabola_samples_per_section=21,
            envelope_lon_bin_degrees=2.0,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": mode,
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
                "samples_per_section": collection["properties"]["samples_per_section"],
                "lon_bin_degrees": collection["properties"]["lon_bin_degrees"],
            }
        )
    return summaries


def build_head_diagnostic_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("head_diagnostic", False),
        ("head_diagnostic_with_tangents", True),
    ]
    summaries = []
    for suffix, include_head_tangents in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode="head-diagnostic",
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            diagnostic_sections=4,
            include_head_tangents=include_head_tangents,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": "head-diagnostic",
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "diagnostic_section_count": collection["properties"]["diagnostic_section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
                "include_head_tangents": include_head_tangents,
            }
        )
    return summaries


def build_local_frame_diagnostic_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants = [
        ("local_frame_diagnostic", False),
        ("local_frame_diagnostic_with_tangents", True),
    ]
    summaries = []
    for suffix, include_local_frame_tangents in variants:
        collection = build_geojson_for_mode(
            conjunction,
            mode="local-frame-diagnostic",
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            diagnostic_sections=4,
            local_frame_reference="center0",
            include_local_frame_tangents=include_local_frame_tangents,
        )
        output_path = output_dir / f"{prefix}_{suffix}.geojson"
        output_path.write_text(
            json.dumps(collection, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        marker = _first_marker_lonlat(collection)
        summaries.append(
            {
                "output_path": str(output_path),
                "mode": "local-frame-diagnostic",
                "interval_minutes": 60,
                "duration_hours": 12,
                "section_count": collection["properties"]["section_count"],
                "diagnostic_section_count": collection["properties"]["diagnostic_section_count"],
                "feature_count": len(collection["features"]),
                "max_lon_jump": max_linestring_longitude_jump(collection),
                "first_marker_lonlat": marker,
                "longitude_convention": collection["properties"]["longitude_convention"],
                "local_frame_reference": collection["properties"]["local_frame_reference"],
                "include_local_frame_tangents": include_local_frame_tangents,
                "raw_max_adjacent_lon_jump": collection["properties"]["raw_max_adjacent_lon_jump"],
                "local_max_adjacent_lon_jump": collection["properties"]["local_max_adjacent_lon_jump"],
            }
        )
    return summaries


def build_separator_diagnostic_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="separator-diagnostic",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        separator_diagnostic_sections=13,
        include_vertical_scan=True,
        vertical_scan_samples=41,
    )
    output_path = output_dir / f"{prefix}_separator_diagnostic.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "separator-diagnostic",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "diagnostic_section_count": collection["properties"]["diagnostic_section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "include_vertical_scan": collection["properties"]["include_vertical_scan"],
            "vertical_scan_samples": collection["properties"]["vertical_scan_samples"],
        }
    ]


def build_cumulative_mask_diagnostic_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="cumulative-mask-diagnostic",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        mask_lon_step=2.0,
        mask_lat_step=2.0,
        mask_min_lat=-80.0,
        mask_max_lat=80.0,
        mask_interval_minutes=60,
    )
    output_path = output_dir / f"{prefix}_cumulative_mask_diagnostic.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "cumulative-mask-diagnostic",
            "interval_minutes": collection["properties"]["mask_interval_minutes"],
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "mask_lon_step": collection["properties"]["mask_lon_step"],
            "mask_lat_step": collection["properties"]["mask_lat_step"],
            "mask_interval_minutes": collection["properties"]["mask_interval_minutes"],
            "visible_cell_count": collection["properties"]["visible_cell_count"],
            "boundary_cell_count": collection["properties"]["boundary_cell_count"],
        }
    ]


def build_parabola_fit_diagnostic_batch_geojson(
    conjunction,
    prefix: str,
    output_dir: Path,
) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_geojson_for_mode(
        conjunction,
        mode="parabola-fit-diagnostic",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        parabola_fit_sections=4,
        parabola_fit_samples=64,
    )
    output_path = output_dir / f"{prefix}_parabola_fit_diagnostic.geojson"
    output_path.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    marker = _first_marker_lonlat(collection)
    return [
        {
            "output_path": str(output_path),
            "mode": "parabola-fit-diagnostic",
            "interval_minutes": 60,
            "duration_hours": 12,
            "section_count": collection["properties"]["section_count"],
            "diagnostic_section_count": collection["properties"]["diagnostic_section_count"],
            "feature_count": len(collection["features"]),
            "max_lon_jump": max_linestring_longitude_jump(collection),
            "first_marker_lonlat": marker,
            "longitude_convention": collection["properties"]["longitude_convention"],
            "samples_per_curve": collection["properties"]["samples_per_curve"],
            "vertex_feature_count": collection["properties"]["vertex_feature_count"],
            "near_linear_section_count": collection["properties"]["near_linear_section_count"],
            "section0_vertex_lonlat": collection["properties"]["section0_vertex_lonlat"],
            "section0_vertex_relative_to_best": collection["properties"][
                "section0_vertex_relative_to_best"
            ],
        }
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch dense perimeter GeoJSON outputs.")
    parser.add_argument("--conjunction", required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--boundary-alternatives", action="store_true")
    parser.add_argument("--dual-boundary", action="store_true")
    parser.add_argument("--parabolic-envelope", action="store_true")
    parser.add_argument("--apex-closure", action="store_true")
    parser.add_argument("--head-cap", action="store_true")
    parser.add_argument("--soft-head", action="store_true")
    parser.add_argument("--local-head-cap", action="store_true")
    parser.add_argument("--tangent-head-closure", action="store_true")
    parser.add_argument("--tangent-head-closure-local-frame", action="store_true")
    parser.add_argument("--tangent-head-local-frame-presets", action="store_true")
    parser.add_argument("--adaptive-apex", action="store_true")
    parser.add_argument("--parabola-sampled", action="store_true")
    parser.add_argument("--parabola-envelope", action="store_true")
    parser.add_argument("--head-diagnostic", action="store_true")
    parser.add_argument("--separator-diagnostic", action="store_true")
    parser.add_argument("--cumulative-mask-diagnostic", action="store_true")
    parser.add_argument("--parabola-fit-diagnostic", action="store_true")
    parser.add_argument("--local-frame-diagnostic", action="store_true")
    args = parser.parse_args()

    conjunction = parse_utc_datetime(args.conjunction)
    if args.boundary_alternatives:
        summaries = build_boundary_alternatives_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.dual_boundary:
        summaries = build_dual_boundary_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.parabolic_envelope:
        summaries = build_parabolic_envelope_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.apex_closure:
        summaries = build_apex_closure_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.head_cap:
        summaries = build_head_cap_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.soft_head:
        summaries = build_soft_head_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.local_head_cap:
        summaries = build_local_head_cap_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.tangent_head_closure:
        summaries = build_tangent_head_closure_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.tangent_head_closure_local_frame:
        summaries = build_tangent_head_closure_local_frame_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.tangent_head_local_frame_presets:
        summaries = build_tangent_head_local_frame_presets_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.adaptive_apex:
        summaries = build_adaptive_apex_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.parabola_sampled:
        summaries = build_parabola_sampled_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.parabola_envelope:
        summaries = build_parabola_envelope_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.head_diagnostic:
        summaries = build_head_diagnostic_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.separator_diagnostic:
        summaries = build_separator_diagnostic_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.cumulative_mask_diagnostic:
        summaries = build_cumulative_mask_diagnostic_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.parabola_fit_diagnostic:
        summaries = build_parabola_fit_diagnostic_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    elif args.local_frame_diagnostic:
        summaries = build_local_frame_diagnostic_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    else:
        summaries = build_batch_geojson(
            conjunction,
            args.prefix,
            Path(args.output_dir),
        )
    for summary in summaries:
        marker = summary["first_marker_lonlat"]
        print(f"Output: {summary['output_path']}")
        if "boundary_construction" in summary:
            print(f"  boundary_construction: {summary['boundary_construction']}")
        if "mode" in summary:
            print(f"  mode: {summary['mode']}")
        if "include_center_debug" in summary:
            print(f"  include_center_debug: {summary['include_center_debug']}")
        if "include_head_tangents" in summary:
            print(f"  include_head_tangents: {summary['include_head_tangents']}")
        if "include_vertical_scan" in summary:
            print(f"  include_vertical_scan: {summary['include_vertical_scan']}")
        if "vertical_scan_samples" in summary:
            print(f"  vertical_scan_samples: {summary['vertical_scan_samples']}")
        if "mask_lon_step" in summary:
            print(f"  mask_lon_step: {summary['mask_lon_step']}")
        if "mask_lat_step" in summary:
            print(f"  mask_lat_step: {summary['mask_lat_step']}")
        if "mask_interval_minutes" in summary:
            print(f"  mask_interval_minutes: {summary['mask_interval_minutes']}")
        if "visible_cell_count" in summary:
            print(f"  visible_cell_count: {summary['visible_cell_count']}")
        if "boundary_cell_count" in summary:
            print(f"  boundary_cell_count: {summary['boundary_cell_count']}")
        if "samples_per_curve" in summary:
            print(f"  samples_per_curve: {summary['samples_per_curve']}")
        if "vertex_feature_count" in summary:
            print(f"  vertex_feature_count: {summary['vertex_feature_count']}")
        if "near_linear_section_count" in summary:
            print(f"  near_linear_section_count: {summary['near_linear_section_count']}")
        if "section0_vertex_lonlat" in summary:
            print(f"  section0_vertex_lonlat: {summary['section0_vertex_lonlat']}")
        if "section0_vertex_relative_to_best" in summary:
            print(f"  section0_vertex_relative_to_best: {summary['section0_vertex_relative_to_best']}")
        if "include_local_frame_tangents" in summary:
            print(f"  include_local_frame_tangents: {summary['include_local_frame_tangents']}")
        if "local_frame_reference" in summary:
            print(f"  local_frame_reference: {summary['local_frame_reference']}")
        if "preset" in summary:
            print(f"  preset: {summary['preset']}")
        if "envelope_strength" in summary:
            print(f"  envelope_strength: {summary['envelope_strength']}")
        if "samples_per_section" in summary:
            print(f"  samples_per_section: {summary['samples_per_section']}")
        if "apex_minutes" in summary:
            print(f"  apex_minutes: {summary['apex_minutes']}")
        if "regular_interval_minutes" in summary:
            print(f"  regular_interval_minutes: {summary['regular_interval_minutes']}")
        if "lon_bin_degrees" in summary:
            print(f"  lon_bin_degrees: {summary['lon_bin_degrees']}")
        if "tail_count" in summary:
            print(f"  tail_count: {summary['tail_count']}")
        if "apex_samples" in summary:
            print(f"  apex_samples: {summary['apex_samples']}")
        if "apex_lonlat" in summary:
            apex = summary["apex_lonlat"]
            print(f"  apex_lonlat: {apex[0]:.6f}, {apex[1]:.6f}")
        if "head_cap_samples" in summary:
            print(f"  head_cap_samples: {summary['head_cap_samples']}")
        if "head_method" in summary:
            print(f"  head_method: {summary['head_method']}")
        if "head_count" in summary:
            print(f"  head_count: {summary['head_count']}")
        if "soft_head_samples" in summary:
            print(f"  soft_head_samples: {summary['soft_head_samples']}")
        if "soft_head_tangent_scale" in summary:
            print(f"  soft_head_tangent_scale: {summary['soft_head_tangent_scale']}")
        if "soft_head_lonlat" in summary:
            soft_head = summary["soft_head_lonlat"]
            print(f"  soft_head_lonlat: {soft_head[0]:.6f}, {soft_head[1]:.6f}")
        if "local_head_samples" in summary:
            print(f"  local_head_samples: {summary['local_head_samples']}")
        if "local_head_tangent_scale" in summary:
            print(f"  local_head_tangent_scale: {summary['local_head_tangent_scale']}")
        if "local_head_center_pull" in summary:
            print(f"  local_head_center_pull: {summary['local_head_center_pull']}")
        if "local_head_max_radius_factor" in summary:
            print(f"  local_head_max_radius_factor: {summary['local_head_max_radius_factor']}")
        if "tangent_head_samples" in summary:
            print(f"  tangent_head_samples: {summary['tangent_head_samples']}")
        if "tangent_head_tangent_scale" in summary:
            print(f"  tangent_head_tangent_scale: {summary['tangent_head_tangent_scale']}")
        if "tangent_head_nose_forward_scale" in summary:
            print(f"  tangent_head_nose_forward_scale: {summary['tangent_head_nose_forward_scale']}")
        if "tangent_head_center_pull" in summary:
            print(f"  tangent_head_center_pull: {summary['tangent_head_center_pull']}")
        if "tangent_head_max_radius_factor" in summary:
            print(f"  tangent_head_max_radius_factor: {summary['tangent_head_max_radius_factor']}")
        if "params" in summary:
            print(f"  params: {summary['params']}")
        print(f"  interval_minutes: {summary['interval_minutes']}")
        print(f"  duration_hours: {summary['duration_hours']}")
        print(f"  section_count: {summary['section_count']}")
        if "diagnostic_section_count" in summary:
            print(f"  diagnostic_section_count: {summary['diagnostic_section_count']}")
        print(f"  feature_count: {summary['feature_count']}")
        print(f"  max_lon_jump: {summary['max_lon_jump']:.6f}")
        if marker is not None:
            print(f"  first_marker_lonlat: {marker[0]:.6f}, {marker[1]:.6f}")
        if "raw_max_adjacent_lon_jump" in summary:
            for branch, jump in summary["raw_max_adjacent_lon_jump"].items():
                print(f"  raw_max_adjacent_lon_jump_{branch}: {jump:.6f}")
        if "local_max_adjacent_lon_jump" in summary:
            for branch, jump in summary["local_max_adjacent_lon_jump"].items():
                print(f"  local_max_adjacent_lon_jump_{branch}: {jump:.6f}")
        print(f"  longitude_convention: {summary['longitude_convention']}")
        if "manifest_path" in summary:
            print(f"  manifest: {summary['manifest_path']}")
    print(f"Generated files: {len(summaries)}")


def _first_marker_lonlat(collection: dict[str, object]) -> list[float] | None:
    for feature in collection.get("features", []):
        if feature.get("properties", {}).get("geometry_role") == "first_visibility_marker":
            return feature["geometry"]["coordinates"]
    return None


if __name__ == "__main__":
    main()
