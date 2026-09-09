# Pain Cave Audio

Audio processing toolkit for Pain Cave — applies transitions, effects, and automation to SUNO-generated workout tracks using Spotify's Pedalboard.

## Philosophy

- **Ship fast, no slop.** Every preset and parameter choice is intentional.
- **Brief code.** Fewer lines without sacrificing clarity.
- **JSON-first.** Transitions are data, not code. Presets are declarative.
- **VST as first-class.** Registry system for short names, lazy inspection, user-configurable defaults.
- **Zero warnings, zero errors.** Verify before committing.
- **Reuse, don't reinvent.** Check existing presets and modules before building new ones.

## Tech Stack

- **Runtime:** Python 3.11+ via uv
- **Audio Engine:** Spotify Pedalboard (built-in effects + VST3/AU)
- **Numerics:** NumPy, SoundFile
- **CLI:** argparse (no external deps)
- **Plugin Support:** VST3 and Audio Unit (macOS)

## Project Structure

```
src/           # Source modules (flat layout)
presets/       # JSON transition presets + schema
bin/           # CLI wrapper scripts
docs/          # Specs and standards
tests/         # pytest tests
```

## How It Works

1. Presets define a target (head/tail), duration, mode, and effects chain
2. Audio is processed in chunks (default 512 samples) with per-chunk parameter updates
3. Three modes: `effect` (in-place), `swell` (reverse reverb build), `decay` (reverb tail)
4. `fade` envelope shapes output volume (dB values compiled to gain)
5. `capture_seconds` adds silence for reverb swell (head) or decay (tail)
6. Preset chaining tracks `head_offset` so each preset references original positions

## Environment Variables

- `PAINCAVE_TRACKS_DIR` — Default tracks directory. CLI args override.

## Conventions

- Flat `src/` layout, no packages or `__init__.py`
- Presets are self-contained JSON — no code references
- VST registry stores user-edited defaults that are applied on load
- WAV in, WAV out. Encoding to M4A is a separate step.
- All CLI commands use argparse subcommands
- Lazy imports in CLI command handlers for fast startup

## Standards Documents

- [docs/preset-format.md](docs/preset-format.md) — Preset format v3 spec (modes, fields, processing pipelines)
- [docs/audio-processing.md](docs/audio-processing.md) — Pedalboard recipes, built-in effects reference

## Pipeline Context

This project is one step in the Pain Cave track pipeline. See [../paincave/docs/track-pipeline.md](../paincave/docs/track-pipeline.md) for how all projects fit together.

```
suno-download.wav → paincave-audio → paincave-analysis → paincave-thumbnail → Studio UI
```

Sibling projects: `paincave`, `paincave-analysis`, `paincave-thumbnail`, `paincave-tracks` (shared filesystem).

## Running

```bash
bin/transition apply input.wav --preset phaser_head -o output.wav
bin/transition apply input.wav --preset phaser_head,shimmer_emerge -o output.wav
bin/transition batch ./songs/ --preset phaser_tail -o ./processed/
bin/transition list
bin/transition new my_preset --template head_swell
bin/transition vst scan
bin/transition vst list [--all]
bin/transition vst show ValhallaSupermassive
bin/transition vst search reverb
bin/transition vst search --param decay
```

## AI Assistant Guidelines

### Code Generation Rules
- **No slop.** Every generated line must be intentional.
- **Brief is better.** Fewer lines, same clarity.
- **Verify with `uv run`** before considering anything done.
- **No unnecessary abstractions** — this is a CLI tool, not a framework.
- **Presets should be easy to author by hand.**
- When creating new presets, follow the schema in `presets/schema.json`.
- Registry defaults matter — check `vst-registry.json` when debugging VST parameter issues.

### Before Committing Code
1. Zero errors when running
2. Code is formatted
3. Feature manually tested with a real audio file
4. Standards docs reviewed — add, update, or remove as needed

### Communication Style
- Be direct. Skip preamble.
- Propose solutions, don't ask permission for obvious fixes.
- When uncertain, ask one clear question.
