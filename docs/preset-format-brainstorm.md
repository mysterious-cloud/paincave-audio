# Preset Format Redesign — Brainstorm Document

## Phase 1: Research Summary

### Current Format Pain Points (identified from session)

1. **Confusing `region: "head"` vs `region: "tail"`**
   - Not intuitive what "head" means without context
   - Doesn't express the actual time range
   - Can't define arbitrary regions (e.g., middle of track)

2. **Unclear automation timing**
   - `start` and `end` are relative to what? The region? The effect?
   - Duration is defined separately from automation
   - No way to have automation that doesn't span the full region

3. **Reverse reverb effects are complex to configure**
   - Requires understanding `processing.mode: "reverse_reverb_swell"`
   - `pad_seconds` is separate from duration
   - The relationship between pad, duration, and swell isn't obvious

4. **Redundant/confusing parameters**
   - `params` vs `automation` for same parameter (e.g., `cutoff_frequency_hz` in both)
   - `master.dry_wet` vs effect `mix` — which controls what?
   - `processing.chunk_samples` is an implementation detail, not a creative choice

5. **Single region limitation**
   - Can't apply effects to multiple arbitrary time ranges
   - Head and tail are mutually exclusive per preset

### What Other Tools Do Well

**FFmpeg afade:**
- Simple: `t=in:st=0:d=5` — type, start time, duration
- Named curves: `tri`, `qsin`, `esin`, `log`, `ipar`
- Time in seconds or timecode `HH:MM:SS:FF`

**Tone.js Envelopes:**
- ADSR model with named phases
- Curves: `"linear"`, `"exponential"`, `"sine"` or custom arrays
- Tempo-relative timing with `Tone.Time`

**DAWproject (Bitwig/Steinberg):**
- Dual time units: beats OR seconds
- Automation as separate data tied to parameters
- Clips with start/end/offset

**Auphonic:**
- Cuts as `[start, end]` pairs in seconds
- Flat algorithm params with clear naming
- No automation — static processing

**Pedalboard:**
- Effect chains as Python lists
- `Mix` for parallel processing
- Parameters set directly on instances

### Key Insights

1. **Time should be explicit, not implied** — start/end in seconds, not "head"/"tail"
2. **Negative time = from end** — common pattern (Python slicing, ffmpeg -ss)
3. **Automation curves are separate from static params** — clearer to read
4. **Reverse effects need explicit "swell generation" mode** — not buried in processing
5. **Multiple regions should be supported** — array of regions, each with effects

---

## Phase 2: Design Questions (for user clarification)

Before proposing the final format, I have these questions:

### Q1: Time Reference Model
Should time be:
- **Absolute seconds from start** (0 = beginning, e.g., `start: 0, end: 3`)
- **Relative seconds with negative from end** (e.g., `start: -5, end: 0` = last 5 seconds)
- **Both supported** with clear semantics

### Q2: Region vs Effect Scope
Should automation timing be:
- **Per-region** (all effects in a region share the same timeline)
- **Per-effect** (each effect can have its own automation timeline within the region)
- **Both** (region sets the window, effects can have relative timing within)

### Q3: Swell/Reverse Effects
How should reverse reverb swells be expressed:
- **Special "swell" generator type** that produces audio to layer before the source
- **Mode on the region** that reverses processing direction
- **Separate preset type** for generative effects

### Q4: Parallel Chains
Should the format support:
- **Serial only** (current approach — effects in sequence)
- **Parallel + serial** (like Pedalboard's Mix — route to multiple chains, combine)
- **Keep simple** for v1, add later

### Q5: Master Controls
Where should volume/dry_wet curves live:
- **Per-region** (as now)
- **Global preset level** (affects all regions)
- **Both**

---

## Phase 3: Proposed Format Design

Based on research and common patterns, here's the proposed format:

### Core Concept: **Timeline + Regions + Effects**

```json
{
  "$schema": "./schema.json",
  "name": "my_transition",
  "description": "Human-readable description",

  "timeline": {
    "anchor": "start",
    "duration_seconds": 4.0
  },

  "regions": [
    {
      "name": "intro_filter",
      "range": { "start_seconds": 0, "end_seconds": 4.0 },
      "effects": [...],
      "envelope": {...}
    }
  ]
}
```

### Time Model

**Anchor-relative positioning:**
- `"anchor": "start"` — time 0 is the beginning of the file
- `"anchor": "end"` — time 0 is the end of the file, negative values go backward

**Range specification:**
```json
"range": { "start_seconds": 0, "end_seconds": 4.0 }       // First 4 seconds
"range": { "start_seconds": -5.0, "end_seconds": 0 }     // Last 5 seconds
"range": { "start_seconds": 30, "end_seconds": 35 }      // Middle section (30-35s)
```

### Effect Definition

**Static parameters + automation separated:**
```json
{
  "type": "LowpassFilter",
  "params": {
    "resonance_db": 1.0
  },
  "automation": {
    "cutoff_hz": {
      "from": 400,
      "to": 20000,
      "curve": "exponential"
    }
  }
}
```

Automation is **percentage-based** (0-100% of region duration). This makes presets duration-independent.

### Region Envelope

Master controls per region:

```json
"envelope": {
  "volume": {
    "from": 0.0,
    "to": 1.0,
    "curve": "ease_out"
  },
  "blend": {
    "from": 0.0,
    "to": 1.0,
    "curve": "linear"
  }
}
```

- `volume` — output level
- `blend` — dry/wet crossfade (0 = dry, 1 = wet)

### Multiple Regions

```json
"regions": [
  {
    "name": "intro_swell",
    "range": { "start_seconds": 0, "end_seconds": 2.0 },
    "effects": [...]
  },
  {
    "name": "outro_fade",
    "range": { "start_seconds": -5.0, "end_seconds": 0 },
    "effects": [...]
  }
]
```

Regions can overlap — they're mixed additively.

---

## Comparison: Current vs Proposed

| Aspect | Current | Proposed |
|--------|---------|----------|
| Region designation | `"region": "head"` | `"anchor": "start"` + explicit range |
| Time specification | Implied by head/tail | Explicit `start_seconds`/`end_seconds`, negative = from end |
| Automation timing | `start`/`end` relative to region | `from`/`to` with percentage-based `delay_percent` |
| Reverse reverb | `processing.mode` + `pad_seconds` | Explicit `swell` block with clear properties |
| Multiple regions | Not supported | Array of regions (parallel, additive) |
| Param types | Mixed in `params` and `automation` | Cleanly separated: static vs animated |
| Naming | Inconsistent | All snake_case |

---

## Migration Path

1. **v1.1**: Add new format support, keep old format working
2. **v1.2**: Migrate presets to new format
3. **v2.0**: Remove old format support

Old format can be auto-converted:
- `region: "head"` → `anchor: "start"`, `range: { start_seconds: 0, end_seconds: duration }`
- `region: "tail"` → `anchor: "end"`, `range: { start_seconds: -duration, end_seconds: 0 }`
- `automation.param.start/end` → `from`/`to`

---

## User Feedback (Phase 2 Answers)

1. **Negative time** — Yes, keep it. Smart approach.
2. **Keyframes** — Two points + curve is enough. No need for arbitrary keyframe arrays.
3. **Percentage-based** — Automation uses 0.0-1.0 percentage within the range, not absolute time.
4. **Automation delay** — Support offset/delay, e.g., "automation starts at 10% into range"
5. **Parallel chains** — Multiple regions work in parallel (additive), each with serial effects.
6. **Swell clarity** — All swell properties must be explicit and obvious.

---

## Refined Format (v2)

Based on feedback, here's the refined design:

### Naming Convention

**All keys use snake_case** for consistency with:
- Python codebase
- Pedalboard parameter names (`cutoff_frequency_hz`, `room_size`)
- Existing presets

### Automation Model

**Percentage-based with optional delay:**
```json
"automation": {
  "cutoff_hz": {
    "from": 400,
    "to": 20000,
    "curve": "exponential",
    "delay_percent": 0.1
  }
}
```

- `from` / `to` — start and end values
- `curve` — interpolation type
- `delay_percent` — optional, percentage (0.0-1.0) of range before automation starts
  - With `delay_percent: 0.1`, the value stays at `from` for first 10%, then animates over remaining 90%

### Region Model

**Parallel regions with serial effects:**
```json
"regions": [
  {
    "name": "filter_sweep",
    "range": { "start_seconds": 0, "end_seconds": 3.0 },
    "effects": [
      { "type": "LowpassFilter", ... },
      { "type": "Reverb", ... }
    ]
  },
  {
    "name": "pitch_bend",
    "range": { "start_seconds": 1.0, "end_seconds": 3.0 },
    "effects": [
      { "type": "PitchShift", ... }
    ]
  }
]
```

- Effects within a region are **serial** (chain)
- Regions are **parallel** (mixed additively)
- Overlapping regions stack their outputs

### Swell Model (Crystal Clear)

**All properties explicit:**
```json
{
  "name": "shimmer_swell",
  "range": { "start_seconds": 0, "end_seconds": 2.0 },

  "swell": {
    "source": "region_audio",
    "effect": {
      "plugin": "ValhallaShimmer",
      "params": { "wet_dry": 1.0, "size": 0.8 }
    },
    "capture_seconds": 10.0,
    "placement": "before",
    "fade_in": {
      "from": 0.0,
      "to": 1.0,
      "curve": "ease_out"
    }
  }
}
```

**Swell properties explained:**
| Property | Description |
|----------|-------------|
| `source` | What audio to process (`"region_audio"` = the audio in this range) |
| `effect` | The reverb/delay plugin to apply |
| `capture_seconds` | How long to let the effect tail ring out |
| `placement` | Where to put the result: `"before"` (swell leads in) or `"after"` (tail rings out) |
| `fade_in` | Volume envelope applied to the swell |

**How it works (step by step):**
1. Take `source` audio from the region's range
2. Apply `effect` (100% wet reverb)
3. Record for `capture_seconds` to get the full tail
4. Reverse the result (tail becomes swell)
5. Place it `before` the original (or `after` for decay trails)
6. Apply `fade_in` envelope to the swell
7. Original audio plays clean after the swell

### Complete Refined Example: Shimmer Emerge

```json
{
  "$schema": "./schema.json",
  "name": "shimmer_emerge",
  "description": "Ethereal shimmer swell fades in before the track starts",

  "timeline": {
    "anchor": "start",
    "duration_seconds": 2.0
  },

  "regions": [
    {
      "name": "shimmer_swell",
      "range": { "start_seconds": 0, "end_seconds": 2.0 },

      "swell": {
        "source": "region_audio",
        "effect": {
          "plugin": "ValhallaShimmer",
          "params": {
            "wet_dry": 1.0,
            "size": 0.8,
            "feedback": 0.7
          }
        },
        "capture_seconds": 10.0,
        "placement": "before",
        "fade_in": {
          "from": 0.0,
          "to": 1.0,
          "curve": "ease_out"
        }
      }
    }
  ]
}
```

**Reading this preset:**
- Applies to the **start** of the file
- Affects the first **2 seconds**
- Creates a **swell** by:
  - Taking the first 2s of audio
  - Running it through **ValhallaShimmer** (100% wet)
  - Capturing **10 seconds** of reverb tail
  - Placing the reversed result **before** the original
  - Fading it in from **0% to 100%** with an **ease_out** curve

### Complete Refined Example: Tape Stop

```json
{
  "$schema": "./schema.json",
  "name": "tape_stop",
  "description": "Classic tape slowdown — pitch drops, filter closes, fades out",

  "timeline": {
    "anchor": "end",
    "duration_seconds": 3.0
  },

  "regions": [
    {
      "name": "slowdown",
      "range": { "start_seconds": -3.0, "end_seconds": 0 },

      "effects": [
        {
          "type": "PitchShift",
          "automation": {
            "semitones": {
              "from": 0,
              "to": -24,
              "curve": "exponential"
            }
          }
        },
        {
          "type": "LowpassFilter",
          "automation": {
            "cutoff_hz": {
              "from": 20000,
              "to": 200,
              "curve": "exponential"
            }
          }
        }
      ],

      "envelope": {
        "volume": {
          "from": 1.0,
          "to": 0.0,
          "curve": "linear"
        }
      }
    }
  ]
}
```

### Example with Automation Delay

```json
{
  "name": "delayed_filter",
  "range": { "start_seconds": 0, "end_seconds": 4.0 },

  "effects": [
    {
      "type": "Reverb",
      "params": { "room_size": 0.8, "wet_level": 0.5 }
    },
    {
      "type": "LowpassFilter",
      "automation": {
        "cutoff_hz": {
          "from": 500,
          "to": 20000,
          "curve": "exponential",
          "delay_percent": 0.25
        }
      }
    }
  ]
}
```

**What happens:**
- Reverb is static (always 50% wet, room 0.8)
- Filter stays at 500Hz for first 25% of the range (1 second)
- Then filter sweeps 500→20000Hz over the remaining 75% (3 seconds)

---

## Format Summary

```
preset
├── timeline
│   ├── anchor: "start" | "end"
│   └── duration_seconds: number
│
└── regions[] (parallel, mixed additively)
    ├── name: string
    ├── range: { start_seconds, end_seconds } (negative = from end)
    │
    ├── effects[] (serial chain)
    │   ├── type | plugin
    │   ├── params: { static values }
    │   └── automation: { param: { from, to, curve, delay_percent? } }
    │
    ├── swell? (for reverse reverb effects)
    │   ├── source: "region_audio"
    │   ├── effect: { plugin/type, params }
    │   ├── capture_seconds: number
    │   ├── placement: "before" | "after"
    │   └── fade_in: { from, to, curve }
    │
    └── envelope? (master controls for region)
        ├── volume: { from, to, curve, delay_percent? }
        └── blend: { from, to, curve, delay_percent? }
```

---

## Sources

- [DAWproject Format (Bitwig)](https://github.com/bitwig/dawproject) — XML-based DAW exchange format
- [Tone.js Envelope](https://github.com/Tonejs/Tone.js/wiki/Envelope) — ADSR model with curve types
- [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html) — afade syntax and curve options
- [Auphonic API](https://auphonic.com/help/api/details.html) — JSON audio processing API
- [Pedalboard Documentation](https://spotify.github.io/pedalboard/) — Effect chain configuration
