"""Tests for preset templates and scaffolding."""

import json
import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from templates import TEMPLATES, scaffold_preset
from presets import validate_preset


class TestTemplates:
    """All built-in templates must be valid presets."""

    @pytest.mark.parametrize("template_name", ["blank", "head_fade", "tail_fade"])
    def test_template_validates(self, template_name):
        """Each template, when given a name, must pass schema validation."""
        preset = scaffold_preset("test_name", template_name)
        validate_preset(preset)

    @pytest.mark.parametrize("template_name", ["blank", "head_fade", "tail_fade"])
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

    def test_head_fade_is_head_region(self):
        """head_fade template should have region=head."""
        preset = scaffold_preset("test", "head_fade")
        assert preset["region"] == "head"

    def test_tail_fade_is_tail_region(self):
        """tail_fade template should have region=tail."""
        preset = scaffold_preset("test", "tail_fade")
        assert preset["region"] == "tail"
