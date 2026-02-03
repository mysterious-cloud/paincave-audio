"""Preset loading, validation, and listing."""

import json
from pathlib import Path

from jsonschema import validate, ValidationError

PRESETS_DIR = Path(__file__).parent.parent / "presets"
PRESETS_V2_DIR = PRESETS_DIR / "v2"
SCHEMA_PATH = PRESETS_DIR / "schema.json"
SCHEMA_V2_PATH = PRESETS_DIR / "schema-v2.json"

_schema_cache = None
_schema_v2_cache = None


def _load_schema() -> dict:
    """Load v1 schema lazily."""
    global _schema_cache
    if _schema_cache is None:
        with open(SCHEMA_PATH) as f:
            _schema_cache = json.load(f)
    return _schema_cache


def _load_schema_v2() -> dict:
    """Load v2 schema lazily."""
    global _schema_v2_cache
    if _schema_v2_cache is None:
        with open(SCHEMA_V2_PATH) as f:
            _schema_v2_cache = json.load(f)
    return _schema_v2_cache


def is_v2_preset(preset: dict) -> bool:
    """Check if preset uses v2 format (has regions array)."""
    return "regions" in preset


def validate_preset(preset: dict) -> None:
    """
    Validate a preset dict against the appropriate JSON schema.

    Detects v1 vs v2 format and uses the correct schema.
    Raises ValueError with field path and reason on failure.
    """
    if is_v2_preset(preset):
        schema = _load_schema_v2()
    else:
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
    - Otherwise search presets/ and presets/v2/ directories by name
    - Supports "v2/name" syntax for explicit v2 presets
    - Validates against appropriate schema before returning
    """
    path = Path(name_or_path)
    if path.exists() and path.is_file():
        with open(path) as f:
            preset = json.load(f)
        validate_preset(preset)
        return preset

    # Search by name
    name = str(name_or_path)

    # Handle "v2/name" syntax
    if name.startswith("v2/"):
        name = name[3:]  # Remove "v2/" prefix
        if not name.endswith(".json"):
            name += ".json"
        preset_path = PRESETS_V2_DIR / name
        if preset_path.exists():
            with open(preset_path) as f:
                preset = json.load(f)
            validate_preset(preset)
            return preset
        raise FileNotFoundError(
            f"V2 preset '{name_or_path}' not found. Searched: {PRESETS_V2_DIR}"
        )

    if not name.endswith(".json"):
        name += ".json"

    # Search v1 presets first
    preset_path = PRESETS_DIR / name
    if preset_path.exists():
        with open(preset_path) as f:
            preset = json.load(f)
        validate_preset(preset)
        return preset

    # Then search v2 presets
    preset_path = PRESETS_V2_DIR / name
    if preset_path.exists():
        with open(preset_path) as f:
            preset = json.load(f)
        validate_preset(preset)
        return preset

    raise FileNotFoundError(
        f"Preset '{name_or_path}' not found. Searched: {PRESETS_DIR}, {PRESETS_V2_DIR}"
    )


def list_presets(region: str | None = None, include_v2: bool = True) -> list[dict]:
    """
    List available presets with metadata.

    Args:
        region: Filter by "head" or "tail" (None = all, ignored for v2)
        include_v2: Include v2 format presets (default True)

    Returns list of dicts with name, region, description, default_duration, version.
    """
    results = []

    # V1 presets
    if PRESETS_DIR.exists():
        for path in sorted(PRESETS_DIR.glob("*.json")):
            if path.name in ("schema.json", "schema-v2.json"):
                continue
            try:
                with open(path) as f:
                    data = json.load(f)
                # Skip v2 presets in main dir (shouldn't be there but just in case)
                if is_v2_preset(data):
                    continue
                preset_region = data.get("region", "tail")
                if region and preset_region != region:
                    continue
                results.append({
                    "name": path.stem,
                    "region": preset_region,
                    "description": data.get("description", ""),
                    "default_duration": data.get("duration", {}).get("default_seconds", 5),
                    "version": 1,
                })
            except (json.JSONDecodeError, KeyError):
                continue

    # V2 presets
    if include_v2 and PRESETS_V2_DIR.exists():
        for path in sorted(PRESETS_V2_DIR.glob("*.json")):
            try:
                with open(path) as f:
                    data = json.load(f)
                if not is_v2_preset(data):
                    continue
                results.append({
                    "name": f"v2/{path.stem}",
                    "region": "v2",  # v2 presets define regions explicitly
                    "description": data.get("description", ""),
                    "default_duration": None,  # v2 presets don't have default_duration
                    "version": 2,
                })
            except (json.JSONDecodeError, KeyError):
                continue

    return results
