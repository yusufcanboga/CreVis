# Ozlem Crescent Visibility Engine

This repository starts the crescent visibility project from a small, testable
core. The first milestone is not a web interface; it is the engine that can
produce first-visibility reference times and best visibility points from a
conjunction time.

## Current Architecture

- `src/ozlem_criterion.py` implements the sea-level Ozlem visibility formula:
  `V = -0.28 / tan(M + 1.5) - S + 6 * sqrt(W) - 4.9`.
- `src/astro_adapter.py` exposes one standard `sun_moon_state(dt_utc)` shape for
  Sun/Moon RA, Dec, lunar horizontal parallax, elongation, and crescent width.
  The adapter prefers Skyfield/JPL DE421 when available and falls back to the
  compact built-in formulae.
- `src/topocentric.py` converts RA/Dec to altitude and azimuth for a given
  latitude, longitude, and UTC time.
- `src/visibility.py` contains the central `visibility_at(dt, lat, lon)` call.
- `src/best_point.py` searches the Ozlem best-point locus: DAZ near zero and
  Moon altitude near 2.5 degrees.
- `src/reference_first_visibility.py` reproduces the AY_ALGORITMA reference
  timing mode where Sun-Moon angular distance reaches 8 degrees.
- `src/first_visibility.py` exposes the CLI and keeps both first-visibility
  modes selectable.

Yallop/Odeh zone logic is intentionally not used.

## Run

```powershell
py -3 -m src.first_visibility --conjunction "2016-01-10T01:31:00Z" --method elongation-8deg
py -3 -m src.first_visibility --conjunction "2016-02-08T14:39:00Z" --method elongation-8deg
py -3 -m src.first_visibility --conjunction "2016-01-10T01:31:00Z" --method ozlem-v0
```

`elongation-8deg` is the default for now because it is the reference mode used
to align with `Koordinat ve harita.pdf` before any map geometry is built.

## Test

```powershell
py -3 -m pytest
```

## AY_ALGORITMA Reference

`Koordinat ve harita.pdf` reports January 2016 first visibility at
`2016-01-10 14:21:36 UTC` and February 2016 around `2016-02-09 04:28 UTC`.
Those rows match the legacy `AY_ALGORITMA.txt` workflow where the first instant
is found from `DISTANT = 8 deg`.

In `AY_ALGORITMA.txt`, `D11` is calculated in lines 3180-3190 as the angular
distance between Sun and Moon and printed as `DISTANT`. Lines 230-270 then
sample `D11` around the conjunction-derived date: first at `N9 + .9`, then
`.6` days earlier. The expression
`N8 = N + .6 * (8 - D11) / (D2 - D11)` linearly interpolates between those two
samples to estimate the time when `DISTANT` reaches 8 degrees, after which
`GOSUB 4000` refines the root.

There are now two first-visibility modes:

- `elongation-8deg`: AY_ALGORITMA / Koordinat ve Harita reference mode. This is
  the default while validating the PDF examples.
- `ozlem-v0`: the direct sea-level Ozlem criterion mode, where the first instant
  is the first best-point time with `V >= 0`.

Before moving to latitude limits, parabola tracking, GeoJSON, or any map layer,
the January and February 2016 reference dates should pass in `elongation-8deg`
mode.

## Reference Coordinate Debug

The next diagnostic layer compares the current `best_point`, topocentric, and
coordinate conventions with the `LATITUDE 2/0/1` and `LONGITUDE 2/0/1` rows in
`Koordinat ve harita.pdf`. This is a measurement tool only; it does not create
latitude limits, GeoJSON, or a map.

```powershell
py -3 -m src.reference_coordinates --case jan-2016
py -3 -m src.reference_coordinates --case feb-2016
```

The report compares the computed best point with PDF `LATITUDE 0 / LONGITUDE 0`
without assuming those fields are exactly the same concept.

## PDF Coordinate Generation

The coordinates printed in `Koordinat ve harita.pdf` are not produced from the
current `find_best_point()` result. They come from the legacy coordinate block
in `AY_ALGORITMA.txt`, where lines 3500-3770 compute:

- `E9/E0/E8` -> `LATITUDE 2/0/1`
- `B9/B0/B8` -> `LONGITUDE 2/0/1`
- `Z` -> `MOON'S ALT.`

That block is now isolated in `src/legacy_coordinates.py` as
`compute_legacy_coordinates_from_state()`. Map/table coordinate validation
should use this legacy coordinate port. `find_best_point()` remains separate
for the later Ozlem parabola / smart-search workflow.

## Legacy Sections

A single first-visibility instant is not enough to reproduce the `Koordinat ve
harita.pdf` tables. The PDF prints the first visibility row and then five
standard 6-hour clock sections. `src/legacy_sections.py` builds that table:
section 0 is the exact `elongation-8deg` first visibility time, section 1 is the
next UTC boundary among `00:00`, `06:00`, `12:00`, `18:00`, and later sections
advance by 6 hours.

```powershell
py -3 -m src.legacy_sections --conjunction "2016-01-10T01:31:00Z"
py -3 -m src.legacy_sections --conjunction "2016-02-08T14:39:00Z"
```

The next step after this table is validated will be deciding how these section
coordinates feed the drawing/geometric layer.

## First GeoJSON Output

`src/legacy_geojson.py` exports the validated section coordinates as simple
GeoJSON. This is not the final crescent visibility area. It only contains the
PDF table's section points and a three-point `LineString` for each section, so
the intermediate data can be inspected in QGIS, geojson.io, or Leaflet.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --output output/jan_2016_sections.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --output output/feb_2016_sections.geojson
```

This first GeoJSON is only section point and section triplet line output.
Dateline-aware polygon/area generation is a later step.

## Boundary Skeleton GeoJSON

Section triplet lines show the three coordinates inside each 6-hour section.
Boundary skeleton lines connect the same coordinate role across sections:
`lat2_upper`, `lat0_center`, and `lat1_lower`. These trajectories are still not
the final PDF red polygon or filled visibility area; they are the next
intermediate geometry needed before producing a smooth boundary.

The skeleton export is included in the same `legacy_geojson` output. Dateline
crossings are handled by splitting long lines into safe `LineString` segments,
but no polygon or area fill is produced.

## GeoJSON Modes

`legacy_geojson` now supports two modes:

- `debug-sections`: exports section points, section triplet lines, and boundary
  skeleton trajectories. This is useful for inspecting the PDF table
  coordinates, but it is intentionally busy and not the final visual layer.
- `clean-boundary`: exports only the upper `lat2` boundary candidate, lower
  `lat1` boundary candidate, and one first-visibility marker at section 0
  `lat0/lon0`. This is the default mode for map display.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode clean-boundary --output output/jan_2016_clean_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode debug-sections --output output/jan_2016_skeleton.geojson
```

`clean-boundary` is still not a smooth curve, polygon, or filled visibility
area. The next geometry step is smoothing or otherwise converting these
candidate lines toward a final boundary representation.

## Perimeter-Boundary Mode

`clean-boundary` shows upper and lower candidate arms separately.
`perimeter-boundary` joins those arms into one ordered open boundary candidate:
upper `lat2` points from the last section back to section 0, the section 0 nose
through `lat0`, and then lower `lat1` points forward to the last section.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode perimeter-boundary --output output/jan_2016_perimeter_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode perimeter-boundary --output output/feb_2016_perimeter_boundary.geojson
```

This is still an unsmoothed LineString candidate, not a polygon and not an area
fill. The next step is visual validation and then densifying or smoothing the
perimeter toward the PDF red boundary.

## Dense Perimeter Boundary

The 6-hour `legacy_sections` table is for PDF table validation. Six samples are
too coarse for a map boundary, so `src/dense_legacy_sections.py` runs the same
legacy coordinate formula at a denser time interval. The
`dense-perimeter-boundary` mode uses those denser samples with the same ordered
perimeter construction.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode dense-perimeter-boundary --interval-minutes 60 --duration-hours 30 --output output/jan_2016_dense_perimeter_60m.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode dense-perimeter-boundary --interval-minutes 60 --duration-hours 30 --output output/feb_2016_dense_perimeter_60m.geojson
```

This output is still not a smooth curve, polygon, or fill layer. It is a denser
boundary candidate for visual comparison with the PDF red boundary.

## Dateline Handling

GeoJSON viewers do not always interpret a `LineString` jump between `+180` and
`-180` as the short dateline crossing. The exporter therefore unwraps longitude
sequences, splits lines at dateline crossings, and emits separate `LineString`
segments. Every output `LineString` is checked so adjacent longitude values
differ by no more than 180 degrees.

## Longitude Convention Comparison

The map direction of `AY_ALGORITMA.txt` / `Koordinat ve harita.pdf` longitude
values was checked with A/B GeoJSON exports. The `legacy-as-east` convention was
more consistent with the PDF figures and is now the canonical/default export
convention.

- `legacy-as-east`: `lon_geojson = normalize_to_180(lon_legacy)`
- `legacy-west-positive`: `lon_geojson = normalize_to_180(-lon_legacy)`, kept
  only for comparison/debug.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode dense-perimeter-boundary --output output/jan_2016_dense_perimeter_60m.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode dense-perimeter-boundary --longitude-convention legacy-west-positive --output output/jan_2016_dense_perimeter_60m_west_positive.geojson
```

This only changes GeoJSON export direction. The legacy coordinate calculations
and PDF table validation keep their original values.

## Batch Visual Comparison Outputs

`src/batch_geojson.py` generates a fixed set of dense perimeter variants so the
duration and interval that best resembles the PDF red boundary can be selected
visually. The calculation formula does not change and the canonical
`legacy-as-east` longitude convention is used.

```powershell
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016
py -3 -m src.batch_geojson --conjunction "2016-02-08T14:39:00Z" --prefix feb_2016
```

The batch produces 60-minute variants for 12h, 18h, 24h, and 30h, plus
30-minute variants for 12h, 18h, and 24h. The files can be opened in geojson.io,
QGIS, or Mapbox/Leaflet for visual comparison.

## Selected Dense Duration

Visual comparison showed that a 12h dense duration is a better provisional
boundary window than 18h for the January and February 2016 references. The next
comparison is therefore interval density at fixed 12h duration: 60m versus 30m.
No calculation formula changes; only the time sampling density used for drawing
is being compared.

## Smooth Dense Boundary

`smooth-dense-boundary` keeps the AY_ALGORITMA/legacy coordinate samples as
control points and applies Catmull-Rom densification only in the GeoJSON export
layer. It does not change the calculation engine, and it still does not produce
a polygon or filled area.

Canonical visual-test settings:

- `longitude_convention = legacy-as-east`
- `duration_hours = 12`
- `interval_minutes = 60`
- `samples_per_segment = 12`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode smooth-dense-boundary --interval-minutes 60 --duration-hours 12 --samples-per-segment 12 --output output/jan_2016_smooth_dense_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode smooth-dense-boundary --interval-minutes 60 --duration-hours 12 --samples-per-segment 12 --output output/feb_2016_smooth_dense_boundary.geojson
```

## Nose Cap Boundary

Catmull-Rom smoothing affects the whole perimeter. `nose-cap-boundary` keeps the
upper and lower dense boundary arms as they are, but replaces the section 0
tip connection `lat2 -> lat0 -> lat1` with a quadratic Bezier nose. The control
points remain the legacy section 0 `lat2/lon2`, `lat0/lon0`, and `lat1/lon1`
values. This is still only a LineString candidate, not a polygon or fill.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode nose-cap-boundary --interval-minutes 60 --duration-hours 12 --nose-samples 24 --output output/jan_2016_nose_cap_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode nose-cap-boundary --interval-minutes 60 --duration-hours 12 --nose-samples 24 --output output/feb_2016_nose_cap_boundary.geojson
```

## Multi-Section Nose Cap Boundary

The single nose-cap mode only smooths the section 0 `lat2/lat0/lat1` triplet,
so its effect is limited. `multi-nose-cap-boundary` uses the first few dense
sections to create a wider local oval/parabolic nose region. The default nose
window is three dense sections, and the cap is built with local Catmull-Rom
points through the early `lat2`, `lat0`, and `lat1` controls.

This does not change the astronomy or legacy coordinate engine, does not apply
global smoothing, and does not produce a polygon or filled area. It only tests
whether a wider local nose geometry better resembles the PDF red boundary.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode multi-nose-cap-boundary --interval-minutes 60 --duration-hours 12 --nose-section-count 3 --nose-samples 32 --output output/jan_2016_multi_nose_cap_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode multi-nose-cap-boundary --interval-minutes 60 --duration-hours 12 --nose-section-count 3 --nose-samples 32 --output output/feb_2016_multi_nose_cap_boundary.geojson
```

## Boundary Construction Alternatives

Global smoothing and nose-cap experiments did not meaningfully change the base
shape, so the likely question is boundary ordering/construction rather than
line smoothing. `boundary-alternatives` exports different candidates from the
same dense legacy section data, without changing the formula, calculation
engine, or canonical longitude convention.

Canonical comparison settings:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`

Available constructions:

- `existing-perimeter`: current upper reversed, section 0 nose, lower forward.
- `forward-perimeter`: upper forward, final tail, lower reversed.
- `upper-only`: only the `lat2/lon2` trajectory.
- `center-only`: only the `lat0/lon0` trajectory.
- `lower-only`: only the `lat1/lon1` trajectory.
- `upper-center-lower-trajectories`: three separate trajectories, no section
  triplet lines or point markers except first visibility.
- `section-envelope`: upper trajectory forward joined to lower trajectory
  reversed, without `lat0`.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode boundary-alternatives --boundary-construction existing-perimeter --interval-minutes 60 --duration-hours 12 --output output/jan_2016_boundary_existing_perimeter.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --boundary-alternatives
py -3 -m src.batch_geojson --conjunction "2016-02-08T14:39:00Z" --prefix feb_2016 --boundary-alternatives
```

These outputs are for visual comparison with the PDF red boundary. They are
still LineString candidates, not polygons or filled areas.

## Dual Boundary Mode

Boundary construction visual comparison showed that `upper-only` and
`lower-only` are the most meaningful individual candidates, while connecting
them into a single perimeter often creates an artificial shape. `dual-boundary`
therefore exports the upper `lat2/lon2` trajectory and lower `lat1/lon1`
trajectory in the same GeoJSON, but keeps them as separate `LineString`
features.

The center `lat0/lon0` trajectory is not part of the main output. It can be
included only as a debug layer with `--include-center-debug`. This mode does not
change the formula, legacy coordinate engine, dense section generation, or
canonical longitude convention.

Canonical settings:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode dual-boundary --interval-minutes 60 --duration-hours 12 --output output/jan_2016_dual_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode dual-boundary --include-center-debug --interval-minutes 60 --duration-hours 12 --output output/jan_2016_dual_boundary_with_center.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --dual-boundary
```

## Experimental Parabolic Envelope Boundary

`dual-boundary` remains the cleanest provisional raw boundary skeleton.
`parabolic-envelope-boundary` is experimental and not canonical. It exists only
to test whether the PDF's parabolic visibility-area idea can be approximated
from the existing upper/center/lower dense legacy trajectories.

The mode treats `lat0/lon0` as a center line. At section 0, the upper and lower
envelope points start at the center point. Moving through the dense sections,
a smoothstep blend opens the envelope toward the real `lat2/lon2` and
`lat1/lon1` controls. There are no date-specific offsets, hand shifts, or
January/February special cases.

Canonical comparison inputs are unchanged:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `envelope_strength = 1.0`
- `samples_per_section = 8`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabolic-envelope-boundary --interval-minutes 60 --duration-hours 12 --envelope-strength 1.0 --samples-per-section 8 --output output/jan_2016_parabolic_envelope_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode parabolic-envelope-boundary --interval-minutes 60 --duration-hours 12 --envelope-strength 1.0 --samples-per-section 8 --output output/feb_2016_parabolic_envelope_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --parabolic-envelope
```

If the visual result is promising, this idea can later be strengthened
theoretically. If not, the mode stays as an experimental/debug comparison layer.

## Experimental Apex Closure Boundary

The first parabolic-envelope experiment collapses upper/lower points toward the
center line. That is not the intended geometry for the next PDF comparison.
`apex-closure-boundary` instead keeps the upper and lower boundary arms in their
natural directions, estimates a forward apex/tip from the tail tangents, and
adds a smooth closure from the upper tail to the lower tail through that apex.

This mode is experimental and not canonical. It does not change the astronomy,
legacy coordinate calculations, dense section generation, or longitude
convention. It also does not use date-specific offsets or January/February
special cases. The goal is only to test whether a tail-projected apex closure
better resembles the parabolic/tip behavior in the PDF red boundary.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `tail_count = 3`
- `apex_samples = 48`
- `apex_fallback_scale = 1.0`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode apex-closure-boundary --interval-minutes 60 --duration-hours 12 --tail-count 3 --apex-samples 48 --output output/jan_2016_apex_closure_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode apex-closure-boundary --interval-minutes 60 --duration-hours 12 --tail-count 3 --apex-samples 48 --output output/feb_2016_apex_closure_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --apex-closure
```

## Experimental Head Cap Boundary

The apex-closure experiment closes the tail side of the trajectories and can
produce a sharp V-like tip. Visual review suggests the side to test is instead
the first-visibility / section 0 side. `head-cap-boundary` keeps the upper and
lower dense trajectories, but connects section 0 `lat2` to section 0 `lat1`
with a rounded cubic cap guided by section 0 `lat0`.

This mode is experimental and not canonical. It does not change the astronomy
engine, legacy coordinate calculations, dense section generation, or canonical
longitude convention. It also does not include date-specific offsets or
reference-image hand tuning.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `head_cap_method = cubic_rounded_center`
- `head_cap_samples = 48`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode head-cap-boundary --interval-minutes 60 --duration-hours 12 --head-cap-samples 48 --output output/jan_2016_head_cap_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode head-cap-boundary --interval-minutes 60 --duration-hours 12 --head-cap-samples 48 --output output/feb_2016_head_cap_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --head-cap
```

## Experimental Soft Head Boundary

`soft-head-boundary` treats the center trajectory as a best-visibility or
mid-line reference, not as a final boundary. It estimates head-side tangents
from the first few upper, center, and lower dense points, then computes a
least-squares soft convergence point that is close to those tangent lines. The
upper and lower section 0 points are connected through a tangent-aware rounded
cap guided by that soft head point.

This mode is experimental and not canonical. `dual-boundary` remains the
cleanest provisional raw skeleton. The soft-head mode does not change the
astronomy engine, legacy coordinate calculations, dense section generation, or
longitude convention, and it does not apply date-specific offsets or hardcoded
January/February fixes.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `head_count = 3`
- `soft_head_samples = 64`
- `soft_head_tangent_scale = 0.35`
- `soft_head_max_distance_factor = 4.0`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode soft-head-boundary --interval-minutes 60 --duration-hours 12 --head-count 3 --soft-head-samples 64 --soft-head-tangent-scale 0.35 --output output/jan_2016_soft_head_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode soft-head-boundary --interval-minutes 60 --duration-hours 12 --head-count 3 --soft-head-samples 64 --soft-head-tangent-scale 0.35 --output output/feb_2016_soft_head_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --soft-head
```

## Experimental Local Head Cap Boundary

The soft-head least-squares convergence can place the head point far away from
the section 0 geometry, so it is not canonical. `local-head-cap-boundary` avoids
global intersections entirely. It builds a bounded rounded cubic cap only around
the first-visibility / section 0 triplet, using `lat0/lon0` as a local anchor
and the section 1 upper/lower points only for tangent direction.

The center point is not drawn as a final boundary. It only pulls the local
control points toward the section 0 marker area. The cap points are clamped to a
radius around section 0 so the head cannot run away across the map. The
astronomy engine, legacy coordinate calculations, dense section generation, and
canonical longitude convention are unchanged.

This mode is experimental and not canonical. `dual-boundary` remains the
cleanest provisional raw skeleton.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `local_head_samples = 64`
- `local_head_tangent_scale = 0.25`
- `local_head_center_pull = 0.35`
- `local_head_max_radius_factor = 1.5`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode local-head-cap-boundary --interval-minutes 60 --duration-hours 12 --local-head-samples 64 --local-head-tangent-scale 0.25 --local-head-center-pull 0.35 --local-head-max-radius-factor 1.5 --output output/jan_2016_local_head_cap_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode local-head-cap-boundary --interval-minutes 60 --duration-hours 12 --local-head-samples 64 --local-head-tangent-scale 0.25 --local-head-center-pull 0.35 --local-head-max-radius-factor 1.5 --output output/feb_2016_local_head_cap_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --local-head-cap
```

## Experimental Tangent Head Closure Boundary

Visual comparison shows that the upper and lower trajectories themselves align
well with the January 2016 reference; the remaining issue is the
first-visibility / section 0 joining geometry. `tangent-head-closure-boundary`
keeps the upper and lower outer trajectories unchanged and only replaces the
section 0 connection with a local tangent-compatible cubic closure.

The mode estimates head-side tangents from `U0/U1/U2` and `L0/L1/L2`. `C0` is
used only as a local anchor/balance point, not as a final boundary and not as a
global apex. There is no global smoothing, no global intersection, and no
date-specific tuning. The cap is clamped around section 0 so it stays local.

This mode is experimental and not canonical. `dual-boundary` remains the
cleanest provisional raw skeleton.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `tangent_head_samples = 64`
- `tangent_head_tangent_scale = 0.42`
- `tangent_head_nose_forward_scale = 0.35`
- `tangent_head_center_pull = 0.15`
- `tangent_head_max_radius_factor = 1.8`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode tangent-head-closure-boundary --interval-minutes 60 --duration-hours 12 --tangent-head-samples 64 --tangent-head-tangent-scale 0.42 --tangent-head-nose-forward-scale 0.35 --tangent-head-center-pull 0.15 --tangent-head-max-radius-factor 1.8 --output output/jan_2016_tangent_head_closure_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode tangent-head-closure-boundary --interval-minutes 60 --duration-hours 12 --tangent-head-samples 64 --tangent-head-tangent-scale 0.42 --tangent-head-nose-forward-scale 0.35 --tangent-head-center-pull 0.15 --tangent-head-max-radius-factor 1.8 --output output/feb_2016_tangent_head_closure_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --tangent-head-closure
```

## Experimental Parabola Sampled Boundary

`parabola-sampled-debug` and `parabola-sampled-boundary` are experimental and
not canonical. The goal is not to hand-fit a cap, but to isolate the
PDF/article idea of a parabolic separator using the existing
upper/center/lower section triplets. `dual-boundary` remains the cleanest
provisional raw skeleton.

The debug mode samples a local quadratic cross-section for every dense section:
`lat2/lon2` is the upper control, `lat0/lon0` is the middle control, and
`lat1/lon1` is the lower control. It also exports the upper, center, and lower
control trajectories for comparison. The original control points are not
changed.

The boundary mode is deliberately narrow in its first version: upper and lower
outer trajectories are preserved, and only the section 0 head closure is
replaced by the section 0 parabola samples. If this does not match the PDF red
boundary, the existing modes and calculation engine are unaffected.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `parabola_samples_per_section = 21`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabola-sampled-debug --interval-minutes 60 --duration-hours 12 --parabola-samples-per-section 21 --output output/jan_2016_parabola_sampled_debug.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabola-sampled-boundary --interval-minutes 60 --duration-hours 12 --parabola-samples-per-section 21 --output output/jan_2016_parabola_sampled_boundary.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --parabola-sampled
```

## Experimental Parabola Envelope Boundary

`parabola-envelope-boundary` and `parabola-envelope-debug` are experimental and
not canonical. The goal is to test whether the family of sampled parabolic
section curves has an outer envelope that better explains the PDF red boundary.
This is not another hand-built cap; it derives candidates from the existing
parabola sample points.

`dual-boundary` remains the cleanest provisional raw skeleton. This mode does
not change the upper, lower, or center legacy section points, and it does not
change the astronomy or legacy coordinate calculations.

The v1 method is intentionally simple: all section parabola sample points are
grouped into longitude bins, then each bin contributes a maximum-latitude point
for the upper envelope and a minimum-latitude point for the lower envelope. The
debug mode includes the sampled section lines, raw upper/lower trajectories,
and both envelope candidates in one GeoJSON for visual inspection.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `parabola_samples_per_section = 21`
- `envelope_lon_bin_degrees = 2.0`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabola-envelope-boundary --interval-minutes 60 --duration-hours 12 --parabola-samples-per-section 21 --envelope-lon-bin-degrees 2.0 --output output/jan_2016_parabola_envelope_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabola-envelope-debug --interval-minutes 60 --duration-hours 12 --parabola-samples-per-section 21 --envelope-lon-bin-degrees 2.0 --output output/jan_2016_parabola_envelope_debug.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --parabola-envelope
```

## Head Diagnostic Export

`head-diagnostic` is a diagnostic export, not a boundary generator and not a
canonical mode. It exists to inspect the first-visibility / section 0 closure
problem directly. `dual-boundary` remains the cleanest provisional raw
skeleton.

The mode exports only the first dense sections, by default sections 0 through
3. For those local sections it shows upper, center, and lower points; separate
upper/center/lower polylines; per-section `upper -> center -> lower` triplet
lines; and the first-visibility marker. With `--include-head-tangents`, it also
draws short section 0 tangent probes in the reverse section0-to-section1
direction for the upper, center, and lower branches.

This export does not change the calculation engine, legacy coordinate port,
dense section generation, or any existing boundary mode.

Canonical diagnostic inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `diagnostic_sections = 4`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode head-diagnostic --interval-minutes 60 --duration-hours 12 --diagnostic-sections 4 --output output/jan_2016_head_diagnostic.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode head-diagnostic --include-head-tangents --interval-minutes 60 --duration-hours 12 --diagnostic-sections 4 --output output/jan_2016_head_diagnostic_with_tangents.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --head-diagnostic
```

## Local Longitude Frame Diagnostic

`local-frame-diagnostic` is a diagnostic export, not a boundary generator and
not a canonical mode. It checks whether local head/tangent/closure geometry near
the dateline needs continuous unwrapped longitude coordinates instead of raw
GeoJSON-normalized longitudes.

GeoJSON geometry remains normalized to `[-180, 180]` so map tools can display
it safely. The important diagnostic values are written into feature properties:
`raw_lon`, `local_lon`, `reference_lon`, and raw versus local max adjacent
longitude jumps for the upper, center, and lower branches. This is especially
useful for cases like February 2016, where raw points near `+180` and `-180`
may be locally close but numerically far apart.

This mode does not change the calculation engine, legacy coordinate port, dense
section generation, or any existing boundary mode.

Canonical diagnostic inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `diagnostic_sections = 4`
- `local_frame_reference = center0`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode local-frame-diagnostic --interval-minutes 60 --duration-hours 12 --diagnostic-sections 4 --local-frame-reference center0 --output output/feb_2016_local_frame_diagnostic.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode local-frame-diagnostic --include-local-frame-tangents --interval-minutes 60 --duration-hours 12 --diagnostic-sections 4 --local-frame-reference center0 --output output/feb_2016_local_frame_diagnostic_with_tangents.geojson
py -3 -m src.batch_geojson --conjunction "2016-02-08T14:39:00Z" --prefix feb_2016 --local-frame-diagnostic
```

## Experimental Tangent Head Closure Local Frame

`tangent-head-closure-local-frame` is experimental and not canonical. The
local-frame diagnostic showed that February 2016 has raw normalized longitude
jumps near 345 degrees on the center/lower branches, while the same branches
are only about 14 degrees apart in a local unwrapped longitude frame. That
means head closure geometry near the dateline should be tested in continuous
local longitude space.

This mode keeps the existing `tangent-head-closure` mode unchanged. It applies
the same local tangent cubic closure idea, but first unwraps `U0/U1/U2`,
`C0`, and `L0/L1/L2` plus the outer upper/lower trajectories around a section 0
reference longitude. GeoJSON export still normalizes and splits longitudes for
map display.

`dual-boundary` remains the cleanest provisional raw skeleton.

Canonical comparison inputs:

- `longitude_convention = legacy-as-east`
- `interval_minutes = 60`
- `duration_hours = 12`
- `local_frame_reference = center0`
- `tangent_head_samples = 64`

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode tangent-head-closure-local-frame --interval-minutes 60 --duration-hours 12 --local-frame-reference center0 --output output/feb_2016_tangent_head_closure_local_frame.geojson
py -3 -m src.batch_geojson --conjunction "2016-02-08T14:39:00Z" --prefix feb_2016 --tangent-head-closure-local-frame
```

## Experimental Tangent Head Closure Local Frame Presets

The local-frame tangent closure is currently the strongest experimental visual
candidate, but it is still not canonical. The preset batch does not introduce a
new algorithm. It only runs the same `tangent-head-closure-local-frame` model
with three small parameter sets so the head/nose character can be compared
visually.

`dual-boundary` remains the cleanest provisional raw skeleton.

Presets:

- `conservative`: less forward nose motion and a more restrained closure.
- `default`: the current local-frame tangent closure behavior.
- `stronger_nose`: stronger tangent and nose-forward shaping for a more
  pronounced aircraft-nose style tip.

```powershell
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --tangent-head-local-frame-presets
py -3 -m src.batch_geojson --conjunction "2016-02-08T14:39:00Z" --prefix feb_2016 --tangent-head-local-frame-presets
```

The batch writes three GeoJSON files and a small manifest:
`{prefix}_tangent_head_local_frame_presets_manifest.json`.

## Experimental Adaptive Apex Boundary

`adaptive-apex-boundary` and `adaptive-apex-debug` are experimental and not
canonical. The goal is not to add another Bezier cap or visual smoothing layer.
Instead, this mode tests the article's idea that the apex / first-visibility
region may need much smaller time steps because the visibility boundary opens
quickly there.

The first visibility instant remains exact. After that, the default sampling is
`0, 1, 2, 3, 5, 8, 13, 21, 30, 45, 60` minutes, then regular 60-minute samples
out to 12 hours. Every sample uses the same legacy coordinate calculation; no
astronomy or coordinate formula changes.

`dual-boundary` remains the cleanest provisional raw skeleton, and
`tangent-head-closure-local-frame` remains the strongest current experimental
visual closure candidate. If adaptive apex sampling succeeds, the head/nose may
be explained by real section points rather than a cap. If it fails, existing
modes are unaffected.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode adaptive-apex-boundary --duration-hours 12 --apex-minutes "0,1,2,3,5,8,13,21,30,45,60" --regular-interval-minutes 60 --output output/jan_2016_adaptive_apex_boundary.geojson
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode adaptive-apex-debug --duration-hours 12 --apex-minutes "0,1,2,3,5,8,13,21,30,45,60" --regular-interval-minutes 60 --output output/jan_2016_adaptive_apex_debug.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --adaptive-apex
```

## Separator Diagnostic

`separator-diagnostic` is diagnostic and not canonical. It does not create a
new boundary/cap and it does not evaluate a final visibility mask. Its purpose
is to visualize whether the legacy `LATITUDE 2/0/1` and `LONGITUDE 2/0/1`
triplets align with the article's separator terminology:

- `LATITUDE 2 / LONGITUDE 2`: upper visibility latitude limit.
- `LATITUDE 0 / LONGITUDE 0`: best visibility line / center sample.
- `LATITUDE 1 / LONGITUDE 1`: lower visibility latitude limit.

The optional vertical scan candidate is also diagnostic only. It samples the
existing lower-center-upper triplet so the article's vertical scan idea can be
inspected visually; it is not a canonical `V(P,t)` latitude-limit calculation.

This mode supports the current investigation into the missing horizontal
painting / cumulative visibility mask stage. Existing boundary modes and
calculation modules are unchanged.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode separator-diagnostic --interval-minutes 60 --duration-hours 12 --separator-diagnostic-sections 13 --include-vertical-scan --output output/jan_2016_separator_diagnostic.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode separator-diagnostic --interval-minutes 60 --duration-hours 12 --separator-diagnostic-sections 13 --include-vertical-scan --output output/feb_2016_separator_diagnostic.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --separator-diagnostic
```

## Cumulative Mask Diagnostic

`cumulative-mask-diagnostic` is diagnostic and not canonical. It tests the
article's horizontal painting / cumulative instantaneous visibility area idea on
a coarse lon/lat grid.

The mode treats `LATITUDE 2` and `LATITUDE 1` as vertical visibility limits for
each section. Consecutive sections are interpolated, the grid cells between the
lower and upper limits are painted, and the painted cells are accumulated over
time. Boundary cells are then detected by checking whether a visible cell
touches an invisible neighbor. This is a coarse diagnostic mask, not a final
contour extraction.

`dual-boundary` remains the clean provisional raw skeleton, and
`tangent-head-closure-local-frame` remains the best current experimental visual
closure candidate. This mode does not change either one.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode cumulative-mask-diagnostic --longitude-convention legacy-as-east --mask-lon-step 2.0 --mask-lat-step 2.0 --duration-hours 12 --mask-interval-minutes 60 --output output/jan_2016_cumulative_mask_diagnostic.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode cumulative-mask-diagnostic --longitude-convention legacy-as-east --mask-lon-step 2.0 --mask-lat-step 2.0 --duration-hours 12 --mask-interval-minutes 60 --output output/feb_2016_cumulative_mask_diagnostic.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --cumulative-mask-diagnostic
```

## Parabola Fit Diagnostic

`parabola-fit-diagnostic` is diagnostic and not canonical. It does not build a
boundary, cap, fill, or final contour. It exists to check whether the three
legacy separator points in each section can plausibly be treated as samples of
a local parabolic separator before attempting a fuller horizontal-paint
diagnostic.

For the first few dense sections, the mode unwraps longitude into a local
continuous frame and fits:

```text
lon = a * lat^2 + b * lat + c
```

through `LATITUDE/LONGITUDE 2`, `0`, and `1`. It exports the original triplet
points, the fitted curve samples, the fitted vertex when finite, and diagnostic
properties such as curvature, whether the vertex is inside the upper/lower
latitude range, and whether the vertex sits ahead of or behind the best point
in local longitude.

This mode does not alter the existing `dual-boundary`,
`tangent-head-closure-local-frame`, `separator-diagnostic`, or
`cumulative-mask-diagnostic` outputs. If the fitted vertex/head direction is
not coherent, moving to a parabolic horizontal-paint diagnostic is unlikely to
help without revisiting the original contour construction.

```powershell
py -3 -m src.legacy_geojson --conjunction "2016-01-10T01:31:00Z" --mode parabola-fit-diagnostic --longitude-convention legacy-as-east --duration-hours 12 --interval-minutes 60 --parabola-fit-sections 4 --parabola-fit-samples 64 --output output/jan_2016_parabola_fit_diagnostic.geojson
py -3 -m src.legacy_geojson --conjunction "2016-02-08T14:39:00Z" --mode parabola-fit-diagnostic --longitude-convention legacy-as-east --duration-hours 12 --interval-minutes 60 --parabola-fit-sections 4 --parabola-fit-samples 64 --output output/feb_2016_parabola_fit_diagnostic.geojson
py -3 -m src.batch_geojson --conjunction "2016-01-10T01:31:00Z" --prefix jan_2016 --parabola-fit-diagnostic
```

## Web Interface

The project also includes a minimal Flask + Leaflet presentation interface. It
keeps the existing CLI behavior unchanged and calls the same GeoJSON builders
from a small web API.

```powershell
python app.py
```

Then open:

```text
http://127.0.0.1:5000
```

Demo inputs:

- `2016-01-10T01:31:00Z`
- `2016-02-08T14:39:00Z`

Map modes:

- `Standard Boundary`: uses the `tangent-head-closure-local-frame` backend
  mode for the current best presentation boundary.
- `Raw Visibility Limits`: uses the `dual-boundary` backend mode, showing the
  upper and lower visibility-limit curves without a closure.

The optional visibility fill is presentation-only. It derives a translucent
polygon from the returned boundary features and adds it as
`visibility_fill_polygon` with `visualization_only = true`. It does not change
the calculation engine or claim scientific finality. If dateline splitting,
insufficient coordinates, or unsafe longitude jumps make polygon construction
risky, the fill is skipped and the boundary lines are still shown.

The web API endpoint is:

```text
POST /api/visibility-map
```

Example JSON body:

```json
{
  "conjunction": "2016-01-10T01:31:00Z",
  "mode": "standard",
  "fill": true
}
```

## Next Stages

1. Port/refine the astronomy adapter against `AY_ALGORITMA.txt` reference
   outputs.
2. Add `latitude_limits.py` for vertical latitude scans.
3. Add `parabola_tracker.py` for westward instant visibility curves.
4. Add `cumulative_map.py` and `geojson_exporter.py`.
5. Only after GeoJSON output exists, add a minimal map view.
