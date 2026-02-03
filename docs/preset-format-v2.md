# Preset Format v2 — Final Design

## Overview

A composable, clear preset format for audio transitions. Regions chain together, effects are documented in a unified registry, and presets can be combined at CLI level.

## Preset Structure

```json
{
  "name": "shimmer_emerge",
  "description": "Ethereal shimmer swell",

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
            "level": { "from": 0, "to": 1.0, "end_percent": 0.2 }
          }
        }
      ]
    }
  ]
}
```

## Key Concepts

### Regions

Regions are processing blocks that can chain together.

| Field | Description |
|-------|-------------|
| `id` | Unique identifier for this region |
| `input_range` | Source audio range: `{ start_seconds, end_seconds }` |
| `input` | Reference another region's output (instead of source audio) |
| `capture_seconds` | Record effect tail for this duration (for reverbs/delays) |
| `reverse` | Reverse the audio (boolean) |
| `placement` | Where to insert output: `"start"`, `"end"`, or time in seconds |
| `effects` | Array of effects to apply (serial chain) |

### Time Model

- **Positive seconds** = from start of file
- **Negative seconds** = from end of file

```json
{ "start_seconds": 0, "end_seconds": 2.0 }      // First 2 seconds
{ "start_seconds": -5.0, "end_seconds": 0 }    // Last 5 seconds
{ "start_seconds": 30, "end_seconds": 35 }     // Middle section
```

### Effects

Effects use either built-in types or VST plugins:

```json
{ "type": "LowpassFilter", "params": { "cutoff_hz": 400 } }
{ "plugin": "ValhallaShimmer", "params": { "wet_dry": 1.0 } }
```

### Automation

Parameters can be automated over the region duration (percentage-based):

```json
"automation": {
  "level": {
    "from": 0,
    "to": 1.0,
    "curve": "ease_out",
    "start_percent": 0,
    "end_percent": 0.2
  }
}
```

| Field | Description | Default |
|-------|-------------|---------|
| `from` | Start value | — |
| `to` | End value | — |
| `curve` | Interpolation curve | `"linear"` |
| `start_percent` | When automation begins (0-1) | `0` |
| `end_percent` | When automation ends (0-1) | `1.0` |

### Placement

Where the region's output goes:

| Value | Description |
|-------|-------------|
| `"start"` | Prepend before source audio |
| `"end"` | Append after source audio |
| `0` | Insert at 0 seconds (same as "start") |
| `30` | Insert at 30 seconds |

### Region Chaining

Regions can reference other regions via `input`:

```json
{
  "id": "capture",
  "input_range": { "start_seconds": 0, "end_seconds": 2.0 },
  "effects": [...]
},
{
  "id": "swell",
  "input": "capture",
  "reverse": true,
  "effects": [...]
}
```

`swell` takes the output of `capture` as its input.

---

## Effects Registry

All effects (built-in and VST) documented in `effects-registry.json`:

```json
{
  "effects": {
    "Gain": {
      "type": "builtin",
      "description": "Volume control",
      "params": {
        "level": {
          "type": "float",
          "range": [0, 1],
          "default": 1.0,
          "automatable": true,
          "description": "Output level (0 = silent, 1 = full)"
        }
      }
    },
    "LowpassFilter": {
      "type": "builtin",
      "description": "Removes frequencies above cutoff",
      "params": {
        "cutoff_hz": {
          "type": "float",
          "range": [20, 20000],
          "default": 20000,
          "automatable": true,
          "description": "Cutoff frequency in Hz"
        }
      }
    },
    "ValhallaShimmer": {
      "type": "vst3",
      "path": "/Library/Audio/Plug-Ins/VST3/ValhallaShimmer.vst3",
      "description": "Pitched reverb with ethereal shimmer",
      "params": {
        "wet_dry": {
          "type": "float",
          "range": [0, 1],
          "default": 0.5,
          "automatable": true
        }
      }
    }
  }
}
```

**Benefits:**
- Single source of truth for all effects
- LLM-readable documentation
- Validate presets against known params/ranges
- User extends with their VSTs

---

## CLI Usage

Apply single preset:
```bash
uv run src/cli.py apply input.wav --preset shimmer_emerge -o output.wav
```

Chain multiple presets (order matters):
```bash
uv run src/cli.py apply input.wav --presets shimmer_emerge,phaser_head -o output.wav
```

---

## Example Presets

### Head: Shimmer Emerge (Swell)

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
            "level": { "from": 0, "to": 1.0, "end_percent": 0.2 }
          }
        }
      ]
    }
  ]
}
```

### Tail: Shimmer Wash

```json
{
  "name": "shimmer_wash",
  "description": "Shimmer reverb trail fades out after track ends",

  "regions": [
    {
      "id": "tail",
      "input_range": { "start_seconds": -3.0, "end_seconds": 0 },
      "capture_seconds": 8.0,
      "placement": "end",
      "effects": [
        { "plugin": "ValhallaShimmer", "params": { "wet_dry": 1.0, "size": 0.8 } }
      ]
    },
    {
      "id": "fade",
      "input": "tail",
      "effects": [
        {
          "type": "Gain",
          "automation": {
            "level": { "from": 1.0, "to": 0 }
          }
        }
      ]
    }
  ]
}
```

### Head: Phaser Swell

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

### Tail: Phaser Trail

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
            "level": { "from": 1.0, "to": 0, "start_percent": 0.5 }
          }
        }
      ]
    }
  ]
}
```

---

## Initial Test Presets

For debugging, start with just 4 presets:

1. **shimmer_emerge** — Head swell (tests reverse, capture, placement)
2. **shimmer_wash** — Tail trail (tests negative time, capture, append)
3. **phaser_head** — Head effect (tests automation, no capture)
4. **phaser_tail** — Tail effect (tests negative time, automation)

These cover the main scenarios:
- Head vs tail (positive vs negative time)
- Swell effects (capture + reverse + placement)
- Simple automation (no capture)
- Region chaining

---

## Migration from v1

| v1 | v2 |
|----|-----|
| `region: "head"` | `input_range: { start_seconds: 0, end_seconds: N }` |
| `region: "tail"` | `input_range: { start_seconds: -N, end_seconds: 0 }` |
| `processing.mode: "reverse_reverb_swell"` | Region with `capture_seconds` + chained region with `reverse: true` |
| `processing.pad_seconds` | `capture_seconds` |
| `master.volume` | `Gain` effect with automation |
| `master.dry_wet` | Effect-level `mix` param with automation |
| `automation.param.start/end` | `automation.param.from/to` |
| `vst-registry.json` | `effects-registry.json` |

---

## Naming Conventions

- All keys use **snake_case**
- Consistent with Python codebase and Pedalboard params
