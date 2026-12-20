#!/usr/bin/env python3
"""Static integrity checks for the Donkey Kong Bananza game profile.

No game files, keys, devkitPro installation, or Switch hardware are required.
This is a regression guard, not proof of runtime compatibility.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "games" / "bananza"
PROFILE = GAME / "profile.ini"
REQUIRED = {
    "folder": "bananza",
    "experimental": "1",
    "ram_compression": "on",
    "gpu_frame_ahead": "off",
    "gpu_kick_split": "off",
}
HEX_WORD = re.compile(r"^0x[0-9a-fA-F]{8}$")


def main() -> int:
    errors = []
    if not PROFILE.is_file():
        print(f"Missing {PROFILE}", file=sys.stderr)
        return 1
    settings = {}
    for number, raw in enumerate(PROFILE.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if key == "shader_host" or key == "shader_image":
            continue  # intentionally repeatable
        if key in settings:
            errors.append(f"profile.ini:{number}: duplicate key {key}")
        settings[key] = value
    for key, expected in REQUIRED.items():
        if settings.get(key) != expected:
            errors.append(f"profile.ini: {key} must be {expected!r}")
    if not re.fullmatch(r"0x[0-9a-fA-F]{16}", settings.get("title_id", "")):
        errors.append("profile.ini: invalid title_id")
    if not re.fullmatch(r"main [0-9a-fA-F]{32}", settings.get("module_id", "")):
        errors.append("profile.ini: invalid module_id")
    patches = sorted((GAME / "patches").glob("*.ini"))
    if not patches:
        errors.append("no Bananza patches found")
    for path in patches:
        options = set()
        for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = (part.strip() for part in line.split("=", 1))
            if key == "option":
                if not value:
                    errors.append(f"{path.name}:{number}: empty option")
                else:
                    options.add(value.split()[0])
            elif key == "patch":
                fields = value.split()
                if fields and fields[0].startswith("@"):
                    option = fields[0][1:]
                    if option not in options:
                        errors.append(f"{path.name}:{number}: undefined option {option}")
                words = [word for word in fields if word.startswith("0x")]
                if any(not HEX_WORD.fullmatch(word) for word in words):
                    errors.append(f"{path.name}:{number}: malformed instruction word")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Bananza static checks passed: {len(patches)} patch files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
