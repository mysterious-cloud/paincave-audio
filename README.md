# paincave-audio

Applies head/tail transitions (effects, reverse-reverb swells, decay tails) to SUNO-generated WAVs using Spotify Pedalboard. Transitions are JSON presets.

## Pipeline role

SUNO → **paincave-audio** → paincave-analysis → paincave-thumbnail

Orchestrated from the main repo: `../paincave/bin/import.sh <wav> --preset <name>` runs this step first (skipped without `--preset`); `../paincave/bin/audio.sh` passes arguments straight to this CLI.

## Status

Active.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```bash
uv sync
```

## Usage

`bin/transition` wraps `uv run python src/cli.py`.

```bash
bin/transition list
bin/transition apply in.wav --preset phaser_head -o out.wav
bin/transition apply in.wav --preset phaser_head,phaser_tail -o out.wav   # chain
bin/transition batch ./songs --preset phaser_tail -o ./processed
bin/transition new my_preset --template head_swell   # blank | head_swell | tail_decay

bin/transition vst scan                 # run first: index plugin dirs into vst-registry.json
bin/transition vst list [--all]
bin/transition vst show ValhallaShimmer # inspects parameters on first view
bin/transition vst search reverb
bin/transition vst search --param wetdry
```

Without `-o`, `apply` writes `<input>_<preset>.wav` next to the input and `batch` writes to `<input_dir>/processed/`. WAV INFO metadata is copied to the output. Output is float32 WAV (headroom retained), plus `<output>.wav.json` with source/output SHA-256, sample counts, source head offset, sample peak/clipping count, resolved presets/plugin registry entries and tool versions/digests. Existing output or provenance paths are rejected, including the input itself. Staged processing failures never overwrite source audio. Batch failures return a nonzero exit status; invalid or unknown preset plugin parameters (including automation names) abort processing (registry defaults that don't fit the plugin are skipped with a warning).

## Presets

`presets/*.json`, validated against `presets/schema.json` on load. Format: [docs/preset-format.md](docs/preset-format.md).

`"plugin"` effects resolve through `vst-registry.json` (machine-local, gitignored). `vst scan` scans `/Library/Audio/Plug-Ins/{VST3,Components}` and the same paths under `~`.

`phaser_*` presets use built-in effects only. `shimmer_emerge` and `shimmer_wash` need the third-party ValhallaShimmer plugin installed and a prior `bin/transition vst scan`.

## Tests

```bash
uv run pytest
```

## Architecture and plans

- [../paincave/docs/architecture.md](../paincave/docs/architecture.md)
- [../paincave/docs/plan.md](../paincave/docs/plan.md)
