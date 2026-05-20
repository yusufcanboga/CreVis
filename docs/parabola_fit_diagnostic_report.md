# Parabola Fit Diagnostic Report

## 1. Purpose

This diagnostic checks whether the `LAT2/LAT0/LAT1` triplet already carries a
local parabolic head/nose geometry before implementing a fuller horizontal
painting routine.

It does not create a canonical boundary. It only fits a local quadratic curve
through each early dense section's upper, best, and lower separator points and
exports the fit, vertex, and metadata for inspection.

## 2. Method

- Dense sections use the existing legacy coordinate output unchanged.
- Longitude is converted with the canonical `legacy-as-east` convention.
- The fit is performed in a local unwrapped longitude frame, not raw
  `[-180, 180]` GeoJSON longitude.
- For each of sections 0 through 3, the diagnostic fits:

```text
lon = a * lat^2 + b * lat + c
```

- The fitted curve is sampled as a GeoJSON debug `LineString`.
- The original upper/best/lower points and the fitted vertex are exported as
  diagnostic features.
- The diagnostic records whether the vertex latitude falls inside the
  section's upper/lower latitude range and whether the vertex is ahead of or
  behind the best point in local longitude.

## 3. January 2016 Findings

The first four fitted sections all produced finite vertices and no near-linear
fits.

| Section | a | vertex lon | vertex lat | relative to best | inside upper/lower lat range |
| --- | ---: | ---: | ---: | --- | --- |
| 0 | -0.013887 | 54.532260 | 3.767887 | ahead | false |
| 1 | -0.013259 | 41.800034 | -0.295625 | ahead | false |
| 2 | -0.012723 | 28.822597 | -4.029102 | ahead | true |
| 3 | -0.012257 | 15.648711 | -7.474353 | ahead | true |

Section 0 vertex:

- GeoJSON lon/lat: `[54.532260, 3.767887]`
- Relative to best point: `ahead`
- Distance from best longitude: about `13.744840 deg`
- Inside upper/lower latitude range: `false`

This is partly promising: the fitted vertex goes consistently forward in local
longitude. But the section 0 and section 1 vertices are outside the immediate
upper/lower latitude span, so the raw vertex should not be treated as a final
head point without an explicit contour/paint rule.

## 4. February 2016 Findings

The February case is important because it is close to the dateline. The local
unwrapped longitude frame keeps the fit coherent and avoids the raw
`+180/-180` discontinuity.

The first four fitted sections all produced finite vertices and no near-linear
fits.

| Section | a | vertex lon | vertex lat | relative to best | inside upper/lower lat range |
| --- | ---: | ---: | ---: | --- | --- |
| 0 | -0.006278 | -152.467227 | -7.121628 | ahead | false |
| 1 | -0.006569 | -166.108681 | -9.335619 | ahead | false |
| 2 | -0.006861 | -179.826497 | -11.321206 | ahead | false |
| 3 | -0.007150 | 166.388795 | -13.122829 | ahead | true |

Section 0 vertex:

- GeoJSON lon/lat: `[-152.467227, -7.121628]`
- Relative to best point: `ahead`
- Distance from best longitude: about `9.708062 deg`
- Inside upper/lower latitude range: `false`

This again supports that the local parabolic fit has a consistent forward
direction, including near the dateline. It does not, by itself, solve the
final head/nose boundary because the early vertices are outside the
upper/lower section span.

## 5. Risks

- `LAT2/LAT0/LAT1` may be separator/control samples, not three points on the
  exact final visible-area boundary.
- Fitting `lon = f(lat)` is a local diagnostic choice; the original algorithm
  may use a different parameterization or screen-space plotting routine.
- The fitted vertex can fall outside the upper/lower latitude range, especially
  in the head sections.
- A coherent vertex direction does not prove that connecting or painting from
  the vertex is the correct red-boundary construction.
- The horizontal painting direction and cumulative mask extraction are still
  separate missing steps.

## 6. Recommendation

The parabola fit is worth one more isolated diagnostic step, but not as a final
boundary algorithm.

The evidence is mixed:

- Promising: both January and February produce finite, coherent, forward
  vertices in the local frame.
- Caution: section 0 vertices are outside the upper/lower latitude range in
  both examples.

The next step should be a narrowly scoped
`parabolic-horizontal-paint-diagnostic`, not a new cap or smoothing attempt.
That diagnostic should use the fitted section parabolas as local separator
curves, paint a coarse cumulative mask from those curves, and keep the existing
`dual-boundary` and `tangent-head-closure-local-frame` modes unchanged.

If that diagnostic still produces blocky or incoherent boundaries, the original
paper/PDF contour extraction or plotting routine should be searched again
before adding more geometry heuristics.
