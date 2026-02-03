"""Main audio processing engine — applies transition presets to audio files."""

import numpy as np
import soundfile as sf
from pathlib import Path
from pedalboard import Pedalboard

from curves import generate_envelope, interpolate_single
from effects import instantiate_effects
from presets import load_preset as _load_preset
from vst_registry import VSTRegistry

DEFAULT_CHUNK_SAMPLES = 512


def process_with_automation(
    audio: np.ndarray,
    sample_rate: float,
    effects: list[dict],
    chunk_samples: int = DEFAULT_CHUNK_SAMPLES,
) -> np.ndarray:
    """
    Process audio through an effects chain with per-chunk parameter automation.

    Args:
        audio: (channels, samples) float array
        sample_rate: Hz
        effects: list of {"instance": Plugin, "automation": {param: envelope}}
        chunk_samples: automation update interval in samples
    """
    if not effects:
        return audio.copy()

    num_samples = audio.shape[1]
    if num_samples == 0:
        return audio.copy()

    chunk_samples = max(64, min(4096, chunk_samples))
    instances = [e["instance"] for e in effects]

    # Try Pedalboard first, fall back to direct processing if it fails
    try:
        board = Pedalboard(instances)
        use_board = True
    except ValueError:
        # Some VST plugins fail Pedalboard's instrument check incorrectly
        board = None
        use_board = False

    num_chunks = (num_samples + chunk_samples - 1) // chunk_samples
    output_chunks = []

    for i in range(num_chunks):
        t = i / max(num_chunks - 1, 1)

        # Update automated parameters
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
            # Process through each effect directly
            processed = chunk
            for inst in instances:
                processed = inst(processed, sample_rate, reset=False)
        output_chunks.append(processed)

    return np.concatenate(output_chunks, axis=1)


def process_region(
    audio: np.ndarray,
    sample_rate: float,
    preset: dict,
    registry: VSTRegistry | None = None,
    chunk_override: int | None = None,
) -> np.ndarray:
    """
    Process a region (head or tail slice) with a preset.

    Args:
        audio: Region audio (channels, samples)
        sample_rate: Hz
        preset: Preset config dict
        registry: Optional VST registry
        chunk_override: Override chunk size from CLI
    """
    processing = preset.get("processing", {})
    mode = processing.get("mode", "forward")
    chunk_samples = chunk_override or processing.get("chunk_samples", DEFAULT_CHUNK_SAMPLES)

    effects = instantiate_effects(preset.get("effects", []), registry)

    # Pad silence so effects have room to build/decay
    pad_seconds = processing.get("pad_seconds", 0.0)
    pad_samples = int(pad_seconds * sample_rate)
    region = preset.get("region", "tail")
    if pad_samples > 0:
        silence = np.zeros((audio.shape[0], pad_samples))
        if mode == "reverse_process_reverse":
            # Prepend: swell builds before audio starts
            audio = np.concatenate([silence, audio], axis=1)
        else:
            # Append: reverb/delay tail decays after audio ends
            audio = np.concatenate([audio, silence], axis=1)

    # Process based on mode
    if mode == "forward":
        processed = process_with_automation(audio, sample_rate, effects, chunk_samples)

    elif mode == "reverse_process_reverse":
        reversed_audio = np.ascontiguousarray(np.flip(audio, axis=1))
        processed_reversed = process_with_automation(reversed_audio, sample_rate, effects, chunk_samples)
        processed = np.ascontiguousarray(np.flip(processed_reversed, axis=1))

    elif mode == "parallel_blend":
        blend = processing.get("blend", 0.5)
        wet = process_with_automation(audio, sample_rate, effects, chunk_samples)
        processed = audio * (1 - blend) + wet * blend

    else:
        raise ValueError(f"Unknown processing mode: {mode}")

    # Guard: match processed length to input (which includes pad_seconds)
    # Pedalboard effects may produce slightly more or fewer samples than input
    expected_samples = audio.shape[1]
    if processed.shape[1] > expected_samples:
        processed = processed[:, :expected_samples]
    elif processed.shape[1] < expected_samples:
        shortfall = np.zeros((audio.shape[0], expected_samples - processed.shape[1]))
        processed = np.concatenate([processed, shortfall], axis=1)

    master = preset.get("master", {})

    # Apply master dry/wet envelope
    if "dry_wet" in master:
        dry_wet = generate_envelope(master["dry_wet"], expected_samples)
        processed = audio * (1 - dry_wet) + processed * dry_wet

    # Apply master volume envelope
    if "volume" in master:
        volume = generate_envelope(master["volume"], expected_samples)
        processed = processed * volume

    return processed


def apply_transition(
    input_path: str | Path,
    output_path: str | Path,
    preset: str | dict | None = None,
    head: str | dict | None = None,
    tail: str | dict | None = None,
    duration: float | None = None,
    head_duration: float | None = None,
    tail_duration: float | None = None,
    chunk_override: int | None = None,
    registry: VSTRegistry | None = None,
) -> Path:
    """
    Apply transition(s) to an audio file.

    Args:
        input_path: Input WAV file
        output_path: Output WAV file
        preset: Single preset name/path/dict (uses its region setting)
        head: Head transition preset
        tail: Tail transition preset
        duration: Override duration for all transitions (seconds)
        head_duration: Override head duration
        tail_duration: Override tail duration
        chunk_override: Override chunk size (samples)
        registry: VST registry (loaded lazily if None)
    """
    input_path = Path(input_path)
    output_path = Path(output_path)

    # Lazy load registry
    if registry is None:
        registry = VSTRegistry.load_or_empty()

    # Resolve presets
    head_preset = None
    tail_preset = None

    if preset:
        p = _load_preset(preset) if isinstance(preset, str) else preset
        region = p.get("region", "tail")
        if region == "head":
            head_preset = p
        else:
            tail_preset = p

    if head:
        head_preset = _load_preset(head) if isinstance(head, str) else head
    if tail:
        tail_preset = _load_preset(tail) if isinstance(tail, str) else tail

    # Load audio
    audio, sr = sf.read(str(input_path), always_2d=True)
    audio = audio.T  # → (channels, samples)
    total_samples = audio.shape[1]
    duration_sec = total_samples / sr
    print(f"Loaded {input_path.name}: {audio.shape[0]}ch, {sr}Hz, {duration_sec:.1f}s")

    # Process head
    if head_preset:
        dur = head_duration or duration or head_preset.get("duration", {}).get("default_seconds", 5)
        head_samples = min(int(dur * sr), total_samples)
        print(f"Applying head transition: {head_preset.get('name', '?')} ({dur}s, {head_samples} samples)")

        head_audio = audio[:, :head_samples]
        processed_head = process_region(head_audio, sr, head_preset, registry, chunk_override)
        audio = np.concatenate([processed_head, audio[:, head_samples:]], axis=1)

    # Process tail
    if tail_preset:
        dur = tail_duration or duration or tail_preset.get("duration", {}).get("default_seconds", 5)
        tail_samples = min(int(dur * sr), total_samples)
        print(f"Applying tail transition: {tail_preset.get('name', '?')} ({dur}s, {tail_samples} samples)")

        tail_audio = audio[:, -tail_samples:]
        processed_tail = process_region(tail_audio, sr, tail_preset, registry, chunk_override)
        audio = np.concatenate([audio[:, :-tail_samples], processed_tail], axis=1)

    # Write
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), audio.T, sr)
    print(f"Written {output_path.name}: {audio.shape[1] / sr:.1f}s")

    return output_path
