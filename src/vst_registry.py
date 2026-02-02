"""VST/AU plugin registry — lazy parameter discovery."""

import json
import subprocess
import sys
import tempfile
import textwrap
from datetime import datetime, timezone
from pathlib import Path

REGISTRY_PATH = Path(__file__).parent.parent / "vst-registry.json"

DEFAULT_SCAN_PATHS = [
    Path("/Library/Audio/Plug-Ins/VST3"),
    Path.home() / "Library/Audio/Plug-Ins/VST3",
    Path("/Library/Audio/Plug-Ins/Components"),
    Path.home() / "Library/Audio/Plug-Ins/Components",
]

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "reverb": ["reverb", "room", "hall", "plate", "spring", "space", "verb", "supermassive"],
    "delay": ["delay", "echo", "tape"],
    "distortion": ["distort", "overdrive", "saturate", "fuzz", "crunch", "drive", "dirt"],
    "compressor": ["compress", "limit", "dynamic", "squeeze"],
    "eq": ["eq", "equalizer", "filter", "shelf", "band"],
    "modulation": ["chorus", "flanger", "phaser", "tremolo", "vibrato", "mod"],
    "utility": ["gain", "width", "stereo", "mono", "utility", "tool", "meter"],
}

# Subprocess script — writes JSON to temp file to avoid stdout pollution from plugins
_INSPECT_SCRIPT = textwrap.dedent("""\
    import json, sys
    from pedalboard import load_plugin
    path, out_file = sys.argv[1], sys.argv[2]
    plugin = load_plugin(path)
    result = {"is_instrument": bool(getattr(plugin, "is_instrument", False))}
    if not result["is_instrument"]:
        params = {}
        for name, param in plugin.parameters.items():
            params[name] = {
                "min": getattr(param, "min_value", 0.0),
                "max": getattr(param, "max_value", 1.0),
                "default": param.raw_value,
            }
        result["parameters"] = params
    with open(out_file, "w") as f:
        json.dump(result, f)
""")


def _guess_category(name: str) -> str:
    name_lower = name.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in name_lower for kw in keywords):
            return category
    return "other"


class VSTRegistry:
    def __init__(self):
        self.version = "1.0"
        self.indexed_at: str | None = None
        self.plugins: dict[str, dict] = {}

    @classmethod
    def load(cls, path: Path | None = None) -> "VSTRegistry":
        path = path or REGISTRY_PATH
        if not path.exists():
            raise FileNotFoundError(
                f"VST registry not found at {path}. Run 'uv run src/cli.py vst scan' first."
            )
        with open(path) as f:
            data = json.load(f)
        reg = cls()
        reg.version = data.get("version", "1.0")
        reg.indexed_at = data.get("indexed_at")
        reg.plugins = data.get("plugins", {})
        return reg

    @classmethod
    def load_or_empty(cls, path: Path | None = None) -> "VSTRegistry":
        try:
            return cls.load(path)
        except FileNotFoundError:
            return cls()

    def save(self, path: Path | None = None):
        path = path or REGISTRY_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump({
                "version": self.version,
                "indexed_at": self.indexed_at,
                "plugins": self.plugins,
            }, f, indent=2)

    def index(self, additional_paths: list[Path] | None = None):
        """Fast directory listing — no plugin loading. Just names and paths."""
        paths = list(DEFAULT_SCAN_PATHS)
        if additional_paths:
            paths.extend(additional_paths)

        self.indexed_at = datetime.now(timezone.utc).isoformat()
        found = 0

        for scan_path in paths:
            if not scan_path.exists():
                continue
            for ext, ptype in [("*.vst3", "vst3"), ("*.component", "audio_unit")]:
                for plugin_path in sorted(scan_path.glob(ext)):
                    name = plugin_path.stem
                    if name in self.plugins:
                        continue
                    self.plugins[name] = {
                        "path": str(plugin_path),
                        "type": ptype,
                        "category": _guess_category(name),
                    }
                    found += 1

        self.save()
        return found

    def inspect(self, name: str) -> dict:
        """Load a single plugin in a subprocess, get parameters. Updates registry."""
        plugin = self.plugins.get(name)
        if plugin is None:
            raise KeyError(f"Plugin '{name}' not in registry. Run 'vst scan' to index.")

        print(f"  Inspecting: {name}...", end=" ", flush=True)
        with tempfile.NamedTemporaryFile(mode="r", suffix=".json", delete=True) as tmp:
            try:
                result = subprocess.run(
                    [sys.executable, "-c", _INSPECT_SCRIPT, plugin["path"], tmp.name],
                    capture_output=True, text=True, timeout=30,
                )
                if result.returncode != 0:
                    error = "crashed (segfault)" if result.returncode < 0 else f"exit {result.returncode}"
                    plugin["error"] = error
                    print(f"FAILED: {error}")
                    self.save()
                    return plugin

                data = json.load(tmp)
                if data.get("is_instrument"):
                    plugin["instrument"] = True
                    plugin.pop("parameters", None)
                    plugin.pop("error", None)
                    print("instrument (not an effect)")
                else:
                    plugin["parameters"] = data["parameters"]
                    plugin.pop("instrument", None)
                    plugin.pop("error", None)
                    print(f"OK ({len(data['parameters'])} params)")

            except subprocess.TimeoutExpired:
                plugin["error"] = "timeout (30s)"
                print("FAILED: timeout")
            except Exception as e:
                plugin["error"] = str(e)
                print(f"FAILED: {e}")

        self.save()
        return plugin

    def get(self, name: str) -> dict | None:
        return self.plugins.get(name)

    def resolve(self, name: str) -> str:
        """Resolve plugin name to path. Inspects on first use if needed."""
        plugin = self.get(name)
        if plugin is None:
            raise KeyError(f"Plugin '{name}' not in registry")
        if plugin.get("instrument"):
            raise ValueError(f"Plugin '{name}' is an instrument, not an effect")
        if plugin.get("error"):
            raise ValueError(f"Plugin '{name}' failed to load: {plugin['error']}")
        # Lazy inspect: if no parameters yet, inspect now
        if "parameters" not in plugin and "instrument" not in plugin:
            self.inspect(name)
            plugin = self.plugins[name]
            if plugin.get("instrument"):
                raise ValueError(f"Plugin '{name}' is an instrument, not an effect")
            if plugin.get("error"):
                raise ValueError(f"Plugin '{name}' failed to load: {plugin['error']}")
        return plugin["path"]

    def search(self, query: str | None = None, category: str | None = None,
               has_parameter: str | None = None) -> list[str]:
        results = []
        for name, info in self.plugins.items():
            if info.get("error") or info.get("instrument"):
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
        categories: dict[str, list[str]] = {}
        for name, info in self.plugins.items():
            if info.get("error") or info.get("instrument"):
                continue
            cat = info.get("category", "other")
            categories.setdefault(cat, []).append(name)
        return {k: sorted(v) for k, v in sorted(categories.items())}
