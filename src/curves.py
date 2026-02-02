"""Envelope interpolation functions for parameter automation."""

import numpy as np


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

    Envelope dict:
        start: float — value at region start
        end: float — value at region end
        curve: str — interpolation type (default "linear")
        delay: float — delay start as fraction 0–1 (default 0.0)
        duration: float — active duration as fraction 0–1 (default 1.0)

    Returns shape (num_samples,) array.
    """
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
    """Interpolate a single value from an envelope at normalized time t."""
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
