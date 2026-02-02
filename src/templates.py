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
