#!/usr/bin/env python3
"""Generate an opt-in Bananza ultra-low profile in a separate directory."""
import argparse
import os
import stat
from pathlib import Path
import re
import shutil
import tempfile

PRESETS = {
    "ultra": ("640x360", "128"),
    "extreme": ("512x288", "128"),
}
CHOICES = {
    "10-texture-cap.ini": ("texcap", "128"),
    "40-upscaling.ini": ("up", "sharp"),
    "65-hold-30.ini": ("rate", "game"),
    "70-shadow.ini": ("shadow", "off"),
    "75-terrain-lod.ini": ("lod", "lowest"),
    "80-anti-aliasing.ini": ("aa", "off"),
}

def build(source, output, preset):
    if preset not in PRESETS:
        raise ValueError("Unknown preset: " + str(preset))
    source, output = Path(source), Path(output)
    if source.is_symlink():
        raise ValueError("Symlinked source directory is not supported")
    if output.is_symlink():
        raise ValueError("Symlinked output path is not supported")
    source, output = source.resolve(), output.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("Source and destination must be separate")
    if output.exists():
        raise FileExistsError(output)
    if not source.is_dir():
        raise NotADirectoryError(source)
    def fail_on_walk_error(error):
        raise error

    for directory, dirs, names in os.walk(
        source, followlinks=False, onerror=fail_on_walk_error
    ):
        parent = Path(directory)
        for name in dirs:
            mode = (parent / name).lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError("Symlinks are not supported in game profiles")
            if not stat.S_ISDIR(mode):
                raise ValueError("Game profile directory changed during traversal")
        for name in names:
            mode = (parent / name).lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError("Symlinks are not supported in game profiles")
            if not stat.S_ISREG(mode):
                raise ValueError("Non-regular game profile entry is not supported")
    profile = (source / "profile.ini").read_text(encoding="utf-8")
    folders = re.findall(r"(?m)^folder[ \t]*=[ \t]*([^\n#]*?)[ \t]*(?:#.*)?$", profile)
    if len(folders) != 1 or folders[0].strip() != "bananza":
        raise ValueError("Expected exactly one Bananza folder declaration")
    resolution, texture = PRESETS[preset]
    for key, value in (("render", resolution), ("dynamic_floor", resolution), ("texture_size", texture)):
        pat = r"(?m)^(" + key + r"[ \t]*=[ \t]*)([^\n#]*?)([ \t]*(?:#.*)?)$"
        count = 0

        def replace_setting(match):
            nonlocal count
            count += 1
            return match[1] + value + match[3]

        updated = re.sub(pat, replace_setting, profile)
        if count != 1:
            raise ValueError("Missing or duplicate setting: " + key)
        profile = updated
    changes = {"profile.ini": profile}
    for filename, (group, choice) in CHOICES.items():
        path = source / "patches" / filename
        text = path.read_text(encoding="utf-8")
        pat = r"(?m)^(option[ \t]*=[ \t]*" + group + r":([\w-]+)[ \t]+)(on|off)(\b.*)$"
        selected_count = 0
        enabled_count = 0

        def rewrite_option(match):
            nonlocal selected_count, enabled_count
            selected_count += match[2] == choice
            enabled_count += match[3] == "on"
            return match[1] + ("on" if match[2] == choice else "off") + match[4]

        updated = re.sub(pat, rewrite_option, text)
        if selected_count != 1:
            raise ValueError("Expected exactly one option " + group + ":" + choice)
        if enabled_count != 1:
            raise ValueError("Ambiguous enabled option: " + group)
        text = updated
        changes["patches/" + filename] = text
    # Build in a temporary sibling directory so a failed copy never exposes
    # an incomplete profile at the requested destination.
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bananza-staging-", dir=output.parent) as tmp:
        staged = Path(tmp) / "profile"
        shutil.copytree(source, staged, ignore=shutil.ignore_patterns(
            "local.ini", "copied.json", "build", "__pycache__"), symlinks=False)
        for path, text in changes.items():
            (staged / path).write_text(text, encoding="utf-8")
        (staged / "ULTRA-PRESET.txt").write_text(
            "Preset: " + preset + "\nResolution: " + resolution +
            "\nSource unchanged. No guaranteed FPS or stock-clock stability.\n",
            encoding="utf-8",
        )
        # Reserve the destination exclusively, then atomically publish the
        # completed staging directory into that reserved empty directory.
        # Keep the reservation until the final rename to avoid overwrites.
        output.mkdir(exist_ok=False)
        reservation = output.stat()
        try:
            # POSIX rename replaces an empty directory atomically; it never
            # exposes a partially populated destination.
            if os.name == "posix":
                staged.rename(output)
            else:
                # Windows cannot replace an existing directory with rename.
                # Preserve exclusive destination ownership on that platform.
                for item in staged.iterdir():
                    item.rename(output / item.name)
        except Exception:
            # Never remove a directory substituted by another process.
            try:
                current = output.lstat()
                if (current.st_dev, current.st_ino) == (
                    reservation.st_dev, reservation.st_ino
                ) and stat.S_ISDIR(current.st_mode):
                    shutil.rmtree(output)
            except FileNotFoundError:
                pass
            raise
    return output

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", default="games/bananza")
    p.add_argument("--out", required=True)
    p.add_argument("--preset", choices=PRESETS, default="ultra")
    a = p.parse_args()
    print(build(a.source, a.out, a.preset))

if __name__ == "__main__":
    main()
