"""Audio processing engine — mode-based with per-chunk automation."""

import numpy as np
import soundfile as sf
from pathlib import Path

from curves import normalize_envelope, interpolate_single, generate_envelope
from effects import instantiate_effect
from vst_registry import VSTRegistry
from wav_metadata import copy_metadata

DEFAULT_CHUNK_SAMPLES = 512
DEFAULT_CROSSFADE_MS = 20


def process_with_automation(
    audio: np.ndarray,
    sample_rate: float,
    effects: list[dict],
    chunk_samples: int = DEFAULT_CHUNK_SAMPLES,
) -> np.ndarray:
    """Process audio through an effects chain with per-chunk parameter automation.

    Args:
        audio: (channels, samples) float array
        sample_rate: Hz
        effects: list of {"instance": Plugin, "automation": {param: envelope}}
        chunk_samples: automation update interval in samples
    """
    if not effects:
        return audio.copy()

    from pedalboard import Pedalboard

    num_samples = audio.shape[1]
    if num_samples == 0:
        return audio.copy()

    chunk_samples = max(64, min(4096, chunk_samples))
    instances = [e["instance"] for e in effects]

    try:
        board = Pedalboard(instances)
        use_board = True
    except ValueError:
        board = None
        use_board = False

    num_chunks = (num_samples + chunk_samples - 1) // chunk_samples
    output_chunks = []

    for i in range(num_chunks):
        t = i / max(num_chunks - 1, 1)

        for effect in effects:
            for param_name, envelope in effect.get("automation", {}).items():
                value = interpolate_single(envelope, t)
                setattr(effect["instance"], param_name, value)

        start = i * chunk_samples
        end = min(start + chunk_samples, num_samples)
        chunk = audio[:, start:end]

        if use_board:
            processed = board(chunk, sample_rate, reset=False)
        else:
            processed = chunk
            for inst in instances:
                processed = inst(processed, sample_rate, reset=False)
        output_chunks.append(processed)

    return np.concatenate(output_chunks, axis=1)


def process_effects_with_automation(
    audio: np.ndarray,
    sample_rate: float,
    effects: list[dict],
    registry: VSTRegistry | None = None,
    chunk_samples: int = DEFAULT_CHUNK_SAMPLES,
) -> np.ndarray:
    """Process audio through effects chain, normalizing envelopes first."""
    if not effects:
        return audio.copy()

    effect_instances = []
    for effect_config in effects:
        instance_dict = instantiate_effect(effect_config, registry)

        automation = {}
        for param, env in instance_dict.get("automation", {}).items():
            automation[param] = normalize_envelope(env)

        effect_instances.append({
            "instance": instance_dict["instance"],
            "automation": automation,
        })

    return process_with_automation(audio, sample_rate, effect_instances, chunk_samples)


def apply_fade(
    audio: np.ndarray,
    sample_rate: float,
    fade: dict | None,
    scope: str = "full",
    source_samples: int = 0,
) -> np.ndarray:
    """Apply a volume fade envelope to audio.

    Args:
        audio: (channels, samples)
        sample_rate: Hz
        fade: envelope dict with from/to in dB, or None
        scope: "full" = entire section, "tail_only" = after source_samples
        source_samples: number of source samples (for tail_only scope)
    """
    if fade is None:
        return audio

    if scope == "tail_only" and source_samples > 0:
        tail = audio[:, source_samples:]
        if tail.shape[1] == 0:
            return audio
        envelope_db = generate_envelope(fade, tail.shape[1])
        gain_linear = 10 ** (envelope_db / 20.0)
        tail = tail * gain_linear[np.newaxis, :]
        return np.concatenate([audio[:, :source_samples], tail], axis=1)

    envelope_db = generate_envelope(fade, audio.shape[1])
    gain_linear = 10 ** (envelope_db / 20.0)
    return audio * gain_linear[np.newaxis, :]


def crossfade(a: np.ndarray, b: np.ndarray, crossfade_samples: int) -> np.ndarray:
    """Crossfade between end of a and start of b.

    Returns concatenated audio with crossfade applied at the junction.
    """
    if crossfade_samples <= 0 or a.shape[1] == 0 or b.shape[1] == 0:
        return np.concatenate([a, b], axis=1)

    xf = min(crossfade_samples, a.shape[1], b.shape[1])
    fade_out = np.linspace(1.0, 0.0, xf)[np.newaxis, :]
    fade_in = np.linspace(0.0, 1.0, xf)[np.newaxis, :]

    result_a = a[:, :-xf]
    overlap = a[:, -xf:] * fade_out + b[:, :xf] * fade_in
    result_b = b[:, xf:]
    return np.concatenate([result_a, overlap, result_b], axis=1)


def process_preset(
    audio: np.ndarray,
    original: np.ndarray,
    sample_rate: float,
    preset: dict,
    registry: VSTRegistry | None = None,
    head_offset: int = 0,
) -> tuple[np.ndarray, int]:
    """Process audio with a single preset.

    Args:
        audio: Current evolving audio (channels, samples)
        original: Original audio for reference positions
        sample_rate: Hz
        preset: Preset dict (v3 format)
        registry: VST registry
        head_offset: Samples prepended by previous swell presets

    Returns:
        (processed_audio, new_head_offset)
    """
    target = preset["target"]
    duration = preset["duration"]
    mode = preset.get("mode", "effect")
    dur_samples = min(int(duration * sample_rate), original.shape[1])
    xf_ms = preset.get("crossfade_ms", DEFAULT_CROSSFADE_MS)
    xf_samples = int(xf_ms / 1000.0 * sample_rate)

    # Extract section from evolving audio at original position
    if target == "head":
        start = head_offset
        end = start + dur_samples
        section = audio[:, start:end].copy()
    else:  # tail
        section = audio[:, -dur_samples:].copy()

    # Append capture silence for swell/decay
    capture = preset.get("capture_seconds", 0)
    if capture > 0:
        capture_samples = int(capture * sample_rate)
        silence = np.zeros((section.shape[0], capture_samples))
        section = np.concatenate([section, silence], axis=1)

    # Process effects
    effects = preset.get("effects", [])
    if effects:
        section = process_effects_with_automation(section, sample_rate, effects, registry)

    # Mode-specific pipeline
    if mode == "effect":
        section = apply_fade(section, sample_rate, preset.get("fade"))
        # Replace target section in-place with crossfade at boundaries
        if target == "head":
            before = audio[:, :head_offset]
            after = audio[:, head_offset + dur_samples:]
            # Crossfade at entry boundary
            mid = crossfade(before, section, xf_samples) if before.shape[1] > 0 else section
            # Crossfade at exit boundary
            audio = crossfade(mid, after, xf_samples) if after.shape[1] > 0 else mid
        else:
            before = audio[:, :-dur_samples]
            # Crossfade at entry boundary
            audio = crossfade(before, section, xf_samples) if before.shape[1] > 0 else section
        return audio, head_offset

    elif mode == "swell":
        # Reverse the processed result
        section = np.ascontiguousarray(np.flip(section, axis=1))
        # Trim source audio from end (it's reversed, so source is at the end)
        section = section[:, :section.shape[1] - dur_samples]
        # Apply fade (shapes the swell volume)
        section = apply_fade(section, sample_rate, preset.get("fade"))
        # Insert before target with crossfade
        if target == "head":
            insert_at = head_offset
            before = audio[:, :insert_at]
            after = audio[:, insert_at:]
            audio = np.concatenate([before, crossfade(section, after, xf_samples)], axis=1)
            new_offset = head_offset + section.shape[1]
        else:
            insert_at = audio.shape[1] - dur_samples
            before = audio[:, :insert_at]
            after = audio[:, insert_at:]
            audio = np.concatenate([before, crossfade(section, after, xf_samples)], axis=1)
            new_offset = head_offset
        return audio, new_offset

    elif mode == "decay":
        source_samples = dur_samples
        # Apply fade to tail portion only (capture section, not source)
        section = apply_fade(section, sample_rate, preset.get("fade"), "tail_only", source_samples)
        # Replace target section with expanded result (source + tail)
        if target == "tail":
            before = audio[:, :-dur_samples]
            audio = crossfade(before, section, xf_samples)
        else:
            after = audio[:, head_offset + dur_samples:]
            before = audio[:, :head_offset]
            audio = np.concatenate([before, crossfade(section, after, xf_samples)], axis=1)
        return audio, head_offset

    raise ValueError(f"Unknown mode: {mode}")


def apply_transition(
    input_path: str | Path,
    output_path: str | Path,
    presets: list[str | dict],
    registry: VSTRegistry | None = None,
) -> Path:
    """Apply one or more presets to an audio file.

    Args:
        input_path: Input WAV file
        output_path: Output WAV file
        presets: List of preset names/paths/dicts to apply in order
        registry: VST registry
    """
    from presets import load_preset

    input_path = Path(input_path)
    output_path = Path(output_path)

    if registry is None:
        registry = VSTRegistry.load_or_empty()

    audio, sr = sf.read(str(input_path), always_2d=True)
    audio = audio.T  # -> (channels, samples)

    print(f"Loaded {input_path.name}: {audio.shape[0]}ch, {sr}Hz, {audio.shape[1]/sr:.1f}s")

    original = audio.copy()
    head_offset = 0

    for preset_ref in presets:
        if isinstance(preset_ref, str):
            preset = load_preset(preset_ref)
        else:
            preset = preset_ref

        print(f"Applying preset: {preset.get('name', '?')}")
        audio, head_offset = process_preset(audio, original, sr, preset, registry, head_offset)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio.T, sr)
    copy_metadata(input_path, output_path)

    print(f"Written {output_path.name}: {audio.shape[1]/sr:.1f}s")

    return output_path
