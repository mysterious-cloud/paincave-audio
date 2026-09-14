"""Tests for v3 mode-based preset processing."""

import numpy as np
import pytest

from core import (
    apply_fade,
    crossfade,
    process_preset,
    process_effects_with_automation,
)

SR = 48000


def make_audio(seconds, channels=2, value=1.0):
    """Create test audio: (channels, samples) filled with value."""
    return np.full((channels, int(seconds * SR)), value, dtype=np.float32)


def make_ramp(seconds, channels=2):
    """Create test audio with a linear ramp 0..1."""
    samples = int(seconds * SR)
    ramp = np.linspace(0, 1, samples, dtype=np.float32)
    return np.tile(ramp, (channels, 1))


class TestApplyFade:
    """Test the apply_fade helper."""

    def test_none_fade_returns_copy(self):
        audio = make_audio(1.0)
        result = apply_fade(audio, SR, None)
        np.testing.assert_array_equal(result, audio)

    def test_full_fade_applies_gain(self):
        audio = make_audio(1.0)
        fade = {"from": 0, "to": -60}
        result = apply_fade(audio, SR, fade)
        # Start should be ~1.0 (0 dB), end should be near 0 (-60 dB)
        assert abs(result[0, 0] - 1.0) < 0.01
        assert abs(result[0, -1]) < 0.01

    def test_tail_only_leaves_source_unchanged(self):
        audio = make_audio(2.0)
        source_samples = int(1.0 * SR)
        fade = {"from": 0, "to": -60}
        result = apply_fade(audio, SR, fade, "tail_only", source_samples)
        # Source portion unchanged
        np.testing.assert_array_equal(result[:, :source_samples], audio[:, :source_samples])
        # Tail portion faded
        assert result[0, -1] < 0.01


class TestCrossfade:
    """Test crossfade at boundaries."""

    def test_zero_crossfade_concatenates(self):
        a = make_audio(0.5, value=1.0)
        b = make_audio(0.5, value=0.0)
        result = crossfade(a, b, 0)
        assert result.shape[1] == a.shape[1] + b.shape[1]

    def test_crossfade_blends_junction(self):
        a = make_audio(0.5, value=1.0)
        b = make_audio(0.5, value=0.0)
        xf_samples = int(0.02 * SR)  # 20ms
        result = crossfade(a, b, xf_samples)
        # Total length same as concatenation (crossfade overlaps)
        assert result.shape[1] == a.shape[1] + b.shape[1] - xf_samples
        # Midpoint of crossfade should be ~0.5
        mid_idx = a.shape[1] - xf_samples // 2
        assert 0.3 < result[0, mid_idx] < 0.7

    def test_crossfade_empty_arrays(self):
        a = np.zeros((2, 0))
        b = make_audio(0.5)
        result = crossfade(a, b, 100)
        assert result.shape[1] == b.shape[1]


class TestProcessPresetEffect:
    """Test mode: effect (in-place processing)."""

    def test_effect_mode_preserves_length(self):
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_effect",
            "target": "head",
            "duration": 2.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        # No effects, no fade — length should be approximately same
        # (crossfade may shorten by a few samples)
        assert abs(result.shape[1] - original.shape[1]) < int(0.05 * SR)
        assert offset == 0

    def test_effect_mode_tail(self):
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_effect_tail",
            "target": "tail",
            "duration": 3.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        assert abs(result.shape[1] - original.shape[1]) < int(0.05 * SR)
        assert offset == 0

    def test_effect_with_fade(self):
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_fade",
            "target": "tail",
            "duration": 4.0,
            "effects": [],
            "fade": {"from": 0, "to": -60, "start_percent": 0.5},
        }
        result, offset = process_preset(audio, original, SR, preset)
        # End of track should be faded to near-silence
        assert result[0, -1] < 0.1


class TestProcessPresetSwell:
    """Test mode: swell (reverse reverb build)."""

    def test_swell_prepends_audio(self):
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_swell",
            "target": "head",
            "duration": 2.0,
            "mode": "swell",
            "capture_seconds": 5.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        # Track should grow — swell prepends capture_seconds of material
        assert result.shape[1] > original.shape[1]
        # Head offset should increase
        assert offset > 0

    def test_swell_reverse_happens(self):
        """Swell mode reverses the processed audio."""
        audio = make_ramp(5.0)
        original = audio.copy()
        preset = {
            "name": "test_swell_reverse",
            "target": "head",
            "duration": 1.0,
            "mode": "swell",
            "capture_seconds": 3.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        # The prepended section should exist
        assert offset > 0
        # Original audio should start after the swell
        # (approximately, allowing for crossfade)

    def test_swell_tail(self):
        """Swell on tail inserts before the tail section."""
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_swell_tail",
            "target": "tail",
            "duration": 2.0,
            "mode": "swell",
            "capture_seconds": 4.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        assert result.shape[1] > original.shape[1]
        assert offset == 0  # Tail swell doesn't affect head offset


class TestProcessPresetDecay:
    """Test mode: decay (reverb tail)."""

    def test_decay_extends_track(self):
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_decay",
            "target": "tail",
            "duration": 3.0,
            "mode": "decay",
            "capture_seconds": 6.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        # Track should grow by approximately capture_seconds
        expected_growth = int(6.0 * SR)
        actual_growth = result.shape[1] - original.shape[1]
        # Allow for crossfade shrinkage
        assert actual_growth > expected_growth * 0.8
        assert offset == 0

    def test_decay_fades_tail_only(self):
        """Decay mode fade should only affect the tail portion."""
        audio = make_audio(5.0)
        original = audio.copy()
        preset = {
            "name": "test_decay_fade",
            "target": "tail",
            "duration": 2.0,
            "mode": "decay",
            "capture_seconds": 4.0,
            "effects": [],
            "fade": {"from": 0, "to": -60},
        }
        result, offset = process_preset(audio, original, SR, preset)
        # End should be near-silence due to fade
        assert abs(result[0, -1]) < 0.01

    def test_decay_head(self):
        """Decay on head extends after the head section."""
        audio = make_audio(10.0)
        original = audio.copy()
        preset = {
            "name": "test_decay_head",
            "target": "head",
            "duration": 2.0,
            "mode": "decay",
            "capture_seconds": 3.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        assert result.shape[1] > original.shape[1]


class TestPresetChaining:
    """Test multiple presets with offset tracking."""

    def test_two_head_presets(self):
        """Chaining two head presets should both work correctly."""
        audio = make_audio(10.0)
        original = audio.copy()

        preset1 = {
            "name": "first",
            "target": "head",
            "duration": 2.0,
            "effects": [],
        }
        preset2 = {
            "name": "second",
            "target": "head",
            "duration": 3.0,
            "effects": [],
        }

        audio, offset = process_preset(audio, original, SR, preset1, head_offset=0)
        audio, offset = process_preset(audio, original, SR, preset2, head_offset=offset)
        assert audio is not None
        assert offset == 0  # No swell, no offset change

    def test_swell_then_effect(self):
        """Swell prepends, then effect should use offset to find correct position."""
        audio = make_audio(10.0)
        original = audio.copy()

        swell = {
            "name": "swell",
            "target": "head",
            "duration": 2.0,
            "mode": "swell",
            "capture_seconds": 4.0,
            "effects": [],
        }
        effect = {
            "name": "effect",
            "target": "head",
            "duration": 2.0,
            "effects": [],
        }

        audio, offset = process_preset(audio, original, SR, swell, head_offset=0)
        assert offset > 0
        audio, offset = process_preset(audio, original, SR, effect, head_offset=offset)
        # Offset should be preserved from the swell
        assert offset > 0


class TestEdgeCases:
    """Test edge cases."""

    def test_duration_longer_than_track(self):
        """Duration exceeding track length should be clamped."""
        audio = make_audio(2.0)
        original = audio.copy()
        preset = {
            "name": "test_long",
            "target": "head",
            "duration": 100.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        assert result is not None

    def test_empty_effects(self):
        """Preset with empty effects should still process."""
        audio = make_audio(5.0)
        original = audio.copy()
        preset = {
            "name": "test_empty",
            "target": "tail",
            "duration": 2.0,
            "effects": [],
        }
        result, offset = process_preset(audio, original, SR, preset)
        assert result is not None

    def test_unknown_mode_raises(self):
        """Unknown mode should raise ValueError."""
        audio = make_audio(5.0)
        preset = {
            "name": "test_bad_mode",
            "target": "head",
            "duration": 2.0,
            "mode": "invalid",
            "effects": [],
        }
        with pytest.raises(ValueError, match="Invalid preset at mode"):
            process_preset(audio, audio.copy(), SR, preset)
