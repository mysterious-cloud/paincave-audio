"""Built-in preset templates for scaffolding."""

import copy

TEMPLATES = {
    "blank": {
        "name": "",
        "description": "TODO: describe this preset",
        "target": "head",
        "duration": 4.0,
        "effects": [],
    },
    "head_swell": {
        "name": "",
        "description": "Reverb swell building into track start",
        "target": "head",
        "duration": 2.0,
        "mode": "swell",
        "capture_seconds": 8.0,
        "effects": [
            {"type": "Reverb", "params": {"room_size": 0.9, "wet_level": 1.0}}
        ],
        "fade": {"from": -40, "to": 0, "curve": "ease_out"},
    },
    "tail_decay": {
        "name": "",
        "description": "Reverb tail fade out after track ends",
        "target": "tail",
        "duration": 3.0,
        "mode": "decay",
        "capture_seconds": 6.0,
        "effects": [
            {"type": "Reverb", "params": {"room_size": 0.8, "wet_level": 0.7, "damping": 0.3}}
        ],
        "fade": {"from": 0, "to": -60, "curve": "exponential"},
    },
}


def scaffold_preset(name: str, template: str = "blank") -> dict:
    """Create a new preset dict from a built-in template.

    Args:
        name: Preset identifier (lowercase, underscores)
        template: Template name (blank, head_swell, tail_decay)

    Returns a deep copy of the template with name set.
    """
    if template not in TEMPLATES:
        available = ", ".join(sorted(TEMPLATES))
        raise ValueError(f"Unknown template '{template}'. Available: {available}")

    preset = copy.deepcopy(TEMPLATES[template])
    preset["name"] = name
    return preset
