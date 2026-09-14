# Preset Format v3 — Mode-Based Processing

Presets are flat JSON files defining audio transitions. Each preset targets one end of the track (head or tail) and uses one of three processing modes.

## Structure

```json
{
  "name": "preset_name",
  "description": "Human-readable description",
  "target": "head | tail",
  "duration": 4.0,
  "mode": "effect | swell | decay",
  "capture_seconds": 10.0,
  "effects": [ ... ],
  "fade": { "from": -40, "to": 0, "curve": "ease_out" },
  "crossfade_ms": 20
}
```

## Fields

| Field | Required | Default | Description |
|-------|----------|---------|-------------|
| `name` | Yes | — | Unique preset identifier (`^[a-z][a-z0-9_]*$`) |
| `description` | No | — | Human-readable description |
| `target` | Yes | — | `"head"` (first N seconds) or `"tail"` (last N seconds) |
| `duration` | Yes | — | Seconds to extract from target end |
| `mode` | No | `"effect"` | Processing mode |
| `capture_seconds` | swell/decay | — | Seconds of silence to append for reverb/delay tail capture |
| `effects` | Yes | — | Effects chain, applied serially (see Effects Format) |
| `fade` | No | — | Volume envelope in dB applied to output |
| `crossfade_ms` | No | `20` | Crossfade at boundaries to prevent clicks |

## Processing Modes

### `effect` (default) — In-place processing

1. Extract target section
2. Process through effects chain with automation
3. Apply fade envelope
4. Crossfade at boundaries
5. Replace target section in-place

Result: track is shorter by `crossfade_ms` at each crossfaded boundary (one at file start/end; two for a head preset chained after a swell).

### `swell` — Reverse reverb build

1. Extract target section
2. Append `capture_seconds` of silence
3. Process through effects chain (e.g., 100% wet reverb)
4. Reverse entire result
5. Trim `duration` seconds from end (removes reversed source)
6. Apply fade envelope (shapes swell volume)
7. Insert before target section with crossfade

Result: track grows by `capture_seconds` minus `crossfade_ms`. Swell builds from silence into clean track.

### `decay` — Reverb/effect tail

1. Extract target section
2. Append `capture_seconds` of silence
3. Process through effects chain
4. Apply fade to tail portion only (after source section ends)
5. Crossfade into the processed section (tail target) or out of it into the rest of the track (head target)

Result: track grows by `capture_seconds` minus `crossfade_ms`. Original ending transitions into reverb tail.

## Fade Semantics by Mode

- **effect**: applied over entire processed section
- **swell**: applied over entire swell (post-reverse, post-trim)
- **decay**: applied to tail portion only (capture section, not source)

## Preset Chaining

Multiple presets are applied via CLI: `--preset phaser_head,shimmer_emerge`

The engine tracks a `head_offset` (samples prepended by swells) so each preset's `target` references original file positions. It advances by the full swell length, but the swell's crossfade overlaps the track by `crossfade_ms`, so a head preset chained after a swell starts `crossfade_ms` late. Tail presets always work from the end, naturally unaffected by head prepends.

## Effects Format

```json
{
  "type": "Phaser",
  "params": { "depth": 1.0, "feedback": 0.5 },
  "automation": {
    "rate_hz": { "from": 4.0, "to": 0.5, "curve": "exponential" }
  }
}
```

Use `"type"` for built-in Pedalboard effects, `"plugin"` for VST registry short names, or `"path"` for direct plugin paths.

## Envelope Format

```json
{ "from": -40, "to": 0, "curve": "ease_out", "start_percent": 0, "end_percent": 1.0 }
```

Curves: `linear`, `exponential`, `logarithmic`, `s_curve`, `ease_in`, `ease_out`, `ease_in_out`, `step`.
