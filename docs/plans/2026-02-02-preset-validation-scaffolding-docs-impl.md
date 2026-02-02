# Preset Validation, Scaffolding & Doc Fixes — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add schema validation to preset loading, a `new` CLI command for scaffolding presets, fix all CLI references in docs, and untrack vst-registry.json.

**Architecture:** Four independent changes. Validation modifies `presets.py` load path. Scaffolding adds `src/templates.py` + CLI subcommand. Docs are a find-replace plus manual edits. Gitignore is one line + git rm.

**Tech Stack:** Python 3.11+, jsonschema, argparse, pytest

---

## Task 1: Add jsonschema dependency

**Files:**
- Modify: `pyproject.toml`

**Step 1: Add jsonschema to dependencies**

Edit `pyproject.toml` — add `jsonschema>=4.20.0` to the dependencies list:

```toml
[project]
name = "paincave-audio-editor"
version = "1.0.0"
requires-python = ">=3.11"
dependencies = [
    "pedalboard>=0.9.0",
    "numpy>=1.24.0",
    "soundfile>=0.12.0",
    "jsonschema>=4.20.0",
]
```

**Step 2: Install and verify**

Run: `cd /Users/mcyze/Documents/Development/paincave-audio && uv sync`
Expected: Resolves and installs jsonschema

Run: `uv run python -c "import jsonschema; print(jsonschema.__version__)"`
Expected: Prints version number (4.x)

**Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "feat: add jsonschema dependency for preset validation"
```

---

## Task 2: Preset schema validation

**Files:**
- Modify: `src/presets.py`
- Create: `tests/test_presets.py`

**Step 1: Write the failing tests**

Create `tests/test_presets.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/mcyze/Documents/Development/paincave-audio && uv run pytest tests/test_presets.py -v`
Expected: FAIL — `ImportError: cannot import name 'validate_preset' from 'presets'`

**Step 3: Implement validate_preset and integrate into load_preset**

Edit `src/presets.py` — replace the full file content:

```python
"""Preset loading, validation, and listing."""

import json
from pathlib import Path

from jsonschema import validate, ValidationError

PRESETS_DIR = Path(__file__).parent.parent / "presets"
SCHEMA_PATH = PRESETS_DIR / "schema.json"

_schema_cache = None


def _load_schema() -> dict:
    global _schema_cache
    if _schema_cache is None:
        with open(SCHEMA_PATH) as f:
            _schema_cache = json.load(f)
    return _schema_cache


def validate_preset(preset: dict) -> None:
    """
    Validate a preset dict against the JSON schema.

    Raises ValueError with field path and reason on failure.
    """
    schema = _load_schema()
    try:
        validate(instance=preset, schema=schema)
    except ValidationError as e:
        path = " → ".join(str(p) for p in e.absolute_path) or "(root)"
        raise ValueError(f"Invalid preset at {path}: {e.message}") from e


def load_preset(name_or_path: str | Path) -> dict:
    """
    Load a preset by name or file path.

    - If path exists as a file, load it directly
    - Otherwise search presets/ directory by name
    - Validates against schema before returning
    """
    path = Path(name_or_path)
    if path.exists() and path.is_file():
        with open(path) as f:
            preset = json.load(f)
        validate_preset(preset)
        return preset

    # Search by name
    name = str(name_or_path)
    if not name.endswith(".json"):
        name += ".json"

    preset_path = PRESETS_DIR / name
    if preset_path.exists():
        with open(preset_path) as f:
            preset = json.load(f)
        validate_preset(preset)
        return preset

    raise FileNotFoundError(
        f"Preset '{name_or_path}' not found. Searched: {PRESETS_DIR}"
    )


def list_presets(region: str | None = None) -> list[dict]:
    """
    List available presets with metadata.

    Args:
        region: Filter by "head" or "tail" (None = all)

    Returns list of dicts with name, region, description, default_duration.
    """
    results = []
    if not PRESETS_DIR.exists():
        return results

    for path in sorted(PRESETS_DIR.glob("*.json")):
        if path.name == "schema.json":
            continue
        try:
            with open(path) as f:
                data = json.load(f)
            preset_region = data.get("region", "tail")
            if region and preset_region != region:
                continue
            results.append({
                "name": path.stem,
                "region": preset_region,
                "description": data.get("description", ""),
                "default_duration": data.get("duration", {}).get("default_seconds", 5),
            })
        except (json.JSONDecodeError, KeyError):
            continue

    return results
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_presets.py -v`
Expected: All tests PASS

**Step 5: Run the CLI to verify existing presets still work**

Run: `uv run src/cli.py list`
Expected: Lists all presets without errors

**Step 6: Commit**

```bash
git add src/presets.py tests/test_presets.py
git commit -m "feat: validate presets against JSON schema on load"
```

---

## Task 3: Preset scaffolding templates

**Files:**
- Create: `src/templates.py`
- Create: `tests/test_templates.py`

**Step 1: Write the failing tests**

Create `tests/test_templates.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_templates.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'templates'`

**Step 3: Implement templates.py**

Create `src/templates.py`:

```python
"""Built-in preset templates for scaffolding."""

import copy

TEMPLATES = {
    "blank": {
        "name": "",
        "description": "TODO: describe this preset",
        "region": "tail",
        "duration": {"default_seconds": 5, "min_seconds": 1, "max_seconds": 15},
        "effects": [],
        "master": {
            "volume": {"start": 1.0, "end": 0.0, "curve": "linear"}
        },
    },
    "head_fade": {
        "name": "",
        "description": "Fade in with subtle reverb",
        "region": "head",
        "duration": {"default_seconds": 3, "min_seconds": 1, "max_seconds": 10},
        "effects": [
            {
                "type": "Reverb",
                "params": {"room_size": 0.5, "wet_level": 0.3},
                "automation": {
                    "wet_level": {"start": 0.5, "end": 0.0, "curve": "linear"}
                },
            }
        ],
        "master": {
            "volume": {"start": 0.0, "end": 1.0, "curve": "s_curve"}
        },
    },
    "tail_fade": {
        "name": "",
        "description": "Reverb wash fadeout",
        "region": "tail",
        "duration": {"default_seconds": 5, "min_seconds": 2, "max_seconds": 15},
        "processing": {"pad_seconds": 3.0},
        "effects": [
            {
                "type": "Reverb",
                "params": {"room_size": 0.8, "wet_level": 0.7, "damping": 0.3},
            }
        ],
        "master": {
            "dry_wet": {"start": 0.0, "end": 1.0, "curve": "s_curve"},
            "volume": {"start": 1.0, "end": 0.0, "curve": "exponential"}
        },
    },
}


def scaffold_preset(name: str, template: str = "blank") -> dict:
    """
    Create a new preset dict from a built-in template.

    Args:
        name: Preset identifier (lowercase, underscores)
        template: Template name (blank, head_fade, tail_fade)

    Returns a deep copy of the template with name set.
    Raises ValueError if template is unknown.
    """
    if template not in TEMPLATES:
        available = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"Unknown template '{template}'. Available: {available}")

    preset = copy.deepcopy(TEMPLATES[template])
    preset["name"] = name
    return preset
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_templates.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add src/templates.py tests/test_templates.py
git commit -m "feat: add built-in preset templates for scaffolding"
```

---

## Task 4: Add `new` CLI subcommand

**Files:**
- Modify: `src/cli.py`
- Create: `tests/test_cli_new.py`

**Step 1: Write the failing test**

Create `tests/test_cli_new.py`:

```python
"""Tests for the 'new' CLI subcommand."""

import json
import subprocess
import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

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
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_cli_new.py -v`
Expected: FAIL — `ImportError: cannot import name 'cmd_new' from 'cli'`

**Step 3: Add cmd_new and CLI subcommand**

Edit `src/cli.py` — add the `cmd_new` function after the `cmd_batch` function (after line 82):

```python
def cmd_new(args):
    import json
    import re
    from presets import PRESETS_DIR, validate_preset
    from templates import scaffold_preset

    name = args.name
    if not re.match(r"^[a-z][a-z0-9_]*$", name):
        print(f"Invalid preset name '{name}'. Use lowercase letters, numbers, underscores.")
        sys.exit(1)

    output_path = PRESETS_DIR / f"{name}.json"
    if output_path.exists():
        print(f"Preset already exists: {output_path}")
        sys.exit(1)

    preset = scaffold_preset(name, args.template)
    validate_preset(preset)

    with open(output_path, "w") as f:
        json.dump(preset, f, indent=2)
        f.write("\n")

    print(f"Created {output_path}")
    print(f"Template: {args.template}")
    print(f"Edit the file to customize your transition.")
```

Then add the subparser in the `main()` function, after the batch subparser block (after line 219):

```python
    # new
    p_new = sub.add_parser("new", help="Create a new preset from a template")
    p_new.add_argument("name", help="Preset name (lowercase, underscores)")
    p_new.add_argument(
        "--template",
        default="blank",
        choices=["blank", "head_fade", "tail_fade"],
        help="Template to start from (default: blank)",
    )
    p_new.set_defaults(func=cmd_new)
```

**Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_cli_new.py -v`
Expected: All tests PASS

**Step 5: Manual smoke test**

Run: `uv run src/cli.py new test_delete_me --template tail_fade`
Expected: Prints "Created .../presets/test_delete_me.json"

Run: `uv run src/cli.py list`
Expected: Shows test_delete_me in tail transitions list

Clean up: `rm presets/test_delete_me.json`

**Step 6: Commit**

```bash
git add src/cli.py tests/test_cli_new.py
git commit -m "feat: add 'new' command to scaffold presets from templates"
```

---

## Task 5: Fix documentation

**Files:**
- Modify: `docs/audio-transitions.md`

**Step 1: Replace all `transition` CLI references**

Find and replace all occurrences of CLI commands in the doc. The pattern is `transition <subcommand>` appearing in code blocks and inline code. Replace with `uv run src/cli.py <subcommand>`.

Specific replacements:
- `transition apply` → `uv run src/cli.py apply`
- `transition list` → `uv run src/cli.py list`
- `transition batch` → `uv run src/cli.py batch`
- `transition vst` → `uv run src/cli.py vst`
- `transition new` → `uv run src/cli.py new`
- `'transition vst scan'` (in Python code strings, lines 1259 and 1707) → `'uv run src/cli.py vst scan'`

**Step 2: Remove vst export documentation**

Delete the `vst export` section around line 947-949:
```
# Export parameter template
transition vst export ValhallaRoom -o valhalla_template.json
```

**Step 3: Update the `new` command documentation**

Replace the old `new` command section (around lines 952-959) with the actual template-based design:

```markdown
### 9.6 Create New Preset

```bash
# Create from blank template
uv run src/cli.py new my_custom_outro

# Choose a template
uv run src/cli.py new my_intro --template head_fade
uv run src/cli.py new my_outro --template tail_fade

# Available templates: blank (default), head_fade, tail_fade
```

Creates `presets/<name>.json` — edit the file to customize.
```

**Step 4: Verify no remaining `transition ` references**

Search the doc for any remaining bare `transition ` commands that were missed.

Run: `grep -c "transition " docs/audio-transitions.md`
Expected: 0 (or only prose usage like "audio transition", not CLI commands)

**Step 5: Commit**

```bash
git add docs/audio-transitions.md
git commit -m "docs: fix CLI command references, remove vst export, update new command"
```

---

## Task 6: Exclude vst-registry.json from git

**Files:**
- Modify: `.gitignore`

**Step 1: Add to .gitignore**

Add `vst-registry.json` to `.gitignore`:

```
*.wav
.venv/
__pycache__/
vst-registry.json
```

**Step 2: Untrack the file**

Run: `cd /Users/mcyze/Documents/Development/paincave-audio && git rm --cached vst-registry.json`
Expected: `rm 'vst-registry.json'`

Verify the local file still exists:
Run: `ls -la vst-registry.json`
Expected: File still present on disk

**Step 3: Commit**

```bash
git add .gitignore
git commit -m "chore: untrack vst-registry.json, add to .gitignore"
```

---

## Task 7: Final verification

**Step 1: Run all tests**

Run: `uv run pytest tests/ -v`
Expected: All tests PASS

**Step 2: Verify CLI commands**

Run: `uv run src/cli.py list`
Expected: Lists all presets

Run: `uv run src/cli.py new --help`
Expected: Shows help for new command with template choices

**Step 3: Verify git status is clean**

Run: `git status`
Expected: Clean working tree (except vst-registry.json shown as untracked — wait, no, it's in .gitignore now so it should be hidden)

Run: `git log --oneline -6`
Expected: 6 new commits in order
