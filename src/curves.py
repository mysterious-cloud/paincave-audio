"""Envelope interpolation functions for parameter automation."""

import numpy as np


def is_v2_envelope(envelope: dict) -> bool:
    """Check if envelope uses v2 format (from/to) vs v1 (start/end)."""
    return "from" in envelope and "to" in envelope


def envelope_v2_to_v1(envelope: dict) -> dict:
    """Convert v2 envelope format to v1 for processing.

    V2: { from, to, curve, start_percent, end_percent }
    V1: { start, end, curve, delay, duration }
    """
    start_percent = envelope.get("start_percent", 0)
    end_percent = envelope.get("end_percent", 1.0)

    return {
        "start": envelope["from"],
        "end": envelope["to"],
        "curve": envelope.get("curve", "linear"),
        "delay": start_percent,
        "duration": end_percent - start_percent,
    }


def interpolate(start: float, end: float, t: np.ndarray, curve: str = "linear") -> np.ndarray:
    """
    Interpolate between start and end values over normalized time array.

    Args:
        start: Value at t=0
        end: Value at t=1
        t: Normalized time array (0.0 to 1.0)
        curve: Interpolation curve type
    """
    t = np.clip(t, 0.0, 1.0)
    diff = end - start

    if curve == "linear":
        return start + diff * t

    if curve == "exponential":
        # True exponential: steep ramp at the end, natural for filter sweeps
        k = 4.0  # steepness factor
        return start + diff * (np.expm1(k * t) / np.expm1(k))

    if curve == "logarithmic":
        return start + diff * np.log1p(t * (np.e - 1))

    if curve in ("s_curve", "ease_in_out"):
        return start + diff * (1 - np.cos(t * np.pi)) / 2

    if curve == "ease_in":
        return start + diff * (t ** 2)

    if curve == "ease_out":
        return start + diff * (1 - (1 - t) ** 2)

    if curve == "step":
        return np.where(t < 0.5, start, end)

    return start + diff * t


def generate_envelope(envelope: dict, num_samples: int) -> np.ndarray:
    """
    Generate an envelope as a 1D array of values over num_samples.

    Supports both V1 and V2 envelope formats:

    V1: { start, end, curve, delay, duration }
    V2: { from, to, curve, start_percent, end_percent }

    Returns shape (num_samples,) array.
    """
    # Convert v2 to v1 format if needed
    if is_v2_envelope(envelope):
        envelope = envelope_v2_to_v1(envelope)

    start = envelope["start"]
    end = envelope["end"]
    curve = envelope.get("curve", "linear")
    delay = envelope.get("delay", 0.0)
    duration = envelope.get("duration", 1.0 - delay)

    t_global = np.linspace(0, 1, num_samples)
    result = np.full(num_samples, start, dtype=np.float64)

    # Find active region
    active_start = delay
    active_end = delay + duration
    mask = (t_global >= active_start) & (t_global <= active_end)

    if np.any(mask):
        t_local = (t_global[mask] - active_start) / max(duration, 1e-10)
        result[mask] = interpolate(start, end, t_local, curve)

    # After envelope ends, hold at end value
    past_end = t_global > active_end
    result[past_end] = end

    return result


def interpolate_single(envelope: dict, t: float) -> float:
    """Interpolate a single value from an envelope at normalized time t.

    Supports both V1 and V2 envelope formats.
    """
    # Convert v2 to v1 format if needed
    if is_v2_envelope(envelope):
        envelope = envelope_v2_to_v1(envelope)

    start = envelope["start"]
    end = envelope["end"]
    curve = envelope.get("curve", "linear")
    delay = envelope.get("delay", 0.0)
    duration = envelope.get("duration", 1.0 - delay)

    if t < delay:
        return start
    if t >= delay + duration:
        return end

    t_local = (t - delay) / max(duration, 1e-10)
    return float(interpolate(start, end, np.array([t_local]), curve)[0])
