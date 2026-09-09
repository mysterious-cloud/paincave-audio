"""Tests for preset loading and validation."""

import json
import pytest

from presets import load_preset, validate_preset, PRESETS_DIR


class TestValidatePreset:
    """Tests for validate_preset()."""

    def test_valid_preset_passes(self):
        """A well-formed preset should not raise."""
        preset = {
            "name": "test_valid",
            "target": "head",
            "duration": 4.0,
            "effects": [],
        }
        validate_preset(preset)

    def test_missing_name_raises(self):
        """Preset without required 'name' field should raise ValueError."""
        preset = {"target": "head", "duration": 4.0, "effects": []}
        with pytest.raises(ValueError, match="name"):
            validate_preset(preset)

    def test_missing_target_raises(self):
        """Preset without required 'target' field should raise ValueError."""
        preset = {"name": "test_no_target", "duration": 4.0, "effects": []}
        with pytest.raises(ValueError, match="target"):
            validate_preset(preset)

    def test_missing_duration_raises(self):
        """Preset without required 'duration' field should raise ValueError."""
        preset = {"name": "test_no_dur", "target": "head", "effects": []}
        with pytest.raises(ValueError, match="duration"):
            validate_preset(preset)

    def test_missing_effects_raises(self):
        """Preset without required 'effects' field should raise ValueError."""
        preset = {"name": "test_no_fx", "target": "head", "duration": 4.0}
        with pytest.raises(ValueError, match="effects"):
            validate_preset(preset)

    def test_invalid_target_raises(self):
        """Target not in [head, tail] should raise ValueError."""
        preset = {"name": "test_bad_target", "target": "middle", "duration": 4.0, "effects": []}
        with pytest.raises(ValueError):
            validate_preset(preset)

    def test_invalid_name_pattern_raises(self):
        """Name not matching ^[a-z][a-z0-9_]*$ should raise ValueError."""
        preset = {"name": "InvalidName", "target": "head", "duration": 4.0, "effects": []}
        with pytest.raises(ValueError):
            validate_preset(preset)

    def test_swell_without_capture_raises(self):
        """Swell mode without capture_seconds should raise ValueError."""
        preset = {
            "name": "test_swell_no_cap",
            "target": "head",
            "duration": 2.0,
            "mode": "swell",
            "effects": [],
        }
        with pytest.raises(ValueError):
            validate_preset(preset)

    def test_swell_with_capture_passes(self):
        """Swell mode with capture_seconds should pass."""
        preset = {
            "name": "test_swell_ok",
            "target": "head",
            "duration": 2.0,
            "mode": "swell",
            "capture_seconds": 5.0,
            "effects": [],
        }
        validate_preset(preset)

    def test_valid_preset_with_effects_passes(self):
        """Preset with a built-in effect should validate."""
        preset = {
            "name": "test_with_effect",
            "target": "tail",
            "duration": 3.0,
            "effects": [{"type": "Reverb", "params": {"room_size": 0.8}}],
        }
        validate_preset(preset)

    def test_valid_preset_with_fade_passes(self):
        """Preset with fade envelope should validate."""
        preset = {
            "name": "test_with_fade",
            "target": "tail",
            "duration": 4.0,
            "effects": [],
            "fade": {"from": 0, "to": -60, "curve": "exponential"},
        }
        validate_preset(preset)


class TestLoadPreset:
    """Tests for load_preset() with validation integrated."""

    def test_load_existing_preset(self):
        """Loading a known preset should return a dict with 'name' key."""
        preset = load_preset("phaser_head")
        assert preset["name"] == "phaser_head"
        assert "effects" in preset
        assert preset["target"] == "head"

    def test_load_nonexistent_raises(self):
        """Loading a missing preset should raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            load_preset("nonexistent_preset_xyz")

    def test_load_invalid_json_file(self, tmp_path):
        """Loading a JSON file that fails validation should raise ValueError."""
        bad_preset = tmp_path / "bad.json"
        bad_preset.write_text(json.dumps({"effects": []}))
        with pytest.raises(ValueError, match="name"):
            load_preset(str(bad_preset))

    def test_all_shipped_presets_validate(self):
        """Every .json file in presets/ (except schema) must pass validation."""
        for path in sorted(PRESETS_DIR.glob("*.json")):
            if path.name == "schema.json":
                continue
            preset = load_preset(str(path))
            assert "name" in preset, f"{path.name} missing 'name'"
            assert "target" in preset, f"{path.name} missing 'target'"
            assert "duration" in preset, f"{path.name} missing 'duration'"
