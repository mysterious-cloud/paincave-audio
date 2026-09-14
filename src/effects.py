"""Effect instantiation from preset config — built-in Pedalboard effects and VST3/AU plugins."""

import sys

from pedalboard import (
    Bitcrush, Chorus, Clipping, Compressor, Convolution, Delay,
    Distortion, Gain, HighShelfFilter, HighpassFilter, LadderFilter,
    Limiter, LowShelfFilter, LowpassFilter, NoiseGate, PeakFilter,
    Phaser, Reverb, load_plugin,
)

from vst_registry import VSTRegistry

# PitchShift, Resample, MP3Compressor and GSMFullRateCompressor are not offered: they buffer
# (latency) under chunked processing and return fewer frames, which processing rejects.
BUILTIN_EFFECTS: dict[str, type] = {
    "Reverb": Reverb,
    "Delay": Delay,
    "Chorus": Chorus,
    "Phaser": Phaser,
    "Compressor": Compressor,
    "Gain": Gain,
    "Limiter": Limiter,
    "Distortion": Distortion,
    "Bitcrush": Bitcrush,
    "HighpassFilter": HighpassFilter,
    "LowpassFilter": LowpassFilter,
    "HighShelfFilter": HighShelfFilter,
    "LowShelfFilter": LowShelfFilter,
    "PeakFilter": PeakFilter,
    "LadderFilter": LadderFilter,
    "Convolution": Convolution,
    "NoiseGate": NoiseGate,
    "Clipping": Clipping,
}


def _default_fits(parameter, value) -> bool:
    """True when a raw registry default already has the parameter's type (float, bool or a valid
    choice). Otherwise pedalboard rejects it (bypass=0.0, program='0.0') or silently coerces it."""
    if parameter.type is float:
        return type(value) in (int, float)
    return type(value) is parameter.type and (parameter.type is bool or value in parameter.valid_values)


def _apply_plugin_params(instance, registry: VSTRegistry | None, path: str, params: dict, automation: dict):
    """Apply registry defaults first (best effort, skipped with a warning), then preset params (strict)."""
    # Plugins store unknown names as plain attributes without error, so a misspelled name would do nothing.
    for k in (*params, *automation):
        if k not in instance.parameters:
            raise ValueError(f"Could not set plugin parameter {k}: plugin has no such parameter")
    if registry:
        # Find registry entry by path
        for info in registry.plugins.values():
            if info.get("path") == path and "parameters" in info:
                for pname, pinfo in info["parameters"].items():
                    if "default" not in pinfo:
                        continue
                    parameter = instance.parameters.get(pname)
                    try:
                        if parameter is None:
                            raise KeyError("plugin no longer exposes this parameter")
                        if not _default_fits(parameter, pinfo["default"]):
                            raise TypeError(f"{pinfo['default']!r} does not match the plugin parameter type")
                        setattr(instance, pname, pinfo["default"])
                    except Exception as e:
                        print(f"  Warning: skipped registry default {pname}: {e}", file=sys.stderr)
                break
    # Preset params override registry defaults
    for k, v in params.items():
        try:
            setattr(instance, k, v)
        except Exception as e:
            raise ValueError(f"Could not set plugin parameter {k}: {e}") from e


def instantiate_effect(config: dict, registry: VSTRegistry | None = None) -> dict:
    """
    Create an effect instance from a preset config entry.

    Returns dict with:
        instance — the Pedalboard plugin object
        automation — dict of parameter name → envelope
    """
    if sum(name in config for name in ("type", "plugin", "path")) != 1:
        raise ValueError("Each effect must specify exactly one of type, plugin or path")
    params = config.get("params", {})
    automation = config.get("automation", {})

    # Built-in effect
    if "type" in config:
        effect_type = config["type"]
        if effect_type not in BUILTIN_EFFECTS:
            raise ValueError(f"Unknown built-in effect: {effect_type}")
        instance = BUILTIN_EFFECTS[effect_type](**params)
        return {"instance": instance, "automation": automation}

    # Plugin by registry short name
    if "plugin" in config:
        if registry is None:
            registry = VSTRegistry.load()
        path = registry.resolve(config["plugin"])
        instance = load_plugin(path)
        _apply_plugin_params(instance, registry, path, params, automation)
        return {"instance": instance, "automation": automation}

    # Direct path
    if "path" in config:
        if registry is None:
            registry = VSTRegistry.load_or_empty()
        instance = load_plugin(config["path"])
        _apply_plugin_params(instance, registry, config["path"], params, automation)
        return {"instance": instance, "automation": automation}

    raise ValueError(f"Effect config must have 'type', 'plugin', or 'path': {config}")


def instantiate_effects(configs: list[dict], registry: VSTRegistry | None = None) -> list[dict]:
    """Instantiate all effects from a preset's effects array."""
    return [instantiate_effect(c, registry) for c in configs]
