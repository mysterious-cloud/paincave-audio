"""Effect instantiation from preset config — built-in Pedalboard effects and VST3/AU plugins."""

import sys

from pedalboard import (
    Bitcrush, Chorus, Clipping, Compressor, Convolution, Delay,
    Distortion, GSMFullRateCompressor, Gain, HighShelfFilter,
    HighpassFilter, LadderFilter, Limiter, LowShelfFilter,
    LowpassFilter, MP3Compressor, NoiseGate, PeakFilter, Phaser,
    PitchShift, Resample, Reverb, load_plugin,
)

from vst_registry import VSTRegistry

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
    "PitchShift": PitchShift,
    "Resample": Resample,
    "Clipping": Clipping,
    "MP3Compressor": MP3Compressor,
    "GSMFullRateCompressor": GSMFullRateCompressor,
}


def _apply_plugin_params(instance, registry: VSTRegistry | None, path: str, params: dict):
    """Apply registry defaults first, then preset params on top."""
    if registry:
        # Find registry entry by path
        for info in registry.plugins.values():
            if info.get("path") == path and "parameters" in info:
                for pname, pinfo in info["parameters"].items():
                    if "default" in pinfo:
                        try:
                            setattr(instance, pname, pinfo["default"])
                        except Exception as e:
                            print(f"  Warning: could not set registry default {pname}: {e}", file=sys.stderr)
                break
    # Preset params override registry defaults
    for k, v in params.items():
        try:
            setattr(instance, k, v)
        except Exception as e:
            print(f"  Warning: could not set param {k}={v}: {e}", file=sys.stderr)


def instantiate_effect(config: dict, registry: VSTRegistry | None = None) -> dict:
    """
    Create an effect instance from a preset config entry.

    Returns dict with:
        instance — the Pedalboard plugin object
        automation — dict of parameter name → envelope
    """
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
        _apply_plugin_params(instance, registry, path, params)
        return {"instance": instance, "automation": automation}

    # Direct path
    if "path" in config:
        if registry is None:
            registry = VSTRegistry.load_or_empty()
        instance = load_plugin(config["path"])
        _apply_plugin_params(instance, registry, config["path"], params)
        return {"instance": instance, "automation": automation}

    raise ValueError(f"Effect config must have 'type', 'plugin', or 'path': {config}")


def instantiate_effects(configs: list[dict], registry: VSTRegistry | None = None) -> list[dict]:
    """Instantiate all effects from a preset's effects array."""
    return [instantiate_effect(c, registry) for c in configs]
