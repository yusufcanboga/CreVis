"""Reference first-visibility timing from AY_ALGORITMA distant threshold."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .astro_adapter import ensure_utc, sun_moon_state


def elongation_at(dt_utc: datetime) -> float:
    """Return the Sun-Moon elongation, matching AY_ALGORITMA's DISTANT field."""

    return float(sun_moon_state(ensure_utc(dt_utc))["elongation_deg"])


def find_first_visibility_by_elongation_threshold(
    conjunction_dt_utc: datetime,
    threshold_deg: float = 8.0,
    search_hours: int = 48,
    coarse_step_minutes: int = 5,
) -> dict[str, object] | None:
    """Find the first instant elongation reaches ``threshold_deg``."""

    if coarse_step_minutes <= 0:
        raise ValueError("coarse_step_minutes must be positive")

    start = ensure_utc(conjunction_dt_utc)
    end = start + timedelta(hours=search_hours)
    step = timedelta(minutes=coarse_step_minutes)

    previous_t = start
    previous_e = elongation_at(previous_t)
    if previous_e >= threshold_deg:
        return _result(previous_t, previous_e, threshold_deg)

    t = previous_t + step
    while t <= end:
        e = elongation_at(t)
        if e >= threshold_deg:
            refined_t = _interpolate_threshold_time(previous_t, previous_e, t, e, threshold_deg)
            return _result(refined_t, elongation_at(refined_t), threshold_deg)
        previous_t = t
        previous_e = e
        t += step

    return None


def _result(dt_utc: datetime, elongation_deg: float, threshold_deg: float) -> dict[str, object]:
    return {
        "time_utc": ensure_utc(dt_utc),
        "elongation_deg": elongation_deg,
        "threshold_deg": threshold_deg,
        "method": "elongation_threshold_8deg",
    }


def _interpolate_threshold_time(
    lower_t: datetime,
    lower_e: float,
    upper_t: datetime,
    upper_e: float,
    threshold_deg: float,
) -> datetime:
    """Linearly interpolate, then polish with binary search to one second."""

    span_seconds = (upper_t - lower_t).total_seconds()
    if upper_e == lower_e:
        estimate = lower_t + timedelta(seconds=span_seconds / 2)
    else:
        fraction = (threshold_deg - lower_e) / (upper_e - lower_e)
        fraction = max(0.0, min(1.0, fraction))
        estimate = lower_t + timedelta(seconds=span_seconds * fraction)

    lo = max(lower_t, estimate - timedelta(minutes=2))
    hi = min(upper_t, estimate + timedelta(minutes=2))
    if elongation_at(lo) > threshold_deg:
        lo = lower_t
    if elongation_at(hi) < threshold_deg:
        hi = upper_t

    while (hi - lo).total_seconds() > 1:
        mid = lo + (hi - lo) / 2
        if elongation_at(mid) >= threshold_deg:
            hi = mid
        else:
            lo = mid

    return hi.astimezone(timezone.utc)
