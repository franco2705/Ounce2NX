# Donkey Kong Bananza: opt-in low-spec modes

This work targets the existing Bananza profile for **version 458752**, module `e25c90c1c136638885659fd55bf8a03b`. Do not apply these executable patches to another update without verifying the original instruction words.

## Graphics presets

Run from the repository root:

```sh
python scripts/bananza_ultra.py --preset ultra --out /tmp/bananza-ultra
python scripts/bananza_ultra.py --preset extreme --out /tmp/bananza-extreme
```

Windows example:

```powershell
py scripts/bananza_ultra.py --preset ultra --out C:\\bananza-ultra
```

The generator copies the game profile to a **new** directory; it does not edit `games/bananza`, existing local settings, or main. Set your own `local.ini` paths in the generated profile. Never overwrite your original profile or save data.

| Feature | Ultra | Extreme |
|---|---|---|
| Picture/render | 640x360 | 512x288 |
| Texture cap | 128 | 128 |
| Shadows | Off | Off |
| Terrain/model LOD | Lowest | Lowest |
| Upscale | Bilinear + sharpening | Bilinear + sharpening |
| Antialiasing | Off | Off |
| Frame pacing | Game choice | Game choice |
| RAM compression | Existing profile default | Existing profile default |

These presets change the *default selections* of existing, version-specific patch options. They do not introduce unverified ARM64 binary modifications. `extreme` is harder to read; start with `ultra` and test UI readability. Existing `overclocking = required` metadata remains unchanged: performance at stock clocks is **not verified**. No new crash fix or guaranteed FPS is claimed.

## Compressed RomFS backup

```sh
python scripts/romfs_archive.py /path/to/romfs /path/outside/romfs/bananza-romfs.zip
```

This produces a ZIP64 DEFLATE archive from a user's own RomFS directory and checks each extracted member against the original with SHA-256, plus ZIP CRC checks. It refuses to overwrite a destination, never deletes the source, and removes an incomplete output on failure. It is an **archival backup only**. Ounce2NX cannot be assumed to mount this ZIP as RomFS; replacing the live RomFS folder with it would break loading. Compressed archives may not shrink much if assets are already compressed and cannot be assumed to reduce runtime RAM usage.

## Validation before claiming stability

1. Run `python scripts/check_bananza_profile.py` and both preset generation commands.
2. Build against the exact game update with its own verified assets, using the existing Ounce2NX workflow.
3. On Switch V1, record cold boots, menu transitions, stage loading, sustained play, GPU faults, RAM high-water marks, and FPS at **retail clocks**.
4. If stock clocks fail, keep the metadata requirement and report the failure rather than masking it with an overclock.
5. Test ZIP extraction and SHA-256 verification on a small sample before attempting a large RomFS archive.

The archive and profile generator are not evidence of a successful console boot or runtime optimization.
