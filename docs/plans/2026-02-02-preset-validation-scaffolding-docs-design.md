# Preset Validation, Scaffolding, and Doc Fixes

Date: 2026-02-02

## Overview

Four focused changes to improve preset authoring safety, developer experience, and documentation accuracy.

## 1. Preset Schema Validation

**Goal:** Fail fast on malformed presets instead of producing wrong audio silently.

**Approach:**
- Add `jsonschema` dependency to `pyproject.toml`
- Add `validate_preset(preset_dict)` function to `presets.py` that loads `presets/schema.json` and validates against it
- Call `validate_preset()` from `load_preset()` after loading JSON
- On failure: raise `ValueError` with the jsonschema error message (includes field path and reason)

**Files:** `presets.py`, `pyproject.toml`

## 2. Preset Scaffolding CLI

**Goal:** Generate starter presets from built-in templates so users don't write JSON from scratch.

**Command:** `uv run src/cli.py new <name> [--template <type>]`

**Templates** (hardcoded in `src/templates.py`):
- `blank` (default) — minimal skeleton: metadata, empty effects, volume envelope
- `head_fade` — head transition with volume fade-in and Reverb
- `tail_fade` — tail transition with volume fade-out and Reverb

**Behavior:**
- Writes to `presets/<name>.json`
- Sets `name` and `id` fields from the argument
- Errors if file already exists
- Validates generated preset against schema before writing
- Prints file path on success

**Files:** new `src/templates.py`, `cli.py`

## 3. Documentation Corrections

**Goal:** Fix CLI command references and remove documentation for unimplemented features.

**Changes:**
- Replace all `transition <cmd>` with `uv run src/cli.py <cmd>` (~30 occurrences)
- Remove `vst export` documentation (not implemented, not planned)
- Update `new` command docs to match template-based design (not `--region` flag)
- Scan for other inaccuracies

**Files:** `docs/audio-transitions.md`

## 4. Exclude VST Registry from Git

**Goal:** Stop tracking machine-specific plugin index.

**Changes:**
- Add `vst-registry.json` to `.gitignore`
- `git rm --cached vst-registry.json` to untrack without deleting local copy

**Files:** `.gitignore`

## Decisions Made

- **Chunking changes dropped.** Current 512-sample block-based automation is standard (matches DAW behavior). No audible artifacts at this resolution.
- **Hard error on validation failure.** No lenient mode.
- **Built-in templates only.** No `--from` flag to clone existing presets.
- **Output to presets/ directory.** Immediately usable.
- **CLI name stays `uv run src/cli.py`.** No script alias.
- **Sequential batch processing kept.** No parallelization.
- **Registry stays at project root.** Not moved to `~/.paincave/`.
