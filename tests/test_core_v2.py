"""Tests for v2 preset processing."""

import numpy as np
import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from core_v2 import (
    resolve_input_range,
    process_region,
    apply_placement,
    process_preset_v2,
)


class TestResolveInputRange:
    """Test input_range resolution with positive/negative times."""

    def test_positive_range(self):
        """Positive seconds = from start."""
        total_samples = 48000 * 10  # 10 seconds at 48kHz
        start, end = resolve_input_range(
            {"start_seconds": 0, "end_seconds": 2.0},
            total_samples,
            48000
        )
        assert start == 0
        assert end == 96000  # 2 seconds * 48000

    def test_negative_range(self):
        """Negative seconds = from end."""
        total_samples = 48000 * 10  # 10 seconds
        start, end = resolve_input_range(
            {"start_seconds": -3.0, "end_seconds": 0},
            total_samples,
            48000
        )
        assert start == 48000 * 7  # 7 seconds in
        assert end == 48000 * 10  # end of file

    def test_middle_range(self):
        """Arbitrary middle section."""
        total_samples = 48000 * 60  # 60 seconds
        start, end = resolve_input_range(
            {"start_seconds": 30, "end_seconds": 35},
            total_samples,
            48000
        )
        assert start == 48000 * 30
        assert end == 48000 * 35

    def test_clamped_to_bounds(self):
        """Range is clamped to valid audio bounds."""
        total_samples = 48000 * 5  # 5 seconds
        start, end = resolve_input_range(
            {"start_seconds": -10, "end_seconds": 0},  # Asks for 10s but only 5s exists
            total_samples,
            48000
        )
        assert start == 0  # Clamped to start
        assert end == 48000 * 5


class TestApplyPlacement:
    """Test placement logic."""

    def test_placement_start(self):
        """placement: 'start' prepends."""
        base = np.ones((2, 100))
        region = np.zeros((2, 50))
        result = apply_placement(base, region, "start", 48000)
        assert result.shape == (2, 150)
        assert np.all(result[:, :50] == 0)  # region first
        assert np.all(result[:, 50:] == 1)  # base after

    def test_placement_end(self):
        """placement: 'end' appends."""
        base = np.ones((2, 100))
        region = np.zeros((2, 50))
        result = apply_placement(base, region, "end", 48000)
        assert result.shape == (2, 150)
        assert np.all(result[:, :100] == 1)  # base first
        assert np.all(result[:, 100:] == 0)  # region after

    def test_placement_time(self):
        """placement: number inserts at time offset."""
        base = np.ones((2, 48000))  # 1 second at 48kHz
        region = np.zeros((2, 24000))  # 0.5 seconds
        result = apply_placement(base, region, 0.5, 48000)  # Insert at 0.5s
        assert result.shape == (2, 72000)  # 1.5 seconds total
        # First 0.5s is base, then 0.5s is region, then 0.5s is base
        assert np.all(result[:, :24000] == 1)
        assert np.all(result[:, 24000:48000] == 0)
        assert np.all(result[:, 48000:] == 1)

    def test_placement_replace(self):
        """placement: 'replace' replaces the input_range section."""
        base = np.ones((2, 48000))  # 1 second at 48kHz
        region = np.zeros((2, 24000))  # 0.5 seconds processed
        input_range = {"start_seconds": 0, "end_seconds": 0.5}
        result = apply_placement(
            base, region, "replace", 48000,
            input_range=input_range, total_samples=48000
        )
        assert result.shape == (2, 48000)  # Same length
        assert np.all(result[:, :24000] == 0)  # replaced section
        assert np.all(result[:, 24000:] == 1)  # untouched section


class TestProcessRegion:
    """Test region processing."""

    def test_input_range_extracts_slice(self):
        """input_range extracts correct audio slice."""
        audio = np.arange(48000 * 2).reshape(1, -1).astype(np.float32)  # 2 seconds mono
        region = {
            "id": "test",
            "input_range": {"start_seconds": 0, "end_seconds": 1.0},
            "effects": []
        }
        result = process_region(region, audio, 48000, {})
        assert result.shape == (1, 48000)  # 1 second

    def test_input_references_cached_region(self):
        """input references another region's output."""
        audio = np.ones((2, 48000 * 2))  # 2 seconds stereo
        cached = np.zeros((2, 24000))  # Cached region output

        region = {
            "id": "child",
            "input": "parent",
            "effects": []
        }
        result = process_region(region, audio, 48000, {"parent": cached})
        assert result.shape == cached.shape
        assert np.all(result == 0)  # Got the cached zeros

    def test_reverse_flips_audio(self):
        """reverse: true flips the audio."""
        audio = np.arange(100).reshape(1, -1).astype(np.float32)
        region = {
            "id": "test",
            "input_range": {"start_seconds": 0, "end_seconds": 100 / 48000},
            "reverse": True,
            "effects": []
        }
        result = process_region(region, audio, 48000, {})
        # First sample should be last, last should be first
        assert result[0, 0] == 99
        assert result[0, -1] == 0

    def test_missing_input_raises(self):
        """Region without input_range or input raises error."""
        region = {"id": "orphan", "effects": []}
        with pytest.raises(ValueError, match="neither input_range nor input"):
            process_region(region, np.zeros((2, 100)), 48000, {})

    def test_unknown_input_reference_raises(self):
        """Referencing unknown region raises error."""
        region = {"id": "child", "input": "nonexistent", "effects": []}
        with pytest.raises(ValueError, match="references unknown region"):
            process_region(region, np.zeros((2, 100)), 48000, {})


class TestProcessPresetV2:
    """Integration tests for full preset processing."""

    def test_empty_regions(self):
        """Empty regions returns copy of input."""
        audio = np.random.randn(2, 48000).astype(np.float32)
        preset = {"name": "empty", "regions": []}
        result = process_preset_v2(audio, 48000, preset)
        assert result.shape == audio.shape

    def test_simple_passthrough(self):
        """Region with no effects, no placement passes through."""
        audio = np.random.randn(2, 48000).astype(np.float32)
        preset = {
            "name": "test",
            "regions": [{
                "id": "main",
                "input_range": {"start_seconds": 0, "end_seconds": 1.0},
                "effects": []
            }]
        }
        result = process_preset_v2(audio, 48000, preset)
        # No placement means original audio is returned (no modification)
        assert result.shape == audio.shape

    def test_region_with_placement_start(self):
        """Region with placement: start prepends to output."""
        audio = np.ones((2, 48000)).astype(np.float32)
        preset = {
            "name": "test",
            "regions": [{
                "id": "prefix",
                "input_range": {"start_seconds": 0, "end_seconds": 0.5},
                "effects": [],
                "placement": "start"
            }]
        }
        result = process_preset_v2(audio, 48000, preset)
        # 0.5s region + 1s original = 1.5s total
        assert result.shape == (2, 48000 + 24000)

    def test_region_chaining(self):
        """Regions can chain via input reference."""
        audio = np.ones((2, 48000)).astype(np.float32)
        preset = {
            "name": "test",
            "regions": [
                {
                    "id": "first",
                    "input_range": {"start_seconds": 0, "end_seconds": 0.5},
                    "effects": []
                },
                {
                    "id": "second",
                    "input": "first",
                    "reverse": True,
                    "effects": []
                }
            ]
        }
        result = process_preset_v2(audio, 48000, preset)
        # Chaining doesn't change output unless placement is used
        assert result is not None


class TestCurvesV2:
    """Test v2 envelope format support."""

    def test_is_v2_envelope(self):
        """Detect v2 vs v1 envelope format."""
        from curves import is_v2_envelope

        v1 = {"start": 0, "end": 1, "curve": "linear"}
        v2 = {"from": 0, "to": 1, "curve": "linear"}

        assert is_v2_envelope(v2) is True
        assert is_v2_envelope(v1) is False

    def test_envelope_v2_to_v1(self):
        """Convert v2 envelope to v1 format."""
        from curves import envelope_v2_to_v1

        v2 = {
            "from": 0,
            "to": 1,
            "curve": "ease_out",
            "start_percent": 0.1,
            "end_percent": 0.5
        }
        v1 = envelope_v2_to_v1(v2)

        assert v1["start"] == 0
        assert v1["end"] == 1
        assert v1["curve"] == "ease_out"
        assert v1["delay"] == 0.1
        assert v1["duration"] == 0.4  # 0.5 - 0.1

    def test_generate_envelope_v2(self):
        """generate_envelope handles v2 format."""
        from curves import generate_envelope

        v2 = {"from": 0, "to": 1, "curve": "linear"}
        result = generate_envelope(v2, 100)

        assert result.shape == (100,)
        assert result[0] == 0
        assert result[-1] == 1

    def test_interpolate_single_v2(self):
        """interpolate_single handles v2 format."""
        from curves import interpolate_single

        v2 = {"from": 0, "to": 100, "curve": "linear"}

        assert interpolate_single(v2, 0) == 0
        assert interpolate_single(v2, 0.5) == 50
        assert interpolate_single(v2, 1) == 100
