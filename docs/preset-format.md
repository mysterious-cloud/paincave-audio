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

Result: sample count is unchanged. Boundary blending combines original and processed samples at the same positions; it does not overlap adjacent timeline sections. `capture_seconds` is invalid in effect mode.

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

Result: track grows by exactly the captured sample count. Replacement blends at the same source positions without shortening the track. Known issue (head target): the exit blend fades the region's last `crossfade_ms` back in after the tail, so that audio is heard twice.

## Fade Semantics by Mode

- **effect**: applied over entire processed section
- **swell**: applied over entire swell (post-reverse, post-trim)
- **decay**: applied to tail portion only (capture section, not source)

## Preset Chaining

Multiple presets are applied via CLI: `--preset phaser_head,shimmer_emerge`

The engine tracks the source head offset in samples. Each head swell adds its inserted length **minus the actual clamped overlap**; later head effects therefore reach the correct source position. Tail presets operate on the evolving tail. Durations are quantized to sample counts; sub-sample durations are rejected.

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

## Validation and output safety (2026-09-14)

Every effect must choose exactly one of `type`, `plugin` or `path`. Presets must contain finite numeric values. Explicit plugin `params` that cannot be set, plugin `params` or `automation` names the plugin does not expose, non-finite audio or a plugin that changes frame/channel count abort processing. Registry defaults are best effort: a default whose type does not match the plugin parameter (the registry stores raw values such as `bypass` 0.0 or `program` 0.0), or that the plugin rejects, is skipped with a stderr warning. A float default is applied as stored. Scanned defaults are the normalized `raw_value` and are applied as plugin units, so they are wrong where the range isn't 0–1 (e.g. ValhallaSupermassive `mix`, 0–100; no shipped preset uses it); hand-edited defaults may already be in plugin units. Variable-latency plugins that cannot satisfy this contract are not silently compensated, so `PitchShift`, `Resample`, `MP3Compressor` and `GSMFullRateCompressor` are not built-in types.

Source WAVs and prior output files are never overwritten. Float32 derived WAVs retain headroom rather than clipping into implicit PCM16 output. A create-only JSON sidecar records exact sample counts/offsets, resolved preset chain and used registry entries, source/output SHA-256, dependency/source-code versions and over-full-scale sample count; nothing reports that count. The float WAV header carries a write timestamp, so identical runs produce different output SHA-256. Validate and listen to derived masters before adopting mastering targets. No normalization is applied.
