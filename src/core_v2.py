"""V2 audio processing engine — region-based with chaining."""

import numpy as np
import soundfile as sf
from pathlib import Path

from curves import is_v2_envelope, envelope_v2_to_v1
from effects import instantiate_effect
from vst_registry import VSTRegistry

DEFAULT_CHUNK_SAMPLES = 512


def resolve_input_range(
    input_range: dict, total_samples: int, sample_rate: float
) -> tuple[int, int]:
    """Convert input_range to sample indices.

    Handles negative seconds (from end of file).
    Accepts any two of: start_seconds, end_seconds, duration.

    Args:
        input_range: { start_seconds, end_seconds } or { start_seconds, duration } or { end_seconds, duration }
        total_samples: Total samples in source audio
        sample_rate: Hz

    Returns:
        (start_sample, end_sample) tuple
    """
    duration_sec = total_samples / sample_rate

    # Resolve the three possible formats
    if "start_seconds" in input_range and "end_seconds" in input_range:
        start_sec = input_range["start_seconds"]
        end_sec = input_range["end_seconds"]
    elif "start_seconds" in input_range and "duration" in input_range:
        start_sec = input_range["start_seconds"]
        end_sec = start_sec + input_range["duration"]
    elif "end_seconds" in input_range and "duration" in input_range:
        end_sec = input_range["end_seconds"]
        start_sec = end_sec - input_range["duration"]
    else:
        raise ValueError("input_range must have two of: start_seconds, end_seconds, duration")

    # Convert negative to positive (negative = from end)
    if start_sec < 0:
        start_sec = duration_sec + start_sec
    if end_sec <= 0:
        end_sec = duration_sec + end_sec

    start_sample = int(start_sec * sample_rate)
    end_sample = int(end_sec * sample_rate)

    # Clamp to valid range
    start_sample = max(0, min(start_sample, total_samples))
    end_sample = max(0, min(end_sample, total_samples))

    return start_sample, end_sample


def process_effects_with_automation(
    audio: np.ndarray,
    sample_rate: float,
    effects: list[dict],
    registry: VSTRegistry | None = None,
    chunk_samples: int = DEFAULT_CHUNK_SAMPLES,
) -> np.ndarray:
    """Process audio through effects chain with per-chunk automation.

    Args:
        audio: (channels, samples) float array
        sample_rate: Hz
        effects: list of effect configs from preset
        registry: VST registry for plugin resolution
        chunk_samples: automation update interval

    Returns:
        Processed audio
    """
    if not effects:
        return audio.copy()

    # Instantiate effects and convert v2 automation to v1 format
    effect_instances = []
    for effect_config in effects:
        instance_dict = instantiate_effect(effect_config, registry)

        # Convert v2 automation to v1 format
        automation = {}
        for param, env in instance_dict.get("automation", {}).items():
            if is_v2_envelope(env):
                automation[param] = envelope_v2_to_v1(env)
            else:
                automation[param] = env

        effect_instances.append({
            "instance": instance_dict["instance"],
            "automation": automation,
        })

    # Reuse existing automation processing from core.py
    from core import process_with_automation
    return process_with_automation(audio, sample_rate, effect_instances, chunk_samples)


def process_region(
    region: dict,
    source_audio: np.ndarray,
    sample_rate: float,
    region_cache: dict[str, np.ndarray],
    registry: VSTRegistry | None = None,
) -> np.ndarray:
    """Process a single region.

    Args:
        region: Region config dict
        source_audio: Original file audio (channels, samples)
        sample_rate: Hz
        region_cache: Dict of region_id -> processed audio
        registry: VST registry

    Returns:
        Processed audio for this region
    """
    total_samples = source_audio.shape[1]
    region_id = region["id"]

    # Resolve input: either input_range or reference to another region
    if "input_range" in region:
        start, end = resolve_input_range(region["input_range"], total_samples, sample_rate)
        audio = source_audio[:, start:end].copy()
    elif "input" in region:
        ref_id = region["input"]
        if ref_id not in region_cache:
            raise ValueError(f"Region '{region_id}' references unknown region '{ref_id}'")
        audio = region_cache[ref_id].copy()
    else:
        raise ValueError(f"Region '{region_id}' has neither input_range nor input")

    # Handle capture_seconds: add silence to capture reverb/delay tails
    capture_seconds = region.get("capture_seconds", 0)
    if capture_seconds > 0:
        capture_samples = int(capture_seconds * sample_rate)
        silence = np.zeros((audio.shape[0], capture_samples))
        audio = np.concatenate([audio, silence], axis=1)

    # Reverse BEFORE effects so author's fade-in/out intent is preserved
    if region.get("reverse", False):
        audio = np.ascontiguousarray(np.flip(audio, axis=1))

    # Process effects (after reverse, so automation works on final orientation)
    effects = region.get("effects", [])
    if effects:
        audio = process_effects_with_automation(audio, sample_rate, effects, registry)

    # Trim start/end if specified (useful for cutting off reverb attack phases)
    trim_start = region.get("trim_start_seconds", 0)
    if trim_start > 0:
        trim_samples = int(trim_start * sample_rate)
        if trim_samples < audio.shape[1]:
            audio = audio[:, trim_samples:]

    trim_end = region.get("trim_end_seconds", 0)
    if trim_end > 0:
        trim_samples = int(trim_end * sample_rate)
        if trim_samples < audio.shape[1]:
            audio = audio[:, :-trim_samples]

    return audio


def apply_placement(
    base_audio: np.ndarray,
    region_audio: np.ndarray,
    placement,
    sample_rate: float,
    input_range: dict | None = None,
    total_samples: int | None = None,
) -> np.ndarray:
    """Apply region audio to base audio at specified placement.

    Args:
        base_audio: Current accumulated audio
        region_audio: Region output to place
        placement: "start", "end", "replace", or time in seconds
        sample_rate: Hz
        input_range: Original input_range (needed for "replace" mode)
        total_samples: Total samples in original source (needed for "replace")

    Returns:
        Combined audio
    """
    if placement == "start":
        return np.concatenate([region_audio, base_audio], axis=1)
    elif placement == "end":
        return np.concatenate([base_audio, region_audio], axis=1)
    elif placement == "replace":
        # Replace the original input_range section with processed audio
        if input_range is None or total_samples is None:
            raise ValueError("'replace' placement requires input_range")
        start, end = resolve_input_range(input_range, total_samples, sample_rate)
        before = base_audio[:, :start]
        after = base_audio[:, end:]
        return np.concatenate([before, region_audio, after], axis=1)
    elif isinstance(placement, (int, float)):
        # Insert at specific time
        insert_sample = int(placement * sample_rate)
        insert_sample = max(0, min(insert_sample, base_audio.shape[1]))

        before = base_audio[:, :insert_sample]
        after = base_audio[:, insert_sample:]
        return np.concatenate([before, region_audio, after], axis=1)
    else:
        raise ValueError(f"Invalid placement: {placement}")


def process_preset_v2(
    audio: np.ndarray,
    sample_rate: float,
    preset: dict,
    registry: VSTRegistry | None = None,
) -> np.ndarray:
    """Process audio with a v2 preset.

    Args:
        audio: Source audio (channels, samples)
        sample_rate: Hz
        preset: V2 preset dict with regions array
        registry: VST registry

    Returns:
        Processed audio
    """
    regions = preset.get("regions", [])
    if not regions:
        return audio.copy()

    # Process regions in order, building cache
    region_cache: dict[str, np.ndarray] = {}
    output_audio = audio.copy()
    total_samples = audio.shape[1]

    for region in regions:
        region_id = region["id"]

        # Process this region
        processed = process_region(region, audio, sample_rate, region_cache, registry)
        region_cache[region_id] = processed

        # Apply placement if specified
        if "placement" in region:
            output_audio = apply_placement(
                output_audio,
                processed,
                region["placement"],
                sample_rate,
                input_range=region.get("input_range"),
                total_samples=total_samples,
            )

    return output_audio


def apply_transition_v2(
    input_path: str | Path,
    output_path: str | Path,
    presets: list[str | dict],
    registry: VSTRegistry | None = None,
) -> Path:
    """Apply one or more v2 presets to an audio file.

    Args:
        input_path: Input WAV file
        output_path: Output WAV file
        presets: List of preset names/paths/dicts to apply in order
        registry: VST registry

    Returns:
        Path to output file
    """
    from presets import load_preset

    input_path = Path(input_path)
    output_path = Path(output_path)

    # Lazy load registry
    if registry is None:
        registry = VSTRegistry.load_or_empty()

    # Load audio
    audio, sr = sf.read(str(input_path), always_2d=True)
    audio = audio.T  # -> (channels, samples)

    print(f"Loaded {input_path.name}: {audio.shape[0]}ch, {sr}Hz, {audio.shape[1]/sr:.1f}s")

    # Apply each preset in order
    for preset_ref in presets:
        if isinstance(preset_ref, str):
            preset = load_preset(preset_ref)
        else:
            preset = preset_ref

        print(f"Applying preset: {preset.get('name', '?')}")
        audio = process_preset_v2(audio, sr, preset, registry)

    # Write output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio.T, sr)
    print(f"Written {output_path.name}: {audio.shape[1]/sr:.1f}s")

    return output_path
