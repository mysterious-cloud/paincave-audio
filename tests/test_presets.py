"""Tests for preset loading and validation."""

import json
import pytest
from pathlib import Path

# Add src to path so imports work
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from presets import load_preset, validate_preset, PRESETS_DIR


class TestValidatePreset:
    """Tests for validate_preset()."""

    def test_valid_preset_passes(self):
        """A well-formed preset should not raise."""
        preset = {
            "name": "test_valid",
            "effects": [],
        }
        validate_preset(preset)  # Should not raise

    def test_missing_name_raises(self):
        """Preset without required 'name' field should raise ValueError."""
        preset = {"effects": []}
        with pytest.raises(ValueError, match="name"):
            validate_preset(preset)

    def test_missing_effects_raises(self):
        """Preset without required 'effects' field should raise ValueError."""
        preset = {"name": "test_no_effects"}
        with pytest.raises(ValueError, match="effects"):
            validate_preset(preset)

    def test_invalid_name_pattern_raises(self):
        """Name not matching ^[a-z][a-z0-9_]*$ should raise ValueError."""
        preset = {"name": "InvalidName", "effects": []}
        with pytest.raises(ValueError):
            validate_preset(preset)

    def test_invalid_region_raises(self):
        """Region not in [head, tail] should raise ValueError."""
        preset = {"name": "test_bad_region", "effects": [], "region": "middle"}
        with pytest.raises(ValueError):
            validate_preset(preset)

    def test_valid_preset_with_effects_passes(self):
        """Preset with a built-in effect should validate."""
        preset = {
            "name": "test_with_effect",
            "effects": [{"type": "Reverb", "params": {"room_size": 0.8}}],
        }
        validate_preset(preset)  # Should not raise


class TestLoadPreset:
    """Tests for load_preset() with validation integrated."""

    def test_load_existing_preset(self):
        """Loading a known preset should return a dict with 'name' key."""
        preset = load_preset("reverb_wash")
        assert preset["name"] == "reverb_wash"
        assert "effects" in preset

    def test_load_nonexistent_raises(self):
        """Loading a missing preset should raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            load_preset("nonexistent_preset_xyz")

    def test_load_invalid_json_file(self, tmp_path):
        """Loading a JSON file that fails validation should raise ValueError."""
        bad_preset = tmp_path / "bad.json"
        bad_preset.write_text(json.dumps({"effects": []}))  # Missing 'name'
        with pytest.raises(ValueError, match="name"):
            load_preset(str(bad_preset))

    def test_all_shipped_presets_validate(self):
        """Every .json file in presets/ (except schema) must pass validation."""
        for path in sorted(PRESETS_DIR.glob("*.json")):
            if path.name == "schema.json":
                continue
            preset = load_preset(str(path))
            assert "name" in preset, f"{path.name} missing 'name'"
