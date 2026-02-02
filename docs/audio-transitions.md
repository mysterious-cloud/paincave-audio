# Pain Cave Audio Transitions Library

## Complete Specification for Implementation

**Purpose:** A Python library for applying automated audio transitions to song beginnings and endings using JSON-defined presets. Built on Spotify's Pedalboard library.

**Primary Use Case:** SUNO-generated songs need polished intros and endings. Apply professional transitions (reverb washes, filter sweeps, reverse-reverb builds) to create radio-ready tracks.

---

## Table of Contents

1. [Core Concepts](#1-core-concepts)
2. [JSON Preset Format](#2-json-preset-format)
3. [Transition Regions](#3-transition-regions)
4. [Processing Modes](#4-processing-modes)
5. [Parameter Automation](#5-parameter-automation)
6. [VST Registry System](#6-vst-registry-system)
7. [Built-in Effects Reference](#7-built-in-effects-reference)
8. [Example Presets](#8-example-presets)
9. [Command-Line Interface](#9-command-line-interface)
10. [Python API](#10-python-api)
11. [Implementation Code](#11-implementation-code)
12. [Directory Structure](#12-directory-structure)
13. [Dependencies](#13-dependencies)

---

## 1. Core Concepts

### 1.1 What is a Transition?

A transition is a time-based audio effect applied to either the **head** (beginning) or **tail** (ending) of a song:

```
HEAD TRANSITION                              TAIL TRANSITION
▓▓▓▓▓▓▓▓▓▓████████████████████████████████████▓▓▓▓▓▓▓▓▓▓
↑                                             ↑
First N seconds                               Last N seconds
(fade-in, reverse-reverb, filter sweep)       (reverb wash, delay trails, fadeout)
```

### 1.2 Design Principles

1. **JSON-first:** All transitions defined in JSON, not code
2. **Time-based:** Work in seconds and percentages, not samples
3. **Declarative:** Describe what you want, not how to do it
4. **Bidirectional:** Support both intro (head) and outro (tail) transitions
5. **VST-friendly:** First-class support for VST3/AU plugins via registry
6. **Preset library:** Ship with useful transitions out of the box

### 1.3 Key Innovation: Processing Modes

Some transitions require special audio manipulation beyond simple effects:

| Mode | Description | Use Case |
|------|-------------|----------|
| `forward` | Normal processing (default) | Standard effects |
| `reverse_process_reverse` | Reverse → process → reverse back | Reverse reverb intros |
| `parallel_blend` | Process copy, blend with original | Subtle effect layering |

---

## 2. JSON Preset Format

### 2.1 Complete Schema

```json
{
  "name": "preset_name",
  "description": "Human-readable description",
  "author": "Pain Cave",
  "version": "1.0",
  
  "region": "head|tail",
  
  "duration": {
    "default_seconds": 5,
    "min_seconds": 2,
    "max_seconds": 15
  },
  
  "processing": {
    "mode": "forward|reverse_process_reverse|parallel_blend",
    "blend": 0.5
  },
  
  "effects": [
    {
      "type": "BuiltinEffect",
      "params": { ... },
      "automation": { ... }
    },
    {
      "plugin": "VSTShortName",
      "params": { ... },
      "automation": { ... }
    }
  ],
  
  "master": {
    "volume": { "start": 0.0, "end": 1.0, "curve": "s_curve" },
    "dry_wet": { "start": 0.0, "end": 1.0, "curve": "linear" }
  }
}
```

### 2.2 Field Reference

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `name` | Yes | - | Identifier (lowercase, underscores) |
| `description` | No | - | Human-readable description |
| `region` | No | `"tail"` | `"head"` for intros, `"tail"` for outros |
| `duration.default_seconds` | No | `5` | Default transition length |
| `processing.mode` | No | `"forward"` | How to process audio |
| `effects` | Yes | - | Array of effects to apply |
| `master.volume` | No | - | Output volume envelope |
| `master.dry_wet` | No | - | Global wet/dry mix envelope |

---

## 3. Transition Regions

### 3.1 Tail Transitions (Outros)

Applied to the **end** of the song. Most common use case.

```
Song: ████████████████████████████████████▓▓▓▓▓▓▓▓▓▓
                                         ↑
                                    region: "tail"
                                    Last N seconds
```

**Typical tail transitions:**
- Reverb wash + fadeout
- Delay trails
- Filter sweep + reverb
- Tape stop effect

### 3.2 Head Transitions (Intros)

Applied to the **beginning** of the song. Creates dramatic entrances.

```
Song: ▓▓▓▓▓▓▓▓▓▓████████████████████████████████████
      ↑
 region: "head"
 First N seconds
```

**Typical head transitions:**
- Reverse reverb build
- Filter sweep (low to high)
- Fade in from silence
- Pitch rise

### 3.3 Specifying Region

```json
{
  "name": "reverse_reverb_intro",
  "region": "head",
  "duration": { "default_seconds": 4 },
  "processing": { "mode": "reverse_process_reverse" },
  "effects": [ ... ]
}
```

```json
{
  "name": "reverb_wash_outro",
  "region": "tail",
  "duration": { "default_seconds": 5 },
  "effects": [ ... ]
}
```

---

## 4. Processing Modes

### 4.1 Forward (Default)

Standard processing: apply effects directly to the audio.

```json
"processing": { "mode": "forward" }
```

```
Input:  ████████████████
        ↓ apply effects
Output: ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
```

### 4.2 Reverse-Process-Reverse

The classic "reverse reverb" trick:
1. Reverse the audio
2. Apply effects (reverb builds up)
3. Reverse back (reverb now precedes the sound)

```json
"processing": { "mode": "reverse_process_reverse" }
```

```
Input:     ████████████████  "Hello"
           ↓ reverse
Step 1:    ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  "olleH"
           ↓ apply reverb
Step 2:    ░░░░▓▓▓▓▓▓▓▓▓▓▓▓  reverb tail after "olleH"
           ↓ reverse back
Output:    ▓▓▓▓▓▓▓▓▓▓░░░░██  reverb BEFORE "Hello"!
```

**Perfect for:** Dramatic intros where the reverb "predicts" the first note.

### 4.3 Parallel Blend

Process a copy, blend with original. Useful for subtle layering.

```json
"processing": { 
  "mode": "parallel_blend",
  "blend": 0.5
}
```

```
Input:     ████████████████
           ↓ split
Original:  ████████████████ ─┐
Processed: ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ ─┼→ blend (50/50)
                             ↓
Output:    ░░░░░░░░░░░░░░░░
```

---

## 5. Parameter Automation

### 5.1 Envelope Format

Any numeric parameter can be automated over the transition duration:

```json
"automation": {
  "parameter_name": {
    "start": 0.0,
    "end": 1.0,
    "curve": "s_curve",
    "delay": 0.0,
    "duration": 1.0
  }
}
```

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `start` | Yes | - | Value at transition start (t=0) |
| `end` | Yes | - | Value at transition end (t=1) |
| `curve` | No | `"linear"` | Interpolation curve type |
| `delay` | No | `0.0` | Delay start (0-1, percentage of duration) |
| `duration` | No | `1.0` | Envelope duration (0-1, percentage) |

### 5.2 Curve Types

| Curve | Shape | Use Case |
|-------|-------|----------|
| `linear` | Straight line | General purpose |
| `exponential` | Slow start, fast end | Filter sweeps (sounds natural) |
| `logarithmic` | Fast start, slow end | Quick attack, gentle settle |
| `s_curve` | Smooth start and end | Mix fades (no abrupt changes) |
| `ease_in` | Slow start | Gradual introduction |
| `ease_out` | Slow end | Gentle conclusion |
| `ease_in_out` | Slow start and end | Same as s_curve |
| `step` | Instant change at midpoint | On/off effects |

### 5.3 Partial Envelopes

Automate only part of the transition:

```json
"automation": {
  "cutoff_frequency_hz": {
    "start": 200,
    "end": 5000,
    "curve": "exponential",
    "delay": 0.0,
    "duration": 0.6
  },
  "wet_level": {
    "start": 0,
    "end": 1.0,
    "curve": "linear",
    "delay": 0.4,
    "duration": 0.6
  }
}
```

Timeline visualization:
```
Time:     0%━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━100%
cutoff:   ████████████████████████░░░░░░░░░░░░░░░░░░░░░░
          ↑ starts at 0%          ↑ done at 60%
wet:      ░░░░░░░░░░░░░░░░░░████████████████████████████
                            ↑ starts at 40%            ↑ done at 100%
```

### 5.4 Direction Awareness

For **head** transitions, automation runs forward (0→1).
For **tail** transitions, automation runs forward (0→1).

If you want a parameter to decrease, set `start` > `end`:

```json
// Head transition: filter opens up
"cutoff_frequency_hz": { "start": 200, "end": 8000 }

// Tail transition: filter closes down
"cutoff_frequency_hz": { "start": 8000, "end": 200 }
```

---

## 6. VST Registry System

### 6.1 Purpose

Instead of specifying full paths:
```json
{ "path": "/Library/Audio/Plug-Ins/VST3/ValhallaRoom.vst3" }
```

Use short names:
```json
{ "plugin": "ValhallaRoom" }
```

### 6.2 Registry Location

`~/.paincave/vst-registry.json`

### 6.3 Registry Format

```json
{
  "version": "1.0",
  "scanned_at": "2026-02-02T12:00:00Z",
  "scan_paths": [
    "/Library/Audio/Plug-Ins/VST3",
    "~/Library/Audio/Plug-Ins/VST3",
    "/Library/Audio/Plug-Ins/Components"
  ],
  
  "plugins": {
    "ValhallaRoom": {
      "path": "/Library/Audio/Plug-Ins/VST3/ValhallaRoom.vst3",
      "type": "vst3",
      "manufacturer": "Valhalla DSP",
      "category": "reverb",
      "scanned_at": "2026-02-02T12:00:00Z",
      
      "parameters": {
        "mix": {
          "min": 0.0,
          "max": 1.0,
          "default": 0.5,
          "unit": null
        },
        "decay": {
          "min": 0.1,
          "max": 10.0,
          "default": 2.0,
          "unit": "s"
        },
        "predelay": {
          "min": 0,
          "max": 500,
          "default": 0,
          "unit": "ms"
        },
        "high_cut": {
          "min": 1000,
          "max": 20000,
          "default": 16000,
          "unit": "Hz"
        }
      }
    }
  }
}
```

### 6.4 Effect Resolution Priority

When loading a preset, effects are resolved in this order:

1. **Built-in** — `"type": "Reverb"` → Pedalboard built-in
2. **Plugin name** — `"plugin": "ValhallaRoom"` → Look up in registry
3. **Direct path** — `"path": "/path/to/plugin.vst3"` → Use directly

```json
// Built-in effect
{ "type": "Reverb", "params": { "room_size": 0.8 } }

// Plugin by short name (recommended)
{ "plugin": "ValhallaRoom", "params": { "mix": 0.5 } }

// Direct path (escape hatch)
{ "path": "/Library/Audio/Plug-Ins/VST3/Custom.vst3", "params": { } }
```

### 6.5 Default Scan Paths

**macOS:**
```
/Library/Audio/Plug-Ins/VST3
~/Library/Audio/Plug-Ins/VST3
/Library/Audio/Plug-Ins/Components
~/Library/Audio/Plug-Ins/Components
```

**Windows (future):**
```
C:/Program Files/Common Files/VST3
```

**Linux (future):**
```
/usr/lib/vst3
~/.vst3
```

---

## 7. Built-in Effects Reference

These map directly to Pedalboard classes:

| Type | Key Parameters |
|------|----------------|
| `Reverb` | room_size, damping, wet_level, dry_level, width, freeze_mode |
| `Delay` | delay_seconds, feedback, mix |
| `Chorus` | rate_hz, depth, centre_delay_ms, feedback, mix |
| `Phaser` | rate_hz, depth, centre_frequency_hz, feedback, mix |
| `Compressor` | threshold_db, ratio, attack_ms, release_ms |
| `Gain` | gain_db |
| `Limiter` | threshold_db, release_ms |
| `Distortion` | drive_db |
| `Bitcrush` | bit_depth |
| `HighpassFilter` | cutoff_frequency_hz |
| `LowpassFilter` | cutoff_frequency_hz |
| `HighShelfFilter` | cutoff_frequency_hz, gain_db |
| `LowShelfFilter` | cutoff_frequency_hz, gain_db |
| `PeakFilter` | cutoff_frequency_hz, gain_db, q |
| `LadderFilter` | cutoff_hz, resonance, drive, mode |
| `Convolution` | impulse_response_path, mix |
| `NoiseGate` | threshold_db, attack_ms, release_ms, ratio |
| `PitchShift` | semitones |
| `Resample` | target_sample_rate |
| `Clipping` | threshold_db |

**LadderFilter modes:** `LPF12`, `LPF24`, `HPF12`, `HPF24`, `BPF12`, `BPF24`

---

## 8. Example Presets

### 8.1 Tail Transitions (Outros)

#### Simple Reverb Wash
```json
{
  "name": "reverb_wash",
  "description": "Classic reverb fade-in with gentle volume fadeout",
  "region": "tail",
  "duration": { "default_seconds": 5 },
  
  "effects": [
    {
      "type": "Reverb",
      "params": {
        "room_size": 0.75,
        "damping": 0.5,
        "wet_level": 0.7,
        "dry_level": 0.3
      }
    }
  ],
  
  "master": {
    "dry_wet": { "start": 0.0, "end": 1.0, "curve": "s_curve" },
    "volume": { "start": 1.0, "end": 0.0, "curve": "exponential" }
  }
}
```

#### Highpass Sweep to Reverb (Les Mills Style)
```json
{
  "name": "highpass_sweep_reverb",
  "description": "HPF sweeps up while reverb fades in - classic EDM outro",
  "region": "tail",
  "duration": { "default_seconds": 6 },
  
  "effects": [
    {
      "type": "HighpassFilter",
      "params": { "cutoff_frequency_hz": 20 },
      "automation": {
        "cutoff_frequency_hz": {
          "start": 20,
          "end": 3000,
          "curve": "exponential"
        }
      }
    },
    {
      "type": "Reverb",
      "params": {
        "room_size": 0.85,
        "damping": 0.3,
        "wet_level": 0.8
      }
    }
  ],
  
  "master": {
    "dry_wet": { "start": 0.0, "end": 0.9, "curve": "s_curve" },
    "volume": { "start": 1.0, "end": 0.0, "curve": "ease_out" }
  }
}
```

#### Delay Trails
```json
{
  "name": "delay_trails",
  "description": "Echoes build and fade into silence",
  "region": "tail",
  "duration": { "default_seconds": 8 },
  
  "effects": [
    {
      "type": "Delay",
      "params": {
        "delay_seconds": 0.375,
        "feedback": 0.5,
        "mix": 0.0
      },
      "automation": {
        "mix": { "start": 0.0, "end": 0.7, "curve": "linear" },
        "feedback": { "start": 0.5, "end": 0.85, "curve": "linear" }
      }
    },
    {
      "type": "Reverb",
      "params": { "room_size": 0.6, "wet_level": 0.3 }
    }
  ],
  
  "master": {
    "volume": {
      "start": 1.0,
      "end": 0.0,
      "curve": "exponential",
      "delay": 0.3,
      "duration": 0.7
    }
  }
}
```

#### Radio Fade
```json
{
  "name": "radio_fade",
  "description": "Sound narrows to tinny radio, then fades",
  "region": "tail",
  "duration": { "default_seconds": 4 },
  
  "effects": [
    {
      "type": "HighpassFilter",
      "params": { "cutoff_frequency_hz": 80 },
      "automation": {
        "cutoff_frequency_hz": { "start": 80, "end": 800, "curve": "exponential" }
      }
    },
    {
      "type": "LowpassFilter",
      "params": { "cutoff_frequency_hz": 16000 },
      "automation": {
        "cutoff_frequency_hz": { "start": 16000, "end": 2000, "curve": "exponential" }
      }
    },
    {
      "type": "Bitcrush",
      "params": { "bit_depth": 16 },
      "automation": {
        "bit_depth": { "start": 16, "end": 8, "curve": "linear", "delay": 0.5 }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 1.0, "end": 0.0, "curve": "exponential" }
  }
}
```

#### Tape Stop
```json
{
  "name": "tape_stop",
  "description": "Classic tape slowdown effect",
  "region": "tail",
  "duration": { "default_seconds": 3 },
  
  "effects": [
    {
      "type": "PitchShift",
      "params": { "semitones": 0 },
      "automation": {
        "semitones": { "start": 0, "end": -24, "curve": "exponential" }
      }
    },
    {
      "type": "LowpassFilter",
      "params": { "cutoff_frequency_hz": 20000 },
      "automation": {
        "cutoff_frequency_hz": { "start": 20000, "end": 200, "curve": "exponential" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 1.0, "end": 0.0, "curve": "linear" }
  }
}
```

#### VST Example (Valhalla Room)
```json
{
  "name": "valhalla_wash",
  "description": "Lush plate reverb using Valhalla Room VST",
  "region": "tail",
  "duration": { "default_seconds": 6 },
  
  "effects": [
    {
      "plugin": "ValhallaRoom",
      "params": {
        "mix": 0.0,
        "decay": 4.0,
        "predelay": 30,
        "high_cut": 8000
      },
      "automation": {
        "mix": { "start": 0.0, "end": 0.9, "curve": "s_curve" },
        "decay": { "start": 2.0, "end": 6.0, "curve": "linear" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 1.0, "end": 0.0, "curve": "ease_out" }
  }
}
```

### 8.2 Head Transitions (Intros)

#### Reverse Reverb Build
```json
{
  "name": "reverse_reverb_intro",
  "description": "Classic reverse reverb - sound emerges from ethereal wash",
  "region": "head",
  "duration": { "default_seconds": 4 },
  
  "processing": {
    "mode": "reverse_process_reverse"
  },
  
  "effects": [
    {
      "type": "Reverb",
      "params": {
        "room_size": 0.9,
        "damping": 0.2,
        "wet_level": 1.0,
        "dry_level": 0.0
      }
    }
  ],
  
  "master": {
    "dry_wet": { "start": 0.8, "end": 0.0, "curve": "ease_out" },
    "volume": { "start": 0.3, "end": 1.0, "curve": "ease_out" }
  }
}
```

#### Filter Sweep Intro
```json
{
  "name": "filter_sweep_intro",
  "description": "Low to high filter sweep - classic EDM intro",
  "region": "head",
  "duration": { "default_seconds": 4 },
  
  "effects": [
    {
      "type": "LowpassFilter",
      "params": { "cutoff_frequency_hz": 200 },
      "automation": {
        "cutoff_frequency_hz": { "start": 200, "end": 20000, "curve": "exponential" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 0.7, "end": 1.0, "curve": "ease_out" }
  }
}
```

#### Fade In with Reverb
```json
{
  "name": "gentle_fade_in",
  "description": "Simple fade in with subtle reverb that clears",
  "region": "head",
  "duration": { "default_seconds": 3 },
  
  "effects": [
    {
      "type": "Reverb",
      "params": {
        "room_size": 0.5,
        "wet_level": 0.4
      },
      "automation": {
        "wet_level": { "start": 0.6, "end": 0.0, "curve": "linear" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 0.0, "end": 1.0, "curve": "s_curve" }
  }
}
```

#### Pitch Rise Intro
```json
{
  "name": "pitch_rise_intro",
  "description": "Tape speed-up effect - dramatic entrance",
  "region": "head",
  "duration": { "default_seconds": 2 },
  
  "effects": [
    {
      "type": "PitchShift",
      "params": { "semitones": -12 },
      "automation": {
        "semitones": { "start": -12, "end": 0, "curve": "exponential" }
      }
    },
    {
      "type": "LowpassFilter",
      "params": { "cutoff_frequency_hz": 500 },
      "automation": {
        "cutoff_frequency_hz": { "start": 500, "end": 20000, "curve": "exponential" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 0.5, "end": 1.0, "curve": "ease_out" }
  }
}
```

#### Underwater to Surface
```json
{
  "name": "underwater_surface",
  "description": "Emerge from underwater - muffled to clear",
  "region": "head",
  "duration": { "default_seconds": 5 },
  
  "effects": [
    {
      "type": "LowpassFilter",
      "params": { "cutoff_frequency_hz": 400 },
      "automation": {
        "cutoff_frequency_hz": { "start": 400, "end": 18000, "curve": "exponential" }
      }
    },
    {
      "type": "Reverb",
      "params": { "room_size": 0.7, "wet_level": 0.5 },
      "automation": {
        "wet_level": { "start": 0.7, "end": 0.1, "curve": "linear" }
      }
    },
    {
      "type": "Chorus",
      "params": { "rate_hz": 0.5, "depth": 0.3, "mix": 0.3 },
      "automation": {
        "mix": { "start": 0.5, "end": 0.0, "curve": "linear" }
      }
    }
  ],
  
  "master": {
    "volume": { "start": 0.6, "end": 1.0, "curve": "s_curve" }
  }
}
```

### 8.3 Clean/Utility Presets

#### Clean Fade Out
```json
{
  "name": "clean_fadeout",
  "description": "Simple volume fadeout, no effects",
  "region": "tail",
  "duration": { "default_seconds": 3 },
  "effects": [],
  "master": {
    "volume": { "start": 1.0, "end": 0.0, "curve": "exponential" }
  }
}
```

#### Clean Fade In
```json
{
  "name": "clean_fadein",
  "description": "Simple volume fade in, no effects",
  "region": "head",
  "duration": { "default_seconds": 2 },
  "effects": [],
  "master": {
    "volume": { "start": 0.0, "end": 1.0, "curve": "s_curve" }
  }
}
```

---

## 9. Command-Line Interface

### 9.1 Apply Transitions

```bash
# Apply tail transition (default)
uv run src/cli.py apply song.wav reverb_wash

# Apply head transition
uv run src/cli.py apply song.wav reverse_reverb_intro

# Apply both head and tail
uv run src/cli.py apply song.wav --head reverse_reverb_intro --tail reverb_wash

# Override duration
uv run src/cli.py apply song.wav reverb_wash --duration 8

# Specify output path
uv run src/cli.py apply song.wav reverb_wash -o song_final.wav

# Use custom preset file
uv run src/cli.py apply song.wav ./my_presets/custom.json
```

### 9.2 List Presets

```bash
uv run src/cli.py list

# Output:
# TAIL TRANSITIONS (outros):
#   reverb_wash             Gentle reverb fade-in with volume fadeout (5s)
#   highpass_sweep_reverb   HPF sweeps up while reverb fades in (6s)
#   delay_trails            Echoes build and fade into silence (8s)
#   radio_fade              Sound narrows to tinny radio (4s)
#   tape_stop               Classic tape slowdown effect (3s)
#   clean_fadeout           Simple volume fadeout (3s)
#
# HEAD TRANSITIONS (intros):
#   reverse_reverb_intro    Reverse reverb - sound emerges from wash (4s)
#   filter_sweep_intro      Low to high filter sweep (4s)
#   gentle_fade_in          Simple fade with clearing reverb (3s)
#   pitch_rise_intro        Tape speed-up effect (2s)
#   underwater_surface      Muffled to clear emergence (5s)
#   clean_fadein            Simple volume fade in (2s)
```

### 9.3 Preview

```bash
# Preview without saving
uv run src/cli.py preview song.wav reverb_wash

# Preview head transition
uv run src/cli.py preview song.wav reverse_reverb_intro
```

### 9.4 Batch Processing

```bash
# Apply to all WAVs in directory
uv run src/cli.py batch ./raw_songs/ reverb_wash -o ./processed/

# Apply head and tail to all
uv run src/cli.py batch ./raw/ --head gentle_fade_in --tail reverb_wash -o ./processed/
```

### 9.5 VST Registry Commands

```bash
# Scan for plugins
uv run src/cli.py vst scan

# List registered plugins
uv run src/cli.py vst list

# Show plugin parameters
uv run src/cli.py vst show ValhallaRoom

# Search plugins
uv run src/cli.py vst search reverb
uv run src/cli.py vst search --param decay
```

### 9.6 Create New Preset

```bash
# Create from blank template
uv run src/cli.py new my_custom_outro

# Choose a template
uv run src/cli.py new my_intro --template head_fade
uv run src/cli.py new my_outro --template tail_fade

# Available templates: blank (default), head_fade, tail_fade
```

Creates `presets/<name>.json` — edit the file to customize.

---

## 10. Python API

### 10.1 Basic Usage

```python
from transitions import apply_transition, load_preset

# Load and apply a preset
preset = load_preset("reverb_wash")
apply_transition("song.wav", "song_out.wav", preset)

# Override duration
apply_transition("song.wav", "song_out.wav", preset, duration=8.0)

# Apply head and tail
head_preset = load_preset("reverse_reverb_intro")
tail_preset = load_preset("reverb_wash")
apply_transition(
    "song.wav", 
    "song_out.wav",
    head=head_preset,
    tail=tail_preset
)
```

### 10.2 From Dict/JSON

```python
from transitions import apply_transition

preset = {
    "name": "quick_fade",
    "region": "tail",
    "effects": [
        {"type": "Reverb", "params": {"room_size": 0.7}}
    ],
    "master": {
        "dry_wet": {"start": 0, "end": 1, "curve": "linear"},
        "volume": {"start": 1, "end": 0, "curve": "exponential"}
    }
}

apply_transition("song.wav", "out.wav", preset)
```

### 10.3 List Presets

```python
from transitions import list_presets

# All presets
presets = list_presets()

# Filter by region
head_presets = list_presets(region="head")
tail_presets = list_presets(region="tail")
```

### 10.4 VST Registry

```python
from transitions.vst import VSTRegistry

# Load registry
registry = VSTRegistry.load()

# Scan for plugins
registry.scan()
registry.save()

# Query
plugin = registry.get("ValhallaRoom")
print(plugin.path)
print(plugin.parameters)

# Search
reverbs = registry.search(category="reverb")
decay_plugins = registry.search(has_parameter="decay")

# Resolve name to path
path = registry.resolve("ValhallaRoom")
```

### 10.5 Inspect VST Parameters

```python
from transitions import inspect_vst

params = inspect_vst("/Library/Audio/Plug-Ins/VST3/ValhallaRoom.vst3")
# Returns: {'mix': {'min': 0.0, 'max': 1.0, ...}, ...}

# Or by short name (requires registry)
params = inspect_vst("ValhallaRoom")
```

---

## 11. Implementation Code

### 11.1 Core Module Structure

```
transitions/
├── __init__.py          # Public API exports
├── core.py              # Main processing engine
├── curves.py            # Interpolation functions
├── effects.py           # Effect instantiation
├── presets.py           # Preset loading/saving
├── schema.py            # JSON validation
├── cli.py               # Command-line interface
└── vst/
    ├── __init__.py
    ├── registry.py      # VST registry management
    └── scanner.py       # Plugin scanning
```

### 11.2 Curve Interpolation (curves.py)

```python
"""Envelope interpolation functions."""

import numpy as np
from typing import Literal

CurveType = Literal[
    "linear", "exponential", "logarithmic", 
    "s_curve", "ease_in", "ease_out", "ease_in_out", "step"
]


def interpolate(start: float, end: float, t: float, curve: CurveType = "linear") -> float:
    """
    Interpolate between start and end values.
    
    Args:
        start: Value at t=0
        end: Value at t=1
        t: Normalized time (0.0 to 1.0)
        curve: Interpolation curve type
    
    Returns:
        Interpolated value
    """
    t = np.clip(t, 0.0, 1.0)
    
    if curve == "linear":
        return start + (end - start) * t
    
    elif curve == "exponential":
        # Avoid log(0)
        if start == 0:
            return end * (t ** 2)
        if start > 0 and end > 0:
            return start * ((end / start) ** t)
        return start + (end - start) * (t ** 2)
    
    elif curve == "logarithmic":
        # Fast start, slow end
        t_log = np.log1p(t * (np.e - 1)) / np.log(np.e)
        return start + (end - start) * t_log
    
    elif curve in ("s_curve", "ease_in_out"):
        # Smooth start and end (cosine)
        t_smooth = (1 - np.cos(t * np.pi)) / 2
        return start + (end - start) * t_smooth
    
    elif curve == "ease_in":
        # Slow start (quadratic)
        return start + (end - start) * (t ** 2)
    
    elif curve == "ease_out":
        # Slow end (inverse quadratic)
        return start + (end - start) * (1 - (1 - t) ** 2)
    
    elif curve == "step":
        # Instant change at midpoint
        return start if t < 0.5 else end
    
    # Default to linear
    return start + (end - start) * t


def interpolate_envelope(envelope: dict, t: float) -> float:
    """
    Interpolate an envelope dict at time t.
    
    Envelope format:
    {
        "start": float,
        "end": float,
        "curve": str (optional, default "linear"),
        "delay": float (optional, default 0.0),
        "duration": float (optional, default 1.0)
    }
    """
    start = envelope["start"]
    end = envelope["end"]
    curve = envelope.get("curve", "linear")
    delay = envelope.get("delay", 0.0)
    duration = envelope.get("duration", 1.0 - delay)
    
    # Before envelope starts
    if t < delay:
        return start
    
    # After envelope ends
    if t >= delay + duration:
        return end
    
    # Normalize t to envelope's active region
    t_local = (t - delay) / duration
    
    return interpolate(start, end, t_local, curve)


def generate_envelope_samples(envelope: dict, num_samples: int) -> np.ndarray:
    """
    Generate array of envelope values for N samples.
    Returns shape (1, num_samples) for broadcasting with stereo audio.
    """
    t = np.linspace(0, 1, num_samples)
    values = np.array([interpolate_envelope(envelope, ti) for ti in t])
    return values.reshape(1, -1)
```

### 11.3 Effect Instantiation (effects.py)

```python
"""Effect instantiation from config."""

from pedalboard import (
    Pedalboard, Reverb, Delay, Chorus, Phaser, Compressor, Gain, Limiter,
    Distortion, Bitcrush, HighpassFilter, LowpassFilter, HighShelfFilter,
    LowShelfFilter, PeakFilter, LadderFilter, Convolution, NoiseGate,
    PitchShift, Resample, Clipping, MP3Compressor, GSMFullRateCompressor,
    load_plugin
)
from typing import Any

from .vst import VSTRegistry


BUILTIN_EFFECTS = {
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


def instantiate_effect(config: dict, registry: VSTRegistry = None) -> dict:
    """
    Create an effect instance from config.
    
    Returns dict with:
        - instance: The effect plugin object
        - automation: Automation config (if any)
    """
    params = config.get("params", {})
    automation = config.get("automation", {})
    
    # Built-in effect
    if "type" in config and config["type"] in BUILTIN_EFFECTS:
        effect_class = BUILTIN_EFFECTS[config["type"]]
        instance = effect_class(**params)
        return {"instance": instance, "automation": automation}
    
    # Plugin by short name
    if "plugin" in config:
        if registry is None:
            registry = VSTRegistry.load()
        
        plugin_name = config["plugin"]
        plugin_info = registry.get(plugin_name)
        
        if plugin_info is None:
            raise ValueError(
                f"Plugin '{plugin_name}' not found in registry. "
                f"Run 'uv run src/cli.py vst scan' first."
            )
        
        if plugin_info.get("error"):
            raise ValueError(
                f"Plugin '{plugin_name}' failed to load: {plugin_info['error']}"
            )
        
        instance = load_plugin(plugin_info["path"], parameter_values=params)
        return {"instance": instance, "automation": automation}
    
    # Direct path
    if "path" in config:
        instance = load_plugin(config["path"], parameter_values=params)
        return {"instance": instance, "automation": automation}
    
    raise ValueError(
        f"Effect config must have 'type', 'plugin', or 'path': {config}"
    )


def instantiate_effects(configs: list, registry: VSTRegistry = None) -> list:
    """Instantiate all effects from config list."""
    return [instantiate_effect(c, registry) for c in configs]
```

### 11.4 Core Processing Engine (core.py)

```python
"""Main audio processing engine."""

import numpy as np
from pedalboard import Pedalboard
from pedalboard.io import AudioFile
from pathlib import Path
from typing import Union, Optional

from .curves import interpolate_envelope, generate_envelope_samples
from .effects import instantiate_effects
from .presets import load_preset as _load_preset
from .vst import VSTRegistry


def process_with_automation(
    audio: np.ndarray,
    sample_rate: float,
    effects: list,
    chunk_ms: int = 50
) -> np.ndarray:
    """
    Process audio through effects with parameter automation.
    
    Args:
        audio: Audio array (channels, samples)
        sample_rate: Sample rate in Hz
        effects: List of {"instance": Plugin, "automation": {...}}
        chunk_ms: Chunk size for automation updates
    
    Returns:
        Processed audio array
    """
    if not effects:
        return audio
    
    chunk_samples = int(sample_rate * chunk_ms / 1000)
    num_samples = audio.shape[1]
    num_chunks = (num_samples + chunk_samples - 1) // chunk_samples
    
    # Build pedalboard
    board = Pedalboard([e["instance"] for e in effects])
    
    output_chunks = []
    
    for i in range(num_chunks):
        # Normalized time (0.0 to 1.0)
        t = i / max(num_chunks - 1, 1)
        
        # Update automated parameters
        for effect in effects:
            for param_name, envelope in effect.get("automation", {}).items():
                value = interpolate_envelope(envelope, t)
                setattr(effect["instance"], param_name, value)
        
        # Get chunk
        start = i * chunk_samples
        end = min(start + chunk_samples, num_samples)
        chunk = audio[:, start:end]
        
        # Process (reset=False preserves tails)
        processed = board(chunk, sample_rate, reset=False)
        output_chunks.append(processed)
    
    return np.concatenate(output_chunks, axis=1)


def process_region(
    audio: np.ndarray,
    sample_rate: float,
    preset: dict,
    registry: VSTRegistry = None
) -> np.ndarray:
    """
    Process a region (head or tail) of audio with a preset.
    
    Args:
        audio: The region audio (channels, samples)
        sample_rate: Sample rate in Hz
        preset: Preset configuration dict
        registry: Optional VST registry
    
    Returns:
        Processed audio array
    """
    # Get processing mode
    processing = preset.get("processing", {})
    mode = processing.get("mode", "forward")
    
    # Instantiate effects
    effects = instantiate_effects(preset.get("effects", []), registry)
    
    # Process based on mode
    if mode == "forward":
        processed = process_with_automation(audio, sample_rate, effects)
    
    elif mode == "reverse_process_reverse":
        # Reverse → process → reverse
        reversed_audio = np.flip(audio, axis=1)
        processed_reversed = process_with_automation(reversed_audio, sample_rate, effects)
        processed = np.flip(processed_reversed, axis=1)
    
    elif mode == "parallel_blend":
        # Process copy, blend with original
        blend = processing.get("blend", 0.5)
        processed_wet = process_with_automation(audio, sample_rate, effects)
        processed = audio * (1 - blend) + processed_wet * blend
    
    else:
        raise ValueError(f"Unknown processing mode: {mode}")
    
    # Apply master dry/wet envelope
    master = preset.get("master", {})
    if "dry_wet" in master:
        dry_wet_env = generate_envelope_samples(master["dry_wet"], processed.shape[1])
        processed = audio * (1 - dry_wet_env) + processed * dry_wet_env
    
    # Apply master volume envelope
    if "volume" in master:
        volume_env = generate_envelope_samples(master["volume"], processed.shape[1])
        processed = processed * volume_env
    
    return processed


def apply_transition(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    preset: Union[str, dict] = None,
    head: Union[str, dict] = None,
    tail: Union[str, dict] = None,
    duration: float = None,
    head_duration: float = None,
    tail_duration: float = None,
    registry: VSTRegistry = None
) -> Path:
    """
    Apply transition(s) to an audio file.
    
    Args:
        input_path: Input audio file path
        output_path: Output audio file path
        preset: Single preset (uses its region setting)
        head: Head transition preset (overrides preset for head)
        tail: Tail transition preset (overrides preset for tail)
        duration: Override duration for all transitions
        head_duration: Override duration for head transition
        tail_duration: Override duration for tail transition
        registry: Optional VST registry
    
    Returns:
        Output path
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    
    # Load registry if needed
    if registry is None:
        try:
            registry = VSTRegistry.load()
        except FileNotFoundError:
            registry = None  # No registry, VST short names won't work
    
    # Resolve presets
    head_preset = None
    tail_preset = None
    
    if preset:
        if isinstance(preset, str):
            preset = _load_preset(preset)
        region = preset.get("region", "tail")
        if region == "head":
            head_preset = preset
        else:
            tail_preset = preset
    
    if head:
        head_preset = _load_preset(head) if isinstance(head, str) else head
    if tail:
        tail_preset = _load_preset(tail) if isinstance(tail, str) else tail
    
    # Load audio
    with AudioFile(str(input_path)) as f:
        audio = f.read(f.frames)
        sample_rate = f.samplerate
    
    total_samples = audio.shape[1]
    
    # Process head region
    if head_preset:
        dur = head_duration or duration or head_preset.get("duration", {}).get("default_seconds", 5)
        head_samples = min(int(dur * sample_rate), total_samples)
        
        head_audio = audio[:, :head_samples]
        processed_head = process_region(head_audio, sample_rate, head_preset, registry)
        
        # Replace head in audio
        audio = np.concatenate([processed_head, audio[:, head_samples:]], axis=1)
    
    # Process tail region
    if tail_preset:
        dur = tail_duration or duration or tail_preset.get("duration", {}).get("default_seconds", 5)
        tail_samples = min(int(dur * sample_rate), total_samples)
        
        tail_audio = audio[:, -tail_samples:]
        processed_tail = process_region(tail_audio, sample_rate, tail_preset, registry)
        
        # Replace tail in audio
        audio = np.concatenate([audio[:, :-tail_samples], processed_tail], axis=1)
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write output
    with AudioFile(str(output_path), 'w', sample_rate, audio.shape[0]) as f:
        f.write(audio)
    
    return output_path
```

### 11.5 Preset Loading (presets.py)

```python
"""Preset loading and management."""

import json
from pathlib import Path
from typing import Union, Optional

# Default preset directories
BUILTIN_PRESETS_DIR = Path(__file__).parent / "presets"
USER_PRESETS_DIR = Path.home() / ".paincave" / "presets"


def get_preset_paths() -> list[Path]:
    """Get list of preset directories in search order."""
    paths = []
    
    # User custom presets (highest priority)
    custom_dir = USER_PRESETS_DIR / "_custom"
    if custom_dir.exists():
        paths.append(custom_dir)
    
    # User presets
    if USER_PRESETS_DIR.exists():
        paths.append(USER_PRESETS_DIR)
    
    # Built-in presets
    if BUILTIN_PRESETS_DIR.exists():
        paths.append(BUILTIN_PRESETS_DIR)
    
    return paths


def load_preset(name_or_path: Union[str, Path]) -> dict:
    """
    Load a preset by name or path.
    
    Args:
        name_or_path: Preset name (e.g., "reverb_wash") or path to JSON file
    
    Returns:
        Preset configuration dict
    """
    # If it's a path to a file
    path = Path(name_or_path)
    if path.exists() and path.is_file():
        with open(path) as f:
            return json.load(f)
    
    # Search for preset by name
    name = str(name_or_path)
    if not name.endswith(".json"):
        name = name + ".json"
    
    for preset_dir in get_preset_paths():
        preset_path = preset_dir / name
        if preset_path.exists():
            with open(preset_path) as f:
                return json.load(f)
    
    raise FileNotFoundError(
        f"Preset '{name_or_path}' not found. "
        f"Searched: {[str(p) for p in get_preset_paths()]}"
    )


def list_presets(region: Optional[str] = None, include_descriptions: bool = False) -> list:
    """
    List available presets.
    
    Args:
        region: Filter by region ("head" or "tail")
        include_descriptions: Include full preset info
    
    Returns:
        List of preset names or info dicts
    """
    presets = []
    seen = set()
    
    for preset_dir in get_preset_paths():
        for preset_path in preset_dir.glob("*.json"):
            name = preset_path.stem
            if name.startswith("_"):
                continue
            if name in seen:
                continue
            seen.add(name)
            
            try:
                with open(preset_path) as f:
                    data = json.load(f)
                
                preset_region = data.get("region", "tail")
                if region and preset_region != region:
                    continue
                
                if include_descriptions:
                    presets.append({
                        "name": name,
                        "region": preset_region,
                        "description": data.get("description", ""),
                        "default_duration": data.get("duration", {}).get("default_seconds", 5),
                        "path": str(preset_path)
                    })
                else:
                    presets.append(name)
            except (json.JSONDecodeError, KeyError):
                continue
    
    return presets


def save_preset(preset: dict, path: Union[str, Path] = None) -> Path:
    """
    Save a preset to disk.
    
    Args:
        preset: Preset configuration dict
        path: Optional path (defaults to user presets dir)
    
    Returns:
        Path where preset was saved
    """
    if path is None:
        name = preset.get("name", "untitled")
        custom_dir = USER_PRESETS_DIR / "_custom"
        custom_dir.mkdir(parents=True, exist_ok=True)
        path = custom_dir / f"{name}.json"
    
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w') as f:
        json.dump(preset, f, indent=2)
    
    return path
```

### 11.6 VST Registry (vst/registry.py)

```python
"""VST plugin registry management."""

import json
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, asdict

from pedalboard import load_plugin


REGISTRY_PATH = Path.home() / ".paincave" / "vst-registry.json"

DEFAULT_SCAN_PATHS = [
    "/Library/Audio/Plug-Ins/VST3",
    "~/Library/Audio/Plug-Ins/VST3",
    "/Library/Audio/Plug-Ins/Components",
    "~/Library/Audio/Plug-Ins/Components",
]

CATEGORY_KEYWORDS = {
    "reverb": ["reverb", "room", "hall", "plate", "spring", "space", "verb"],
    "delay": ["delay", "echo", "tape"],
    "distortion": ["distort", "overdrive", "saturate", "fuzz", "crunch", "drive"],
    "compressor": ["compress", "limit", "dynamic"],
    "eq": ["eq", "equalizer", "filter", "shelf", "band"],
    "modulation": ["chorus", "flanger", "phaser", "tremolo", "vibrato", "mod"],
    "utility": ["gain", "width", "stereo", "mono", "utility", "tool"],
}


def guess_category(name: str) -> str:
    """Guess plugin category from name."""
    name_lower = name.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in name_lower for kw in keywords):
            return category
    return "uncategorized"


class VSTRegistry:
    """Registry of VST/AU plugins with their parameters."""
    
    def __init__(self):
        self.version = "1.0"
        self.scanned_at = None
        self.scan_paths = []
        self.plugins = {}
    
    @classmethod
    def load(cls, path: Path = None) -> "VSTRegistry":
        """Load registry from disk."""
        path = path or REGISTRY_PATH
        
        if not path.exists():
            raise FileNotFoundError(
                f"VST registry not found at {path}. "
                f"Run 'uv run src/cli.py vst scan' first."
            )
        
        with open(path) as f:
            data = json.load(f)
        
        registry = cls()
        registry.version = data.get("version", "1.0")
        registry.scanned_at = data.get("scanned_at")
        registry.scan_paths = data.get("scan_paths", [])
        registry.plugins = data.get("plugins", {})
        
        return registry
    
    def save(self, path: Path = None):
        """Save registry to disk."""
        path = path or REGISTRY_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "version": self.version,
            "scanned_at": self.scanned_at,
            "scan_paths": self.scan_paths,
            "plugins": self.plugins
        }
        
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def scan(self, additional_paths: list = None, force: bool = False):
        """
        Scan directories for VST/AU plugins.
        
        Args:
            additional_paths: Extra directories to scan
            force: Rescan even if plugin exists in registry
        """
        paths = [Path(p).expanduser() for p in DEFAULT_SCAN_PATHS]
        if additional_paths:
            paths.extend([Path(p).expanduser() for p in additional_paths])
        
        self.scan_paths = [str(p) for p in paths]
        self.scanned_at = datetime.utcnow().isoformat() + "Z"
        
        for scan_path in paths:
            if not scan_path.exists():
                continue
            
            # VST3
            for plugin_path in scan_path.glob("*.vst3"):
                self._scan_plugin(plugin_path, "vst3", force)
            
            # Audio Units (macOS)
            for plugin_path in scan_path.glob("*.component"):
                self._scan_plugin(plugin_path, "audio_unit", force)
    
    def _scan_plugin(self, path: Path, plugin_type: str, force: bool):
        """Scan a single plugin and add to registry."""
        short_name = path.stem
        
        if not force and short_name in self.plugins:
            return
        
        print(f"  Scanning: {path.name}...", end=" ", flush=True)
        
        try:
            plugin = load_plugin(str(path))
            
            parameters = {}
            for name in plugin.parameters.keys():
                param = plugin.parameters[name]
                parameters[name] = {
                    "min": getattr(param, "min_value", 0.0),
                    "max": getattr(param, "max_value", 1.0),
                    "default": getattr(param, "default_value", None),
                    "unit": getattr(param, "unit", None),
                }
            
            self.plugins[short_name] = {
                "path": str(path),
                "type": plugin_type,
                "manufacturer": getattr(plugin, "manufacturer", None),
                "category": guess_category(short_name),
                "scanned_at": datetime.utcnow().isoformat() + "Z",
                "parameters": parameters,
            }
            
            print(f"OK ({len(parameters)} params)")
            
        except Exception as e:
            self.plugins[short_name] = {
                "path": str(path),
                "type": plugin_type,
                "error": str(e),
                "parameters": None,
            }
            print(f"FAILED: {e}")
    
    def get(self, name: str) -> Optional[dict]:
        """Get plugin info by short name."""
        return self.plugins.get(name)
    
    def resolve(self, name: str) -> str:
        """Resolve short name to full path."""
        plugin = self.get(name)
        if plugin is None:
            raise KeyError(f"Plugin '{name}' not in registry")
        return plugin["path"]
    
    def has(self, name: str) -> bool:
        """Check if plugin is in registry."""
        return name in self.plugins
    
    def search(
        self, 
        query: str = None,
        category: str = None, 
        has_parameter: str = None
    ) -> list[str]:
        """
        Search plugins.
        
        Args:
            query: Search in name
            category: Filter by category
            has_parameter: Filter by parameter name
        
        Returns:
            List of matching plugin names
        """
        results = []
        
        for name, info in self.plugins.items():
            if info.get("error"):
                continue
            
            if query and query.lower() not in name.lower():
                continue
            
            if category and info.get("category") != category:
                continue
            
            if has_parameter:
                params = info.get("parameters", {})
                if has_parameter not in params:
                    continue
            
            results.append(name)
        
        return sorted(results)
    
    def list_by_category(self) -> dict[str, list[str]]:
        """Get plugins grouped by category."""
        categories = {}
        
        for name, info in self.plugins.items():
            if info.get("error"):
                continue
            
            cat = info.get("category", "uncategorized")
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(name)
        
        return {k: sorted(v) for k, v in sorted(categories.items())}
```

### 11.7 CLI (cli.py)

```python
"""Command-line interface."""

import click
from pathlib import Path

from .core import apply_transition
from .presets import load_preset, list_presets, save_preset
from .vst import VSTRegistry


@click.group()
def main():
    """Pain Cave Audio Transitions"""
    pass


@main.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.argument("preset", required=False)
@click.option("--head", help="Head transition preset")
@click.option("--tail", help="Tail transition preset")
@click.option("-o", "--output", help="Output file path")
@click.option("--duration", type=float, help="Override duration (seconds)")
@click.option("--head-duration", type=float, help="Head transition duration")
@click.option("--tail-duration", type=float, help="Tail transition duration")
def apply(input_file, preset, head, tail, output, duration, head_duration, tail_duration):
    """Apply transition(s) to an audio file."""
    input_path = Path(input_file)
    
    # Default output name
    if output is None:
        suffix = preset or head or tail or "processed"
        if isinstance(suffix, str) and "/" not in suffix:
            output = input_path.stem + f"_{suffix}" + input_path.suffix
        else:
            output = input_path.stem + "_processed" + input_path.suffix
    
    result = apply_transition(
        input_path=input_path,
        output_path=output,
        preset=preset,
        head=head,
        tail=tail,
        duration=duration,
        head_duration=head_duration,
        tail_duration=tail_duration,
    )
    
    click.echo(f"Created: {result}")


@main.command("list")
def list_cmd():
    """List available presets."""
    head_presets = list_presets(region="head", include_descriptions=True)
    tail_presets = list_presets(region="tail", include_descriptions=True)
    
    click.echo("\nHEAD TRANSITIONS (intros):")
    for p in head_presets:
        click.echo(f"  {p['name']:25} {p['description']} ({p['default_duration']}s)")
    
    click.echo("\nTAIL TRANSITIONS (outros):")
    for p in tail_presets:
        click.echo(f"  {p['name']:25} {p['description']} ({p['default_duration']}s)")


@main.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.argument("preset")
@click.option("--duration", type=float, help="Override duration")
def preview(input_file, preset, duration):
    """Preview a transition without saving."""
    import tempfile
    import subprocess
    
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name
    
    apply_transition(
        input_path=input_file,
        output_path=tmp_path,
        preset=preset,
        duration=duration,
    )
    
    # Play with system player
    click.echo(f"Playing preview...")
    subprocess.run(["afplay", tmp_path])
    
    # Cleanup
    Path(tmp_path).unlink()


@main.command()
@click.argument("input_dir", type=click.Path(exists=True))
@click.argument("preset", required=False)
@click.option("--head", help="Head transition preset")
@click.option("--tail", help="Tail transition preset")
@click.option("-o", "--output", help="Output directory")
@click.option("--suffix", default="_processed", help="Output filename suffix")
def batch(input_dir, preset, head, tail, output, suffix):
    """Apply transition to all WAV files in a directory."""
    input_dir = Path(input_dir)
    output_dir = Path(output) if output else input_dir / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    for wav_file in input_dir.glob("*.wav"):
        out_name = wav_file.stem + suffix + wav_file.suffix
        out_path = output_dir / out_name
        
        click.echo(f"Processing: {wav_file.name}...", nl=False)
        apply_transition(
            input_path=wav_file,
            output_path=out_path,
            preset=preset,
            head=head,
            tail=tail,
        )
        click.echo(" OK")
    
    click.echo(f"\nDone! Output: {output_dir}")


@main.command()
@click.argument("name")
@click.option("--region", type=click.Choice(["head", "tail"]), default="tail")
def new(name, region):
    """Create a new preset from template."""
    template = {
        "name": name,
        "description": "My custom transition",
        "region": region,
        "duration": {"default_seconds": 5},
        "effects": [
            {
                "type": "Reverb",
                "params": {"room_size": 0.7, "wet_level": 0.5},
                "automation": {}
            }
        ],
        "master": {
            "volume": {
                "start": 1.0 if region == "tail" else 0.0,
                "end": 0.0 if region == "tail" else 1.0,
                "curve": "exponential" if region == "tail" else "s_curve"
            }
        }
    }
    
    path = save_preset(template)
    click.echo(f"Created: {path}")
    click.echo(f"Edit this file to customize your transition.")


# VST subcommands
@main.group()
def vst():
    """VST plugin registry commands."""
    pass


@vst.command("scan")
@click.option("--add-path", multiple=True, help="Additional paths to scan")
@click.option("--force", is_flag=True, help="Rescan all plugins")
def vst_scan(add_path, force):
    """Scan for VST/AU plugins."""
    try:
        registry = VSTRegistry.load()
    except FileNotFoundError:
        registry = VSTRegistry()
    
    click.echo("Scanning for plugins...")
    registry.scan(additional_paths=list(add_path), force=force)
    registry.save()
    
    valid_count = sum(1 for p in registry.plugins.values() if not p.get("error"))
    click.echo(f"\nRegistry updated: {valid_count} plugins")
    click.echo(f"Saved to: {VSTRegistry.REGISTRY_PATH if hasattr(VSTRegistry, 'REGISTRY_PATH') else '~/.paincave/vst-registry.json'}")


@vst.command("list")
@click.option("--names-only", is_flag=True)
def vst_list(names_only):
    """List registered plugins."""
    registry = VSTRegistry.load()
    
    if names_only:
        for name in sorted(registry.plugins.keys()):
            if not registry.plugins[name].get("error"):
                click.echo(name)
        return
    
    categories = registry.list_by_category()
    
    for category, plugins in categories.items():
        click.echo(f"\n{category.upper()}")
        for name in plugins:
            info = registry.plugins[name]
            param_count = len(info.get("parameters", {}))
            plugin_type = info.get("type", "unknown")
            click.echo(f"  {name:25} {param_count:3} params   {plugin_type}")


@vst.command("show")
@click.argument("name")
def vst_show(name):
    """Show plugin parameters."""
    registry = VSTRegistry.load()
    info = registry.get(name)
    
    if info is None:
        click.echo(f"Plugin '{name}' not found in registry.")
        return
    
    if info.get("error"):
        click.echo(f"Plugin '{name}' failed to load: {info['error']}")
        return
    
    click.echo(f"\n{name}")
    click.echo("=" * len(name))
    click.echo(f"Path: {info['path']}")
    click.echo(f"Type: {info['type']}")
    click.echo(f"Category: {info.get('category', 'unknown')}")
    
    params = info.get("parameters", {})
    click.echo(f"\nParameters ({len(params)}):\n")
    
    for pname, pinfo in sorted(params.items()):
        unit = f" {pinfo['unit']}" if pinfo.get('unit') else ""
        default = f"default: {pinfo['default']}" if pinfo.get('default') is not None else ""
        click.echo(f"  {pname:20} {pinfo['min']} - {pinfo['max']}{unit:8} {default}")
    
    click.echo(f"\nExample usage in preset:")
    click.echo(f'''{{
  "plugin": "{name}",
  "params": {{
    "{list(params.keys())[0] if params else 'param'}": {list(params.values())[0]['default'] if params else 0.5}
  }},
  "automation": {{}}
}}''')


@vst.command("search")
@click.argument("query", required=False)
@click.option("--param", help="Search for plugins with this parameter")
def vst_search(query, param):
    """Search plugins."""
    registry = VSTRegistry.load()
    
    results = registry.search(query=query, has_parameter=param)
    
    if not results:
        click.echo("No plugins found.")
        return
    
    for name in results:
        info = registry.plugins[name]
        if param:
            pinfo = info["parameters"].get(param, {})
            unit = f" {pinfo.get('unit', '')}" if pinfo.get('unit') else ""
            click.echo(f"  {name}.{param:20} {pinfo.get('min', '?')} - {pinfo.get('max', '?')}{unit}")
        else:
            click.echo(f"  {name:25} (category: {info.get('category', 'unknown')})")


@vst.command("export")
@click.argument("name")
@click.option("-o", "--output", help="Output file path")
def vst_export(name, output):
    """Export plugin parameters as preset template."""
    import json
    
    registry = VSTRegistry.load()
    info = registry.get(name)
    
    if info is None:
        click.echo(f"Plugin '{name}' not found.")
        return
    
    if info.get("error"):
        click.echo(f"Plugin failed to load: {info['error']}")
        return
    
    # Build template with defaults
    params = {}
    for pname, pinfo in info.get("parameters", {}).items():
        default = pinfo.get("default")
        if default is not None:
            params[pname] = default
        else:
            params[pname] = (pinfo.get("min", 0) + pinfo.get("max", 1)) / 2
    
    template = {
        "plugin": name,
        "params": params,
        "automation": {}
    }
    
    if output:
        with open(output, 'w') as f:
            json.dump(template, f, indent=2)
        click.echo(f"Exported to: {output}")
    else:
        click.echo(json.dumps(template, indent=2))


if __name__ == "__main__":
    main()
```

---

## 12. Directory Structure

```
paincave-transitions/
├── transitions/
│   ├── __init__.py
│   ├── core.py
│   ├── curves.py
│   ├── effects.py
│   ├── presets.py
│   ├── schema.py
│   ├── cli.py
│   ├── vst/
│   │   ├── __init__.py
│   │   └── registry.py
│   └── presets/
│       ├── reverb_wash.json
│       ├── highpass_sweep_reverb.json
│       ├── delay_trails.json
│       ├── radio_fade.json
│       ├── tape_stop.json
│       ├── clean_fadeout.json
│       ├── reverse_reverb_intro.json
│       ├── filter_sweep_intro.json
│       ├── gentle_fade_in.json
│       ├── pitch_rise_intro.json
│       ├── underwater_surface.json
│       └── clean_fadein.json
├── tests/
│   ├── test_curves.py
│   ├── test_effects.py
│   ├── test_core.py
│   └── fixtures/
│       └── test_audio.wav
├── pyproject.toml
└── README.md
```

User data:
```
~/.paincave/
├── vst-registry.json
└── presets/
    └── _custom/
        └── my_presets.json
```

---

## 13. Dependencies

### pyproject.toml

```toml
[project]
name = "paincave-transitions"
version = "0.1.0"
description = "Audio transition effects for Pain Cave workouts"
readme = "README.md"
requires-python = ">=3.10"

dependencies = [
    "pedalboard>=0.9.0",
    "numpy>=1.24.0",
    "click>=8.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-cov>=4.0.0",
]

[project.scripts]
transition = "transitions.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

### Installation

```bash
# From source
pip install -e .

# Or just dependencies for development
pip install pedalboard numpy click
```

---

## Summary

This library provides:

1. **JSON-defined presets** for audio transitions
2. **Head (intro) and tail (outro)** transition regions
3. **Processing modes** including reverse-reverb trick
4. **Parameter automation** with multiple curve types
5. **VST registry** for short plugin names
6. **CLI** for easy command-line usage
7. **Python API** for programmatic access

**Quick start:**
```bash
# Scan your VSTs
uv run src/cli.py vst scan

# Apply a tail transition
uv run src/cli.py apply song.wav reverb_wash

# Apply head and tail
uv run src/cli.py apply song.wav --head reverse_reverb_intro --tail highpass_sweep_reverb

# Batch process
uv run src/cli.py batch ./songs/ reverb_wash -o ./processed/
```