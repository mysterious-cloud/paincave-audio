"""Tests for the 'new' CLI subcommand."""

import json
import pytest
from pathlib import Path

from presets import validate_preset, PRESETS_DIR


class TestCmdNew:
    """Tests for `cli.py new` command."""

    def test_creates_preset_file(self, tmp_path, monkeypatch):
        """Running 'new test_preset' should create presets/test_preset.json."""
        from templates import scaffold_preset
        from cli import cmd_new

        # Monkeypatch PRESETS_DIR to use tmp_path
        import presets
        monkeypatch.setattr(presets, "PRESETS_DIR", tmp_path)

        class Args:
            name = "test_scaffold"
            template = "blank"

        cmd_new(Args())

        output_file = tmp_path / "test_scaffold.json"
        assert output_file.exists()

        with open(output_file) as f:
            preset = json.load(f)
        assert preset["name"] == "test_scaffold"
        validate_preset(preset)

    def test_refuses_overwrite(self, tmp_path, monkeypatch):
        """Should error if file already exists."""
        import presets
        monkeypatch.setattr(presets, "PRESETS_DIR", tmp_path)

        # Create existing file
        (tmp_path / "existing.json").write_text("{}")

        class Args:
            name = "existing"
            template = "blank"

        from cli import cmd_new
        with pytest.raises(SystemExit):
            cmd_new(Args())

    def test_invalid_name_rejected(self, tmp_path, monkeypatch):
        """Names not matching the schema pattern should be rejected."""
        import presets
        monkeypatch.setattr(presets, "PRESETS_DIR", tmp_path)

        class Args:
            name = "InvalidName"
            template = "blank"

        from cli import cmd_new
        with pytest.raises(SystemExit):
            cmd_new(Args())
