# Boundary Construction Investigation

## 1. Current Known Working Parts

- The first-visibility time is now aligned with the `AY_ALGORITMA.txt` /
  `Koordinat ve harita.pdf` reference by using the 8 degree `DISTANT` /
  elongation root mode. This matches the January and February 2016 reference
  times closely.
- The `GOSUB 3500` coordinate block has been ported into
  `src/legacy_coordinates.py`. At the reference times it reproduces the PDF
  `LATITUDE 2/0/1` and `LONGITUDE 2/0/1` table rows closely.
- Longitude export is treated canonically as `legacy-as-east`:
  `lon_geojson = normalize_to_180(lon_legacy)`. The west-positive mirror option
  remains only for comparison/debug.
- Dateline handling in GeoJSON export is stable: long `LineString` jumps are
  split, and local geometry diagnostics showed why normalized longitudes cannot
  be used blindly for tangent/cap calculations near the dateline.
- The local-frame diagnostic confirmed a real February 2016 problem:
  normalized center/lower jumps were about 345/346 degrees, while the same
  points in local-unwrapped longitude frame dropped to about 14/13 degrees.
- `dual-boundary` is the cleanest provisional raw skeleton: it keeps the
  `lat2/lon2` and `lat1/lon1` trajectories as two separate boundary candidates.
- `tangent-head-closure-local-frame` is the strongest current experimental
  visual closure candidate, but it is still a constructed closure, not a port of
  an original plotting routine.
- `adaptive-apex` tested dense sampling shortly after first visibility. It did
  not naturally move the nose/head into the PDF reference shape, so the missing
  piece is probably not just a finer 0-60 minute time grid.

## 2. Source/Makale Findings

### Crescent Visibility Parabola Function PDF

The paper explicitly describes the red boundary as a visibility contour, not as
a visual cap between three table points.

Relevant findings from extracted text of
`Crescent Visibility Parabola Function.pdf`:

- Lines 337-346: at first visibility `t0`, `V = V0` at a single point `P0`.
  As time advances, visibility exists in a band around the Best Visibility Line.
  On the parabolic line, `V = V0`; outside it, `V < V0`.
- Lines 352-366: for each time `tn`, the visibility difference is
  `Delta V = Vn - V0`, and the contour has
  `ARCVn = ARCLn - (Vn - V0)`. Then
  `DAZn = acos(cos(ARCLn) / cos(ARCVn))`.
- Lines 399-410: the upper/lower contour latitudes are described as
  `phiu = phib + theta * cu` and `phil = phib - theta * cl`, where `phib` is the
  best-visibility latitude, and `cu/cl` are empirical correction factors.
- Lines 415-426: upper/lower hour angles depend on the upper/lower latitudes,
  and the implementation uses previous-sample hour angles to reduce cost. It
  also mentions min/max limiting to prevent oscillation between samples.
- Lines 431-432: smaller initial time increments near the apex may smooth the
  curve, but this is presented as sampling refinement, not as an artificial
  Bezier/cap construction.
- Lines 553-582: the simplified Urcun algorithm marks the Best Visibility Line,
  computes `theta`, upper/lower latitudes and longitudes, marks/adjoins those
  pixels to form the parabola, then runs a painting routine that scans the map
  horizontally line-by-line and changes color when a parabola contour is crossed.

Interpretation:

- `LATITUDE 0 / LONGITUDE 0` corresponds conceptually to the best-visibility
  line sample, not the red boundary itself.
- `LATITUDE 2 / LONGITUDE 2` and `LATITUDE 1 / LONGITUDE 1` are consistent with
  upper/lower contour samples for a time slice, but the paper describes a
  time-loop/pixel-marking/painting process after calculating those samples.
- The final red area/boundary is a cumulative map/contour product, not merely a
  polyline formed by connecting `LAT2` and `LAT1` table values.

### The Extended Crescent Visibility Criterion PDF

The later criterion PDF gives an implementation-oriented description that
matches the missing step more directly:

- Lines 661-664: instantaneous visibility areas are painted on a Mercator map
  and combined into a cumulative visibility area shaped like a parabola.
- Lines 675-682: a naive per-pixel method is possible but too slow; the software
  instead uses a "smart search & track" method.
- Lines 683-694: it searches for the best place: vertical search for `DAZ = 0`
  and horizontal search for Moon altitude near 2.5 degrees, then repeats per
  minute.
- Lines 695-704: after first visibility, it performs a vertical scan and saves
  the up/down latitude limits of visibility. These saved points form the border
  points of the parabola; neighbor longitudes are scanned left and right until
  visibility ceases.

Interpretation:

- This is a stronger indication that the red boundary in the software/PDF is
  produced by scanning latitude limits of `V >= V0` across neighboring
  longitudes and times.
- The table triplets are likely related to the analytic parabola separator, but
  the actual map boundary requires a tracking/painting stage that we have not
  ported.

### Koordinat ve harita PDF

`Koordinat ve harita.pdf` provides the January/February 2016 numeric table:

- January lines 19-24 list `LATITUDE 2/0/1` and `LONGITUDE 2/0/1`.
- February lines 49-54 list the same rows.

The extracted text does not describe how the red map line is drawn after those
rows are produced. It is table/reference output, not a plotting algorithm.

## 3. Legacy Algorithm Findings

`AY_ALGORITMA.txt` appears to be a table generator, not the full map renderer.

Observed blocks:

- File lines 23-28 / BASIC labels 230-270 implement the first-visibility
  `DISTANT = 8` interpolation:
  `N8 = N + .6 * (8 - D11) / (D2 - D11)`.
- File lines 90-97 / BASIC labels 850-920 call `GOSUB 1000`, `GOSUB 3000`,
  `GOSUB 3500`, and store values into the `H#` table:
  - `H#(12,H) = E9#` -> `LATITUDE 2`
  - `H#(13,H) = E0#` -> `LATITUDE 0`
  - `H#(14,H) = E8#` -> `LATITUDE 1`
  - `H#(15,H) = B9#` -> `LONGITUDE 2`
  - `H#(16,H) = B0#` -> `LONGITUDE 0`
  - `H#(17,H) = B8#` -> `LONGITUDE 1`
- File lines 321-349 / BASIC labels 3500-3770 compute the Moon altitude `Z`,
  `E9/E0/E8`, and `B9/B0/B8`.
- File lines 37-81 / BASIC labels 360-760 only print the table rows via
  `PRINT #1`.
- Searches for graphics-oriented BASIC commands such as `PLOT`, `DRAW`, `LINE`,
  `SCREEN`, `PSET`, `PRESET`, `CIRCLE`, `PAINT`, `WINDOW`, and `VIEW` found no
  plotting block in this file.

Conclusion:

- The current Python port faithfully covers the table-generation portion that
  exists in `AY_ALGORITMA.txt`.
- The red map drawing routine described in the papers is probably a separate
  program/tool path, not present in this `AY_ALGORITMA.txt` listing.

## 4. Gap Analysis

What the Python port currently does:

- Finds reference first visibility with the 8 degree elongation root.
- Computes the legacy coordinate triplets (`lat2/lat0/lat1`, `lon2/lon0/lon1`)
  for table sections and dense sampled sections.
- Exports many GeoJSON candidates from those triplets:
  `dual-boundary`, perimeter variants, local-frame tangent closure, parabola
  samples, envelope debug modes, diagnostics, and adaptive apex sampling.

What the reference map likely does but the Python port does not yet do:

- It does not implement the paper's `Delta V -> ARCVn -> DAZn -> theta ->
  phiu/phil` separator pipeline as a single explicit algorithmic unit.
- It does not implement previous-hour-angle tracking plus min/max limiting for
  `phiu/phil` to prevent oscillations.
- It does not implement the smart search/track method from the Extended
  Criterion PDF: best-place search, vertical scans for up/down latitude limits,
  neighbor-longitude scans left/right until visibility ceases, then cumulative
  painting.
- It does not implement a map-space painting routine where horizontal scanlines
  change color at contour crossings.

Likely missing step:

- Not another visual cap.
- Not merely more dense sampling.
- Most likely a visibility-contour/latitude-limit tracking stage, followed by
  cumulative map/scanline painting.

Open point:

- `LAT2/LAT0/LAT1` are very likely related to upper/best/lower samples of the
  analytic separator. However, the PDF red boundary is not proven to be the
  direct trajectory connection of `LAT2` and `LAT1`. The paper language points
  to contour samples being marked/adjoined and then painted through a separate
  routine.

## 5. Hypotheses Ranked

### 1. Missing contour/latitude-limit tracking stage

Evidence:

- The Extended Criterion PDF explicitly says the software performs vertical
  scans, saves up/down latitude limits, scans neighboring longitudes, and forms
  the instantaneous visibility area.
- Direct upper/lower trajectories work as a skeleton but fail at the red
  boundary head/closure.
- Adaptive apex sampling did not solve the shape, suggesting the missing step is
  not just a few extra early time samples.

Weakness:

- The exact implementation details of the scan/track loop are not present in
  `AY_ALGORITMA.txt`.

How to test:

- Build a separate diagnostic that evaluates the actual `visibility_at()` or
  Ozlem `V(P,t)` on a local latitude/longitude grid around one dense time slice,
  extracts `V=0` latitude limits, and compares those limits to `LAT2/LAT1`.
  This should be done as an isolated diagnostic before changing any boundary
  mode.

### 2. LAT2/LAT0/LAT1 are table/control samples, not final red-boundary vertices

Evidence:

- The Parabola Function PDF defines `phib` as the Best Visibility Line and
  `phiu/phil` as contour latitudes per time sample.
- The Urcun algorithm marks pixels and adjoins samples to form the parabola,
  then a separate painting pass scans horizontally.
- Directly joining `LAT2` and `LAT1` gives meaningful arms but an unresolved
  first-visibility head, which is consistent with them being samples/control
  limits rather than a complete plotted boundary.

Weakness:

- The Koordinat PDF table itself does not label the rows as "control" or
  "boundary"; it only prints coordinates.

How to test:

- For a single reference time, compute `phib/phiu/phil` from the paper formulas
  using our state values, then compare with `LAT0/LAT2/LAT1`. If they match, the
  table triplets are analytic separator samples. The map still needs the
  joining/painting logic.

### 3. The red PDF image is a cumulative painted area boundary, not an
instantaneous or single-polyline boundary

Evidence:

- Both papers describe instantaneous visibility areas being accumulated.
- The Parabola Function PDF says final map construction scans line-by-line and
  changes color when contours are crossed.
- Attempts to create one open perimeter line or a head cap from section
  trajectories repeatedly produced artificial geometry.

Weakness:

- The exact red line in `Koordinat ve harita.pdf` may be a simplified printed
  map rendering rather than the full Urcun multi-zone painting routine.

How to test:

- Produce a diagnostic raster or sparse scanline table for January 2016 using
  actual `V(P,t) >= V0` over time and compare only the extracted outer contour
  against the PDF. This should be done as a diagnostic artifact, not as a new
  canonical boundary mode.

## 6. Recommendation

Do not continue inventing cap/smoothing variants for now.

Recommended next step:

1. Port the paper's separator formulas as a small, isolated diagnostic module:
   `Delta V`, `ARCVn`, `DAZn`, `theta`, `cu/cl`, `phiu/phil`, and hour-angle
   based longitudes. Compare its `phiu/phib/phil` output against the existing
   `LAT2/LAT0/LAT1` legacy rows.
2. If that matches, the table port is confirmed as separator sample generation,
   and the missing task becomes the map/contour construction stage.
3. Then implement a diagnostic-only vertical latitude-limit scan for a few
   longitudes/times using the current `visibility_at()` calculation. This
   directly tests the Extended Criterion PDF's "vertical scan saves latitude
   limits" description.
4. Only after those diagnostics should a new boundary mode be considered.

The most promising concrete target is not a Bezier cap but a port of the
"smart search & track" / latitude-limit scan routine: best-place tracking,
vertical upper/lower limit extraction, neighbor-longitude expansion, and
cumulative scanline painting.

## Search Summary

Files searched:

- `C:\Users\YUSUF CAN\Desktop\AY_ALGORITMA.txt`
- `C:\Users\YUSUF CAN\Desktop\bitirme proje\Crescent Visibility Parabola Function.pdf`
- `C:\Users\YUSUF CAN\Desktop\bitirme proje\Koordinat ve harita.pdf`
- `C:\Users\YUSUF CAN\Desktop\bitirme proje\The Extended Crescent Visibility Criterion.pdf`
- `README.md`
- `src/legacy_coordinates.py`
- `src/legacy_sections.py`
- `src/dense_legacy_sections.py`
- `src/legacy_geojson.py`
- `src/geojson_exporter.py`
- `src/parabola_boundary.py`
- `src/adaptive_apex_sections.py`
- `src/tangent_head_closure_local_frame.py`
- Related tests via targeted `rg`.

Keywords searched:

- `PLOT`, `DRAW`, `LINE`, `MAP`, `SCREEN`, `PSET`, `PRESET`, `CIRCLE`, `PAINT`
- `parabola`, `boundary`, `contour`, `separator`, `V0`, `V = V0`
- `theta`, `phi`, `upper`, `lower`, `latitude`, `longitude`
- `LATITUDE 2`, `LATITUDE 0`, `LATITUDE 1`
- `LONGITUDE 2`, `LONGITUDE 0`, `LONGITUDE 1`
- `GOSUB`, `FOR/NEXT`, `PRINT`, `DATA`, `interpolation`, `curve`

Candidate blocks found:

- `AY_ALGORITMA.txt` file lines 23-28 / BASIC labels 230-270:
  first-visibility 8 degree interpolation.
- `AY_ALGORITMA.txt` file lines 90-97 / BASIC labels 850-920:
  section row storage into `H#`.
- `AY_ALGORITMA.txt` file lines 321-349 / BASIC labels 3500-3770:
  legacy coordinate triplet generation.
- `Crescent Visibility Parabola Function.pdf` extracted lines 337-432:
  analytic separator/parabola formulas and upper/lower contour latitude logic.
- `Crescent Visibility Parabola Function.pdf` extracted lines 553-582:
  Urcun time-loop, pixel marking, and horizontal painting routine.
- `The Extended Crescent Visibility Criterion.pdf` extracted lines 661-704:
  smart search/track, vertical latitude-limit scan, neighbor-longitude scan.

Critical information not found:

- No actual BASIC graphics/map plotting block was found in `AY_ALGORITMA.txt`.
- No exact source code for the Urcun/EHILLE smart search and painting routine
  was found in the provided files.
- No direct instruction was found saying that the PDF red boundary is produced
  by simply connecting `LAT2` and `LAT1` trajectories.
