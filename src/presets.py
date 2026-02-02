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
