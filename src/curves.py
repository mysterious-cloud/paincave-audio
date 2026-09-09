"""Envelope interpolation functions for parameter automation."""

import numpy as np


def normalize_envelope(envelope: dict) -> dict:
    """Normalize envelope to internal format (start/end/delay/duration).

    Presets use: { from, to, curve, start_percent, end_percent }
    Engine uses: { start, end, curve, delay, duration }

    If already in engine format (has 'start' key), returns as-is.
    """
    if "start" in envelope:
        return envelope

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
        k = 4.0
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

    Accepts both preset format (from/to) and engine format (start/end).
    Returns shape (num_samples,) array.
    """
    envelope = normalize_envelope(envelope)

    start = envelope["start"]
    end = envelope["end"]
    curve = envelope.get("curve", "linear")
    delay = envelope.get("delay", 0.0)
    duration = envelope.get("duration", 1.0 - delay)

    t_global = np.linspace(0, 1, num_samples)
    result = np.full(num_samples, start, dtype=np.float64)

    active_start = delay
    active_end = delay + duration
    mask = (t_global >= active_start) & (t_global <= active_end)

    if np.any(mask):
        t_local = (t_global[mask] - active_start) / max(duration, 1e-10)
        result[mask] = interpolate(start, end, t_local, curve)

    past_end = t_global > active_end
    result[past_end] = end

    return result


def interpolate_single(envelope: dict, t: float) -> float:
    """Interpolate a single value from an envelope at normalized time t."""
    envelope = normalize_envelope(envelope)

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
