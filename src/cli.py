#!/usr/bin/env python3
"""Pain Cave Audio Transitions — CLI entry point."""

import argparse
import sys
from pathlib import Path


def cmd_apply(args):
    from presets import load_preset, is_v2_preset

    input_path = Path(args.input)

    # Handle --presets for v2 preset chaining
    if args.presets:
        from core_v2 import apply_transition_v2

        preset_names = [p.strip() for p in args.presets.split(",")]

        if args.output:
            output_path = Path(args.output)
        else:
            suffix = preset_names[0].replace("/", "_")
            output_path = input_path.parent / f"{input_path.stem}_{suffix}{input_path.suffix}"

        # Load and check all presets are v2
        presets = [load_preset(name) for name in preset_names]
        if not all(is_v2_preset(p) for p in presets):
            print("Error: --presets only works with v2 format presets (with 'regions' array)")
            sys.exit(1)

        apply_transition_v2(
            input_path=input_path,
            output_path=output_path,
            presets=presets,
        )
        return

    # Standard v1 apply
    from core import apply_transition

    if args.output:
        output_path = Path(args.output)
    else:
        suffix = args.preset or args.head or args.tail or "processed"
        # Strip path separators from preset name for safe filenames
        suffix = Path(suffix).stem if "/" in suffix or "\\" in suffix else suffix
        output_path = input_path.parent / f"{input_path.stem}_{suffix}{input_path.suffix}"

    apply_transition(
        input_path=input_path,
        output_path=output_path,
        preset=args.preset,
        head=args.head,
        tail=args.tail,
        duration=args.duration,
        head_duration=args.head_duration,
        tail_duration=args.tail_duration,
        chunk_override=args.chunk_size,
    )


def cmd_list(args):
    from presets import list_presets

    all_presets = list_presets()
    head = [p for p in all_presets if p["region"] == "head"]
    tail = [p for p in all_presets if p["region"] == "tail"]
    v2 = [p for p in all_presets if p["version"] == 2]

    if head:
        print("\nHEAD TRANSITIONS (intros):")
        for p in head:
            print(f"  {p['name']:28} {p['description']} ({p['default_duration']}s)")

    if tail:
        print("\nTAIL TRANSITIONS (outros):")
        for p in tail:
            print(f"  {p['name']:28} {p['description']} ({p['default_duration']}s)")

    if v2:
        print("\nV2 PRESETS (use --presets flag):")
        for p in v2:
            print(f"  {p['name']:28} {p['description']}")

    if not head and not tail and not v2:
        print("No presets found.")


def cmd_batch(args):
    from core import apply_transition

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output) if args.output else input_dir / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    wav_files = sorted(input_dir.glob("*.wav"))
    if not wav_files:
        print(f"No WAV files found in {input_dir}")
        return

    print(f"Processing {len(wav_files)} files...")
    for wav in wav_files:
        out_path = output_dir / wav.name
        try:
            apply_transition(
                input_path=wav,
                output_path=out_path,
                preset=args.preset,
                head=args.head,
                tail=args.tail,
                duration=args.duration,
                chunk_override=args.chunk_size,
            )
        except Exception as e:
            print(f"  ERROR on {wav.name}: {e}")

    print(f"\nDone! Output: {output_dir}")


def cmd_new(args):
    import json
    import re
    from presets import PRESETS_DIR, validate_preset
    from templates import scaffold_preset

    name = args.name
    if not re.match(r"^[a-z][a-z0-9_]*$", name):
        print(f"Invalid preset name '{name}'. Use lowercase letters, numbers, underscores.")
        sys.exit(1)

    output_path = PRESETS_DIR / f"{name}.json"
    if output_path.exists():
        print(f"Preset already exists: {output_path}")
        sys.exit(1)

    preset = scaffold_preset(name, args.template)
    validate_preset(preset)

    with open(output_path, "w") as f:
        json.dump(preset, f, indent=2)
        f.write("\n")

    print(f"Created {output_path}")
    print(f"Template: {args.template}")
    print(f"Edit the file to customize your transition.")


def cmd_vst_scan(args):
    from vst_registry import VSTRegistry

    registry = VSTRegistry.load_or_empty()
    print("Indexing plugin directories...")
    count = registry.index()

    total = len(registry.plugins)
    inspected = sum(1 for p in registry.plugins.values() if "parameters" in p)
    print(f"\nRegistry: {total} plugins indexed, {inspected} inspected")
    print("Use 'vst show <name>' to inspect a plugin's parameters.")


def cmd_vst_list(args):
    from vst_registry import VSTRegistry

    registry = VSTRegistry.load()

    if args.all:
        # Show everything including uninspected and instruments
        for name in sorted(registry.plugins):
            info = registry.plugins[name]
            if info.get("instrument"):
                status = "instrument"
            elif "parameters" in info:
                status = f"{len(info['parameters'])} params"
            else:
                status = "not inspected"
            print(f"  {name:30} {status:>16}   {info.get('type', '?')}")
    else:
        # Show only inspected effects, grouped by category
        categories = registry.list_by_category()
        if not categories:
            print("No inspected effects yet. Use 'vst show <name>' to inspect a plugin.")
            return
        for category, plugins in categories.items():
            print(f"\n{category.upper()}")
            for name in plugins:
                info = registry.plugins[name]
                param_count = len(info.get("parameters", {}))
                print(f"  {name:30} {param_count:3} params")


def cmd_vst_show(args):
    from vst_registry import VSTRegistry

    registry = VSTRegistry.load()
    info = registry.get(args.name)

    if info is None:
        print(f"Plugin '{args.name}' not found in registry.")
        sys.exit(1)

    # Lazy inspect if not yet loaded
    if "parameters" not in info and "instrument" not in info:
        info = registry.inspect(args.name)

    if info.get("instrument"):
        print(f"'{args.name}' is an instrument, not an effect.")
        sys.exit(0)

    if info.get("error"):
        print(f"Plugin '{args.name}' failed to load: {info['error']}")
        sys.exit(1)

    print(f"\n{args.name}")
    print("=" * len(args.name))
    print(f"Path: {info['path']}")
    print(f"Type: {info['type']}")
    print(f"Category: {info.get('category', 'other')}")

    params = info.get("parameters", {})
    print(f"\nParameters ({len(params)}):\n")
    print(f"  {'Name':<28} {'Min':>8}  {'Max':>8}  {'Default':>8}")
    print(f"  {'-'*28} {'-'*8}  {'-'*8}  {'-'*8}")
    for pname, pinfo in sorted(params.items()):
        pmin = f"{pinfo.get('min', '?')}"
        pmax = f"{pinfo.get('max', '?')}"
        pdef = f"{pinfo.get('default', '?')}"
        print(f"  {pname:<28} {pmin:>8}  {pmax:>8}  {pdef:>8}")


def cmd_vst_search(args):
    from vst_registry import VSTRegistry

    registry = VSTRegistry.load()
    results = registry.search(query=args.query, has_parameter=args.param)

    if not results:
        print("No plugins found.")
        return

    for name in results:
        info = registry.plugins[name]
        if args.param:
            pinfo = info["parameters"].get(args.param, {})
            print(f"  {name}.{args.param:<20} {pinfo.get('min', '?')} – {pinfo.get('max', '?')}")
        else:
            print(f"  {name:30} ({info.get('category', 'other')})")


def main():
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Pain Cave Audio Transitions",
    )
    sub = parser.add_subparsers(dest="command")

    # apply
    p_apply = sub.add_parser("apply", help="Apply transition(s) to an audio file")
    p_apply.add_argument("input", help="Input WAV file")
    p_apply.add_argument("preset", nargs="?", help="Preset name or path (v1)")
    p_apply.add_argument("--presets", help="Comma-separated v2 preset names to chain (e.g., 'v2/shimmer_emerge,v2/phaser_tail')")
    p_apply.add_argument("--head", help="Head transition preset (v1)")
    p_apply.add_argument("--tail", help="Tail transition preset (v1)")
    p_apply.add_argument("-o", "--output", help="Output WAV file")
    p_apply.add_argument("--duration", type=float, help="Override duration (seconds)")
    p_apply.add_argument("--head-duration", type=float, help="Head transition duration")
    p_apply.add_argument("--tail-duration", type=float, help="Tail transition duration")
    p_apply.add_argument("--chunk-size", type=int, help="Automation chunk size in samples (64–4096)")
    p_apply.set_defaults(func=cmd_apply)

    # list
    p_list = sub.add_parser("list", help="List available presets")
    p_list.set_defaults(func=cmd_list)

    # batch
    p_batch = sub.add_parser("batch", help="Apply transition to all WAVs in a directory")
    p_batch.add_argument("input_dir", help="Input directory")
    p_batch.add_argument("preset", nargs="?", help="Preset name or path")
    p_batch.add_argument("--head", help="Head transition preset")
    p_batch.add_argument("--tail", help="Tail transition preset")
    p_batch.add_argument("-o", "--output", help="Output directory")
    p_batch.add_argument("--duration", type=float, help="Override duration (seconds)")
    p_batch.add_argument("--chunk-size", type=int, help="Automation chunk size in samples")
    p_batch.set_defaults(func=cmd_batch)

    # new
    p_new = sub.add_parser("new", help="Create a new preset from a template")
    p_new.add_argument("name", help="Preset name (lowercase, underscores)")
    p_new.add_argument(
        "--template",
        default="blank",
        choices=["blank", "head_fade", "tail_fade"],
        help="Template to start from (default: blank)",
    )
    p_new.set_defaults(func=cmd_new)

    # vst
    p_vst = sub.add_parser("vst", help="VST plugin registry")
    vst_sub = p_vst.add_subparsers(dest="vst_command")

    p_vst_scan = vst_sub.add_parser("scan", help="Index VST/AU plugin directories (fast, no loading)")
    p_vst_scan.set_defaults(func=cmd_vst_scan)

    p_vst_list = vst_sub.add_parser("list", help="List registered plugins")
    p_vst_list.add_argument("--all", action="store_true", help="Show all including uninspected and instruments")
    p_vst_list.set_defaults(func=cmd_vst_list)

    p_vst_show = vst_sub.add_parser("show", help="Show plugin parameters")
    p_vst_show.add_argument("name", help="Plugin short name")
    p_vst_show.set_defaults(func=cmd_vst_show)

    p_vst_search = vst_sub.add_parser("search", help="Search plugins")
    p_vst_search.add_argument("query", nargs="?", help="Search in name")
    p_vst_search.add_argument("--param", help="Find plugins with this parameter")
    p_vst_search.set_defaults(func=cmd_vst_search)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
