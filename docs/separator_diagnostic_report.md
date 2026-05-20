# Separator Diagnostic Report

## 1. Purpose

This diagnostic does not create a new cap, smoothing layer, or canonical
boundary. Its purpose is to compare the current legacy `LATITUDE 2/0/1` and
`LONGITUDE 2/0/1` section output with the terminology in the parabola papers:
upper visibility limit, best visibility line, and lower visibility limit.

The optional vertical scan candidate is also diagnostic only. It samples the
existing triplet from lower to best to upper so the paper's vertical
latitude-limit scan idea can be inspected visually. It is not a true
`V(P,t)` scan.

## 2. Section Role Interpretation

The diagnostic uses this explicit interpretation:

- `LATITUDE 2 / LONGITUDE 2`: upper visibility latitude limit.
- `LATITUDE 0 / LONGITUDE 0`: best visibility line / center sample.
- `LATITUDE 1 / LONGITUDE 1`: lower visibility latitude limit.

For each section the diagnostic reports:

- `upper_delta_lat_from_best = lat2 - lat0`
- `lower_delta_lat_from_best = lat0 - lat1`
- `upper_lower_span = lat2 - lat1`

In both January and February 2016, the first section is symmetric around
`LATITUDE 0` in latitude, which supports the separator interpretation:

- January section 0:
  - best: lon `40.787419`, lat `35.228302`
  - upper: lon `4.568890`, lat `63.749820`
  - lower: lon `54.412315`, lat `6.706784`
  - upper/best delta: `28.521518 deg`
  - best/lower delta: `28.521518 deg`
- February section 0:
  - best: lon `197.824711`, lat `32.202012`
  - upper: lon `175.979400`, lat `63.772512`
  - lower: lon `207.155392`, lat `0.631513`
  - upper/best delta: `31.570499 deg`
  - best/lower delta: `31.570499 deg`

## 3. Findings From Generated GeoJSON

Generated files:

- `output/jan_2016_separator_diagnostic.geojson`
- `output/feb_2016_separator_diagnostic.geojson`

January 2016:

- section count: `13`
- diagnostic section count: `13`
- point features: `39`
- trajectory features: `4` after dateline-safe splitting
- triplet features: `15` after dateline-safe splitting
- vertical scan features: `19` after dateline-safe splitting
- first marker: lon `40.787419`, lat `35.228302`
- max GeoJSON longitude jump: `68.965996 deg`
- upper/lower span range: `57.043037 .. 100.935081 deg`

February 2016:

- section count: `13`
- diagnostic section count: `13`
- point features: `39`
- trajectory features: `5` after dateline-safe splitting
- triplet features: `16` after dateline-safe splitting
- vertical scan features: `19` after dateline-safe splitting
- first marker: lon `-162.175289`, lat `32.202012`
- max GeoJSON longitude jump: `73.691758 deg`
- upper/lower span range: `63.140999 .. 112.014600 deg`

The upper, best, and lower trajectories remain coherent as diagnostic layers.
The triplet and vertical-scan candidate lines make it visually explicit that
each time section has an upper/best/lower cross-section, not just two unrelated
boundary arms.

## 4. Does This Explain The Nose Problem?

This diagnostic strengthens the idea that the PDF red boundary is not produced
by directly connecting `LAT2` and `LAT1` as a final polyline.

Why:

- `LAT0` behaves like a best-visibility / center sample between symmetric
  latitude limits, especially at section 0.
- `LAT2` and `LAT1` behave like upper/lower separator limits for a time slice.
- The paper describes a later stage that marks/adjoins pixels and performs
  horizontal painting after contour points are obtained.
- The diagnostic does not by itself produce the final red boundary head/nose.
  It only confirms that the current triplets are plausible separator samples.

The first visibility marker and the geometric red-boundary apex should not be
assumed to be identical in final map space. The marker is the `LAT0/LON0`
best/center sample at first visibility. The final rendered boundary appears to
require cumulative map/painting extraction around those separator samples.

## 5. Next Recommendation

The next step should not be another cap or closure experiment.

Recommended diagnostic:

1. Build a coarse horizontal painting / cumulative visibility mask diagnostic.
2. Use existing dense separator samples as input.
3. For each time section, paint a coarse vertical range between lower and upper
   limits around the sampled longitudes.
4. Accumulate those painted ranges over time.
5. Extract the outer boundary of the resulting mask.

This would directly test the paper's statement that the software paints
instantaneous visibility areas and combines them into a cumulative area.

Minimum diagnostic design:

- coarse lon/lat grid, for example `1 deg` or `2 deg` cells;
- no new astronomy calculation;
- no cap/smoothing;
- use current `legacy-as-east` longitude conversion and dateline-safe export;
- mark cells between lower and upper latitude limits for each section;
- accumulate visible cells over time;
- export grid cells or mask-outline debug GeoJSON.

If this mask diagnostic resembles the PDF red boundary more closely than direct
trajectory connections, it will confirm that the missing step is horizontal
painting / cumulative visibility mask extraction.
