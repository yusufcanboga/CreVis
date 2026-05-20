"""Minimal Flask web UI for crescent visibility map presentation."""

from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from src.geojson_exporter import LEGACY_AS_EAST
from src.legacy_geojson import build_geojson_for_mode, parse_utc_datetime
from src.web_geojson_presentation import prepare_web_map_geojson


app = Flask(__name__)


WEB_MODES = {
    "standard": {
        "backend_mode": "tangent-head-closure-local-frame",
        "label": "Standard Boundary",
    },
    "raw": {
        "backend_mode": "dual-boundary",
        "label": "Raw Visibility Limits",
    },
}


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/visibility-map")
def visibility_map():
    payload = request.get_json(silent=True) or {}
    conjunction = payload.get("conjunction")
    mode = payload.get("mode", "standard")
    include_fill = bool(payload.get("fill", True))

    if not isinstance(conjunction, str) or not conjunction.strip():
        return jsonify({"error": "conjunction is required"}), 400
    if mode not in WEB_MODES:
        return jsonify({"error": f"invalid mode: {mode}"}), 400

    try:
        conjunction_dt = parse_utc_datetime(conjunction.strip())
        collection = build_geojson_for_mode(
            conjunction_dt,
            mode=WEB_MODES[mode]["backend_mode"],
            interval_minutes=60,
            duration_hours=12,
            longitude_convention=LEGACY_AS_EAST,
            local_frame_reference="center0",
        )
        properties = dict(collection.get("properties", {}))
        properties["web_mode"] = mode
        properties["web_mode_label"] = WEB_MODES[mode]["label"]
        properties["backend_mode"] = WEB_MODES[mode]["backend_mode"]
        properties["fill_requested"] = include_fill
        collection["properties"] = properties
        fill_source_collection = None
        if include_fill and mode == "standard":
            fill_source_collection = build_geojson_for_mode(
                conjunction_dt,
                mode="dual-boundary",
                interval_minutes=60,
                duration_hours=12,
                longitude_convention=LEGACY_AS_EAST,
                local_frame_reference="center0",
            )
        collection = prepare_web_map_geojson(
            collection,
            include_fill=include_fill,
            fill_source_collection_geojson=fill_source_collection,
            displayed_boundary=WEB_MODES[mode]["backend_mode"],
        )
        return jsonify(collection)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:  # pragma: no cover - defensive web boundary
        return jsonify({"error": f"visibility map generation failed: {exc}"}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
