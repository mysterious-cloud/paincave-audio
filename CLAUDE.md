@README.md

# AI rules — paincave-audio

**PARKED — not used by the Pain Cave product.** Do not start, propose or expand work in this repo unless the owner explicitly asks. See README → Status.

Project-wide rules, architecture and plans: ../paincave/CLAUDE.md, ../paincave/docs/

## Presets are data, not code

- A new transition is a new `presets/*.json` file (`bin/transition new`), not new Python.
- Adding or changing a preset field: update `presets/schema.json` and `docs/preset-format.md` in the same change. Templates in `src/templates.py` must keep validating.
- Effect entries use one of `type` (built-in, must be in `BUILTIN_EFFECTS` in `src/effects.py`), `plugin` (VST registry short name) or `path` (direct plugin path).

## VST registry

- `vst-registry.json` is machine-local and gitignored. Never commit it.
- `vst scan` only lists directories. Parameter inspection runs in a subprocess (`vst show` or first use), so a plugin that crashes on load gets marked with an error. Processing loads plugins in-process, and `path` effects skip inspection.
- Registry `default` values are applied before preset `params`. Check them when a VST sounds wrong. Defaults that don't match the plugin parameter's type, or that the plugin rejects, are skipped with a warning. Invalid preset `params`, and `params`/`automation` names the plugin doesn't expose, abort (plugins would otherwise store a typo as a no-op attribute).

## Code

- Flat `src/` modules, no packages or `__init__.py`. Tests import modules directly (`pythonpath = ["src"]`).
- `src/cli.py` imports inside command handlers so `--help` stays fast. Keep it that way.
- WAV in, WAV out. Encoding, hashing and peaks belong to paincave-analysis.
- Never write audio or scratch files into the repo. Tests use in-memory arrays or `tmp_path`.

## Verify

- After any change: `uv run pytest -q`.
- For processing changes, also run `bin/transition apply` on a real WAV and listen before calling it done.
