"""Tests for preset templates and scaffolding."""

import pytest

from templates import TEMPLATES, scaffold_preset
from presets import validate_preset


class TestTemplates:
    """All built-in templates must be valid presets."""

    @pytest.mark.parametrize("template_name", ["blank", "head_swell", "tail_decay"])
    def test_template_validates(self, template_name):
        """Each template, when given a name, must pass schema validation."""
        preset = scaffold_preset("test_name", template_name)
        validate_preset(preset)

    @pytest.mark.parametrize("template_name", ["blank", "head_swell", "tail_decay"])
    def test_template_sets_name(self, template_name):
        """scaffold_preset should set the name field from the argument."""
        preset = scaffold_preset("my_custom_name", template_name)
        assert preset["name"] == "my_custom_name"

    def test_unknown_template_raises(self):
        """Requesting a non-existent template should raise ValueError."""
        with pytest.raises(ValueError, match="Unknown template"):
            scaffold_preset("test", "nonexistent")

    def test_blank_has_no_effects(self):
        """Blank template should have an empty effects list."""
        preset = scaffold_preset("test", "blank")
        assert preset["effects"] == []

    def test_blank_is_head_target(self):
        """Blank template should target head."""
        preset = scaffold_preset("test", "blank")
        assert preset["target"] == "head"

    def test_head_swell_has_correct_mode(self):
        """head_swell template should have mode=swell."""
        preset = scaffold_preset("test", "head_swell")
        assert preset["mode"] == "swell"
        assert preset["target"] == "head"
        assert "capture_seconds" in preset

    def test_tail_decay_has_correct_mode(self):
        """tail_decay template should have mode=decay."""
        preset = scaffold_preset("test", "tail_decay")
        assert preset["mode"] == "decay"
        assert preset["target"] == "tail"
        assert "capture_seconds" in preset
