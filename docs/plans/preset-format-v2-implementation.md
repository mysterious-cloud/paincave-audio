# Preset Format V2 Implementation Plan

**Branch:** `feature/preset-format-v2`
**Created:** 2026-02-03
**Status:** Ready for implementation

## Overview

Migrate from v1 preset format (region-based with processing modes) to v2 format (region-chaining with explicit effects). The v2 format is more composable, clearer, and supports complex audio routing.

## Key Changes

| Component | Current (V1) | New (V2) |
|-----------|--------------|----------|
| Region definition | `"region": "head/tail"` | `regions[]` with `input_range` |
| Time reference | Implicit head=start, tail=end | Explicit seconds (negative=from end) |
| Reverse reverb | `processing.mode: "reverse_reverb_swell"` | Region chaining with `capture_seconds` + `reverse` |
| Master volume | `master.volume` envelope | `Gain` effect with automation |
| Automation naming | `start`/`end` | `from`/`to` |
| Automation timing | `delay`/`duration` | `start_percent`/`end_percent` |
| Effect registry | `vst-registry.json` (VSTs only) | `effects-registry.json` (all effects) |

## Test Presets (4 total)

For initial debugging, only create these 4 presets:

1. **shimmer_emerge** — Head swell (tests capture + reverse + placement)
2. **shimmer_wash** — Tail trail (tests negative time + capture + append)
3. **phaser_head** — Head effect (tests automation, no capture)
4. **phaser_tail** — Tail effect (tests negative time + automation)

---

## Tasks

### Task 1: Create feature branch

**File:** N/A (git)

```bash
git checkout -b feature/preset-format-v2
```

---

### Task 2: Create v2 schema

**File:** `presets/schema-v2.json`

Create new schema file for v2 format. Keep v1 schema for reference during migration.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Preset V2",
  "type": "object",
  "required": ["name", "regions"],
  "properties": {
    "name": { "type": "string" },
    "description": { "type": "string" },
    "regions": {
      "type": "array",
      "minItems": 1,
      "items": { "$ref": "#/$defs/region" }
    }
  },
  "$defs": {
    "region": {
      "type": "object",
      "required": ["id"],
      "properties": {
        "id": { "type": "string" },
        "input_range": { "$ref": "#/$defs/input_range" },
        "input": { "type": "string" },
        "capture_seconds": { "type": "number", "minimum": 0 },
        "reverse": { "type": "boolean" },
        "placement": { "$ref": "#/$defs/placement" },
        "effects": {
          "type": "array",
          "items": { "$ref": "#/$defs/effect" }
        }
      }
    },
    "input_range": {
      "type": "object",
      "required": ["start_seconds", "end_seconds"],
      "properties": {
        "start_seconds": { "type": "number" },
        "end_seconds": { "type": "number" }
      }
    },
    "placement": {
      "oneOf": [
        { "type": "string", "enum": ["start", "end"] },
        { "type": "number" }
      ]
    },
    "effect": {
      "type": "object",
      "properties": {
        "type": { "type": "string" },
        "plugin": { "type": "string" },
        "params": { "type": "object" },
        "automation": { "$ref": "#/$defs/automation" }
      }
    },
    "automation": {
      "type": "object",
      "additionalProperties": { "$ref": "#/$defs/envelope" }
    },
    "envelope": {
      "type": "object",
      "required": ["from", "to"],
      "properties": {
        "from": { "type": "number" },
        "to": { "type": "number" },
        "curve": {
          "type": "string",
          "enum": ["linear", "exponential", "logarithmic", "s_curve", "ease_in", "ease_out", "ease_in_out", "step"],
          "default": "linear"
        },
        "start_percent": { "type": "number", "minimum": 0, "maximum": 1, "default": 0 },
        "end_percent": { "type": "number", "minimum": 0, "maximum": 1, "default": 1 }
      }
    }
  }
}
```

---

### Task 3: Create effects registry

**File:** `effects-registry.json`

Document all built-in effects and their parameters. VST plugins can be added separately.

```json
{
  "version": "1.0",
  "effects": {
    "Gain": {
      "type": "builtin",
      "description": "Volume control",
      "params": {
        "gain_db": {
          "type": "float",
          "range": [-60, 24],
          "default": 0,
          "automatable": true,
          "description": "Gain in decibels"
        }
      }
    },
    "LowpassFilter": {
      "type": "builtin",
      "description": "Removes frequencies above cutoff",
      "params": {
        "cutoff_frequency_hz": {
          "type": "float",
          "range": [20, 20000],
          "default": 20000,
          "automatable": true,
          "description": "Cutoff frequency in Hz"
        }
      }
    },
    "HighpassFilter": {
      "type": "builtin",
      "description": "Removes frequencies below cutoff",
      "params": {
        "cutoff_frequency_hz": {
          "type": "float",
          "range": [20, 20000],
          "default": 20,
          "automatable": true,
          "description": "Cutoff frequency in Hz"
        }
      }
    },
    "Reverb": {
      "type": "builtin",
      "description": "Algorithmic reverb",
      "params": {
        "room_size": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": false,
          "description": "Size of virtual room"
        },
        "damping": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": false,
          "description": "High frequency damping"
        },
        "wet_level": {
          "type": "float",
          "range": [0, 1],
          "default": 0.33,
          "automatable": true,
          "description": "Wet signal level"
        },
        "dry_level": {
          "type": "float",
          "range": [0, 1],
          "default": 0.4,
          "automatable": true,
          "description": "Dry signal level"
        }
      }
    },
    "Delay": {
      "type": "builtin",
      "description": "Simple delay effect",
      "params": {
        "delay_seconds": {
          "type": "float",
          "range": [0, 5],
          "default": 0.5,
          "automatable": true,
          "description": "Delay time in seconds"
        },
        "feedback": {
          "type": "float",
          "range": [0, 1],
          "default": 0,
          "automatable": true,
          "description": "Feedback amount"
        },
        "mix": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": true,
          "description": "Dry/wet mix"
        }
      }
    },
    "Phaser": {
      "type": "builtin",
      "description": "Phase shifting effect",
      "params": {
        "rate_hz": {
          "type": "float",
          "range": [0.01, 10],
          "default": 1,
          "automatable": true,
          "description": "LFO rate in Hz"
        },
        "depth": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": true,
          "description": "Effect depth"
        },
        "feedback": {
          "type": "float",
          "range": [0, 1],
          "default": 0,
          "automatable": true,
          "description": "Feedback amount"
        },
        "mix": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": true,
          "description": "Dry/wet mix"
        }
      }
    },
    "Chorus": {
      "type": "builtin",
      "description": "Chorus modulation effect",
      "params": {
        "rate_hz": {
          "type": "float",
          "range": [0.01, 10],
          "default": 1,
          "automatable": true,
          "description": "LFO rate in Hz"
        },
        "depth": {
          "type": "float",
          "range": [0, 1],
          "default": 0.25,
          "automatable": true,
          "description": "Effect depth"
        },
        "feedback": {
          "type": "float",
          "range": [0, 1],
          "default": 0,
          "automatable": true,
          "description": "Feedback amount"
        },
        "mix": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": true,
          "description": "Dry/wet mix"
        }
      }
    },
    "PitchShift": {
      "type": "builtin",
      "description": "Pitch shifting",
      "params": {
        "semitones": {
          "type": "float",
          "range": [-24, 24],
          "default": 0,
          "automatable": true,
          "description": "Pitch shift in semitones"
        }
      }
    },
    "Distortion": {
      "type": "builtin",
      "description": "Distortion effect",
      "params": {
        "drive_db": {
          "type": "float",
          "range": [0, 60],
          "default": 25,
          "automatable": true,
          "description": "Drive amount in dB"
        }
      }
    },
    "Bitcrush": {
      "type": "builtin",
      "description": "Bit depth reduction",
      "params": {
        "bit_depth": {
          "type": "float",
          "range": [1, 32],
          "default": 8,
          "automatable": true,
          "description": "Output bit depth"
        }
      }
    },
    "Compressor": {
      "type": "builtin",
      "description": "Dynamic range compression",
      "params": {
        "threshold_db": {
          "type": "float",
          "range": [-60, 0],
          "default": -20,
          "automatable": false,
          "description": "Threshold in dB"
        },
        "ratio": {
          "type": "float",
          "range": [1, 20],
          "default": 4,
          "automatable": false,
          "description": "Compression ratio"
        },
        "attack_ms": {
          "type": "float",
          "range": [0.1, 100],
          "default": 10,
          "automatable": false,
          "description": "Attack time in ms"
        },
        "release_ms": {
          "type": "float",
          "range": [10, 1000],
          "default": 100,
          "automatable": false,
          "description": "Release time in ms"
        }
      }
    },
    "Limiter": {
      "type": "builtin",
      "description": "Brickwall limiter",
      "params": {
        "threshold_db": {
          "type": "float",
          "range": [-60, 0],
          "default": -1,
          "automatable": false,
          "description": "Threshold in dB"
        },
        "release_ms": {
          "type": "float",
          "range": [10, 1000],
          "default": 100,
          "automatable": false,
          "description": "Release time in ms"
        }
      }
    }
  }
}
```

**Note:** VST plugins will be merged from `vst-registry.json` at runtime, or we migrate VST data into this file.

---

### Task 4: Update curves.py for v2 envelope format

**File:** `src/curves.py`

Add support for new envelope format while keeping backward compatibility.

**Add new function `envelope_v2_to_v1()`:**

```python
def envelope_v2_to_v1(envelope: dict) -> dict:
    """Convert v2 envelope format to v1 for processing.

    V2: { from, to, curve, start_percent, end_percent }
    V1: { start, end, curve, delay, duration }
    """
    start_percent = envelope.get("start_percent", 0)
    end_percent = envelope.get("end_percent", 1.0)

    return {
        "start": envelope["from"],
        "end": envelope["to"],
        "curve": envelope.get("curve", "linear"),
        "delay": start_percent,
        "duration": end_percent - start_percent,
    }
```

**Add new function `is_v2_envelope()`:**

```python
def is_v2_envelope(envelope: dict) -> bool:
    """Check if envelope uses v2 format (from/to) vs v1 (start/end)."""
    return "from" in envelope and "to" in envelope
```

**Update `generate_envelope()` to handle both formats:**

```python
def generate_envelope(envelope: dict, num_samples: int) -> np.ndarray:
    """Generate envelope array. Handles both v1 and v2 formats."""
    if is_v2_envelope(envelope):
        envelope = envelope_v2_to_v1(envelope)

    # ... rest of existing implementation
```

**Update `interpolate_single()` similarly.**

---

### Task 5: Create v2 core processor

**File:** `src/core_v2.py`

New processing engine for v2 format. Keep `core.py` for v1 backward compatibility.

```python
"""V2 audio processing engine — region-based with chaining."""

import numpy as np
import soundfile as sf
from pathlib import Path

from curves import generate_envelope, is_v2_envelope, envelope_v2_to_v1
from effects import instantiate_effect
from vst_registry import VSTRegistry

DEFAULT_CHUNK_SAMPLES = 512


def resolve_input_range(input_range: dict, total_samples: int, sample_rate: float) -> tuple[int, int]:
    """Convert input_range to sample indices.

    Handles negative seconds (from end of file).
    """
    start_sec = input_range["start_seconds"]
    end_sec = input_range["end_seconds"]

    duration_sec = total_samples / sample_rate

    # Convert negative to positive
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

    # Instantiate effects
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

    # Process with automation (reuse existing logic)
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

    # Resolve input: either input_range or reference to another region
    if "input_range" in region:
        start, end = resolve_input_range(region["input_range"], total_samples, sample_rate)
        audio = source_audio[:, start:end].copy()
    elif "input" in region:
        ref_id = region["input"]
        if ref_id not in region_cache:
            raise ValueError(f"Region '{region['id']}' references unknown region '{ref_id}'")
        audio = region_cache[ref_id].copy()
    else:
        raise ValueError(f"Region '{region['id']}' has neither input_range nor input")

    # Apply effects
    effects = region.get("effects", [])
    if effects:
        audio = process_effects_with_automation(audio, sample_rate, effects, registry)

    # Capture seconds: pad with silence to capture effect tail
    capture_seconds = region.get("capture_seconds", 0)
    if capture_seconds > 0:
        capture_samples = int(capture_seconds * sample_rate)
        silence = np.zeros((audio.shape[0], capture_samples))
        audio_with_tail = np.concatenate([audio, silence], axis=1)

        # Re-process to capture the tail
        if effects:
            audio = process_effects_with_automation(audio_with_tail, sample_rate, effects, registry)
        else:
            audio = audio_with_tail

    # Reverse if specified
    if region.get("reverse", False):
        audio = np.ascontiguousarray(np.flip(audio, axis=1))

    return audio


def apply_placement(
    base_audio: np.ndarray,
    region_audio: np.ndarray,
    placement,
    sample_rate: float,
) -> np.ndarray:
    """Apply region audio to base audio at specified placement.

    Args:
        base_audio: Current accumulated audio
        region_audio: Region output to place
        placement: "start", "end", or time in seconds
        sample_rate: Hz

    Returns:
        Combined audio
    """
    if placement == "start":
        return np.concatenate([region_audio, base_audio], axis=1)
    elif placement == "end":
        return np.concatenate([base_audio, region_audio], axis=1)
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

    for region in regions:
        region_id = region["id"]

        # Process this region
        processed = process_region(region, audio, sample_rate, region_cache, registry)
        region_cache[region_id] = processed

        # Apply placement if specified
        if "placement" in region:
            output_audio = apply_placement(
                output_audio, processed, region["placement"], sample_rate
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
```

---

### Task 6: Update presets.py for v2 support

**File:** `src/presets.py`

Add v2 schema loading and format detection.

**Add at module level:**

```python
_schema_v2 = None

def _load_schema_v2() -> dict:
    """Load v2 schema lazily."""
    global _schema_v2
    if _schema_v2 is None:
        schema_path = Path(__file__).parent.parent / "presets" / "schema-v2.json"
        with open(schema_path) as f:
            _schema_v2 = json.load(f)
    return _schema_v2
```

**Add format detection:**

```python
def is_v2_preset(preset: dict) -> bool:
    """Check if preset uses v2 format."""
    return "regions" in preset
```

**Update `validate_preset()`:**

```python
def validate_preset(preset: dict) -> None:
    """Validate preset against appropriate schema (v1 or v2)."""
    if is_v2_preset(preset):
        schema = _load_schema_v2()
    else:
        schema = _load_schema()

    try:
        jsonschema.validate(preset, schema)
    except jsonschema.ValidationError as e:
        path = " → ".join(str(p) for p in e.absolute_path)
        raise ValueError(f"Invalid preset at {path}: {e.message}") from e
```

---

### Task 7: Create 4 test presets in v2 format

**Directory:** `presets/v2/`

Create new directory for v2 presets to avoid conflicts during migration.

**File:** `presets/v2/shimmer_emerge.json`
```json
{
  "name": "shimmer_emerge",
  "description": "Ethereal shimmer swell fades in before track starts",
  "regions": [
    {
      "id": "capture",
      "input_range": { "start_seconds": 0, "end_seconds": 2.0 },
      "capture_seconds": 10.0,
      "effects": [
        { "plugin": "ValhallaShimmer", "params": { "wet_dry": 1.0, "size": 0.8 } }
      ]
    },
    {
      "id": "swell",
      "input": "capture",
      "reverse": true,
      "placement": "start",
      "effects": [
        {
          "type": "Gain",
          "automation": {
            "gain_db": { "from": -60, "to": 0, "curve": "ease_out", "end_percent": 0.2 }
          }
        }
      ]
    }
  ]
}
```

**File:** `presets/v2/shimmer_wash.json`
```json
{
  "name": "shimmer_wash",
  "description": "Shimmer reverb trail fades out after track ends",
  "regions": [
    {
      "id": "capture",
      "input_range": { "start_seconds": -3.0, "end_seconds": 0 },
      "capture_seconds": 8.0,
      "effects": [
        { "plugin": "ValhallaShimmer", "params": { "wet_dry": 1.0, "size": 0.8 } }
      ]
    },
    {
      "id": "trail",
      "input": "capture",
      "placement": "end",
      "effects": [
        {
          "type": "Gain",
          "automation": {
            "gain_db": { "from": 0, "to": -60, "curve": "exponential" }
          }
        }
      ]
    }
  ]
}
```

**File:** `presets/v2/phaser_head.json`
```json
{
  "name": "phaser_head",
  "description": "Swirling phaser settles into clarity",
  "regions": [
    {
      "id": "phaser",
      "input_range": { "start_seconds": 0, "end_seconds": 4.0 },
      "effects": [
        {
          "type": "Phaser",
          "params": { "depth": 1.0, "feedback": 0.5 },
          "automation": {
            "rate_hz": { "from": 4.0, "to": 0.5, "curve": "exponential" },
            "mix": { "from": 1.0, "to": 0 }
          }
        }
      ]
    }
  ]
}
```

**File:** `presets/v2/phaser_tail.json`
```json
{
  "name": "phaser_tail",
  "description": "Phaser intensifies as track fades out",
  "regions": [
    {
      "id": "phaser",
      "input_range": { "start_seconds": -4.0, "end_seconds": 0 },
      "effects": [
        {
          "type": "Phaser",
          "params": { "depth": 1.0, "feedback": 0.5 },
          "automation": {
            "rate_hz": { "from": 0.5, "to": 4.0, "curve": "exponential" },
            "mix": { "from": 0, "to": 1.0 }
          }
        },
        {
          "type": "Gain",
          "automation": {
            "gain_db": { "from": 0, "to": -60, "start_percent": 0.5 }
          }
        }
      ]
    }
  ]
}
```

---

### Task 8: Update CLI for v2 and preset chaining

**File:** `src/cli.py`

Add `--presets` flag for chaining multiple presets.

**Update `cmd_apply()` function:**

```python
def cmd_apply(args):
    """Apply transition(s) to audio file."""
    from presets import load_preset, is_v2_preset
    from core import apply_transition
    from core_v2 import apply_transition_v2
    from vst_registry import VSTRegistry

    registry = VSTRegistry.load_or_empty()

    # Handle preset chaining (--presets flag)
    if args.presets:
        preset_names = [p.strip() for p in args.presets.split(",")]
        presets = [load_preset(name) for name in preset_names]

        # Check if all are v2
        if all(is_v2_preset(p) for p in presets):
            apply_transition_v2(
                args.input,
                args.output,
                presets,
                registry=registry,
            )
        else:
            # Mixed or all v1 - apply sequentially
            # For v1, we need intermediate files or convert to v2
            raise NotImplementedError("Mixed v1/v2 preset chaining not yet supported")
        return

    # Single preset (existing logic)
    # ... rest of existing implementation
```

**Add argument to parser:**

```python
apply_parser.add_argument(
    "--presets",
    help="Comma-separated preset names to chain (e.g., 'shimmer_emerge,phaser_head')"
)
```

---

### Task 9: Write tests for v2 processing

**File:** `tests/test_core_v2.py`

```python
"""Tests for v2 preset processing."""

import numpy as np
import pytest
from pathlib import Path

from core_v2 import (
    resolve_input_range,
    process_region,
    apply_placement,
    process_preset_v2,
)


class TestResolveInputRange:
    """Test input_range resolution with positive/negative times."""

    def test_positive_range(self):
        """Positive seconds = from start."""
        total_samples = 48000 * 10  # 10 seconds at 48kHz
        start, end = resolve_input_range(
            {"start_seconds": 0, "end_seconds": 2.0},
            total_samples,
            48000
        )
        assert start == 0
        assert end == 96000  # 2 seconds

    def test_negative_range(self):
        """Negative seconds = from end."""
        total_samples = 48000 * 10  # 10 seconds
        start, end = resolve_input_range(
            {"start_seconds": -3.0, "end_seconds": 0},
            total_samples,
            48000
        )
        assert start == 48000 * 7  # 7 seconds in
        assert end == 48000 * 10  # end of file

    def test_middle_range(self):
        """Arbitrary middle section."""
        total_samples = 48000 * 60  # 60 seconds
        start, end = resolve_input_range(
            {"start_seconds": 30, "end_seconds": 35},
            total_samples,
            48000
        )
        assert start == 48000 * 30
        assert end == 48000 * 35


class TestApplyPlacement:
    """Test placement logic."""

    def test_placement_start(self):
        """placement: 'start' prepends."""
        base = np.ones((2, 100))
        region = np.zeros((2, 50))
        result = apply_placement(base, region, "start", 48000)
        assert result.shape == (2, 150)
        assert np.all(result[:, :50] == 0)  # region first
        assert np.all(result[:, 50:] == 1)  # base after

    def test_placement_end(self):
        """placement: 'end' appends."""
        base = np.ones((2, 100))
        region = np.zeros((2, 50))
        result = apply_placement(base, region, "end", 48000)
        assert result.shape == (2, 150)
        assert np.all(result[:, :100] == 1)  # base first
        assert np.all(result[:, 100:] == 0)  # region after

    def test_placement_time(self):
        """placement: number inserts at time."""
        base = np.ones((2, 48000))  # 1 second at 48kHz
        region = np.zeros((2, 24000))  # 0.5 seconds
        result = apply_placement(base, region, 0.5, 48000)  # Insert at 0.5s
        assert result.shape == (2, 72000)


class TestProcessPresetV2:
    """Integration tests for full preset processing."""

    def test_simple_effect(self):
        """Single region with effect."""
        audio = np.random.randn(2, 48000).astype(np.float32)
        preset = {
            "name": "test",
            "regions": [{
                "id": "main",
                "input_range": {"start_seconds": 0, "end_seconds": 1.0},
                "effects": [{"type": "Gain", "params": {"gain_db": -6}}]
            }]
        }
        result = process_preset_v2(audio, 48000, preset)
        # Should return audio (maybe modified by gain)
        assert result.shape[0] == 2

    def test_region_chaining(self):
        """Region references another region."""
        audio = np.random.randn(2, 48000).astype(np.float32)
        preset = {
            "name": "test",
            "regions": [
                {
                    "id": "first",
                    "input_range": {"start_seconds": 0, "end_seconds": 0.5},
                    "effects": []
                },
                {
                    "id": "second",
                    "input": "first",
                    "reverse": True,
                    "effects": []
                }
            ]
        }
        result = process_preset_v2(audio, 48000, preset)
        assert result is not None
```

---

### Task 10: Create samples folder and generate script

**Directory:** `samples/`

Create a samples folder for auditioning preset outputs.

**Structure:**
```
samples/
├── source/           # Source audio files for testing
│   └── test.wav      # User provides this
└── output/           # Generated samples go here
    ├── shimmer_emerge.wav
    ├── shimmer_wash.wav
    ├── phaser_head.wav
    ├── phaser_tail.wav
    └── chain_shimmer_phaser.wav
```

**File:** `bin/generate-samples`

Script to regenerate all samples for auditioning:

```bash
#!/usr/bin/env bash
# Generate sample outputs for all v2 presets
set -e

SOURCE="${1:-samples/source/test.wav}"
OUTDIR="samples/output"

mkdir -p "$OUTDIR"

echo "Generating samples from: $SOURCE"

# Individual presets
uv run src/cli.py apply "$SOURCE" --presets v2/shimmer_emerge -o "$OUTDIR/shimmer_emerge.wav"
uv run src/cli.py apply "$SOURCE" --presets v2/shimmer_wash -o "$OUTDIR/shimmer_wash.wav"
uv run src/cli.py apply "$SOURCE" --presets v2/phaser_head -o "$OUTDIR/phaser_head.wav"
uv run src/cli.py apply "$SOURCE" --presets v2/phaser_tail -o "$OUTDIR/phaser_tail.wav"

# Chained presets
uv run src/cli.py apply "$SOURCE" --presets v2/shimmer_emerge,v2/phaser_tail -o "$OUTDIR/chain_shimmer_phaser.wav"

echo "Done! Samples in $OUTDIR"
```

**File:** `samples/.gitignore`

```
# Keep structure, ignore audio files
source/*.wav
output/*.wav
!.gitkeep
```

**File:** `samples/source/.gitkeep` and `samples/output/.gitkeep`

Empty files to preserve directory structure in git.

---

### Task 11: Manual testing with audio file

**Verification steps:**

1. Place a test audio file in `samples/source/test.wav`

2. Run the generate script:
   ```bash
   ./bin/generate-samples
   ```

3. Listen to each output in `samples/output/` and verify:
   - shimmer_emerge: Swell fades in before track starts
   - shimmer_wash: Trail fades out after track ends
   - phaser_head: Phaser settles from fast to slow
   - phaser_tail: Phaser intensifies and fades out
   - chain_shimmer_phaser: Both effects applied in sequence

---

### Task 12: Code review

Use `superpowers:requesting-code-review` skill to review implementation against this plan.

---

## File Summary

| File | Action |
|------|--------|
| `presets/schema-v2.json` | Create |
| `effects-registry.json` | Create |
| `src/curves.py` | Modify |
| `src/core_v2.py` | Create |
| `src/presets.py` | Modify |
| `src/cli.py` | Modify |
| `presets/v2/shimmer_emerge.json` | Create |
| `presets/v2/shimmer_wash.json` | Create |
| `presets/v2/phaser_head.json` | Create |
| `presets/v2/phaser_tail.json` | Create |
| `tests/test_core_v2.py` | Create |
| `samples/` | Create directory |
| `samples/.gitignore` | Create |
| `samples/source/.gitkeep` | Create |
| `samples/output/.gitkeep` | Create |
| `bin/generate-samples` | Create |

## Success Criteria

1. All 4 test presets validate against v2 schema
2. All 4 presets produce audible, correct output
3. Preset chaining works (shimmer_emerge + phaser_tail)
4. Unit tests pass
5. Code review approved

## Notes

- Keep v1 code intact for backward compatibility
- v2 presets go in `presets/v2/` during development
- After validation, can migrate remaining 23 presets
- Effects registry can be extended with more VST documentation later
