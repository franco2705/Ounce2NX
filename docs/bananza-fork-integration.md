# Donkey Kong Bananza: selective fork integration

## Goal

Improve Bananza on Switch 1 while preserving the working Bananza profile, title identity, and game-specific patches. This branch is **not** a wholesale merge of unrelated game ports.

## Source inventory (user-provided snapshots)

- `Ounce2NX-main(3)(2).zip`, `Ounce2NX-main(4).zip`, `Ounce2NX-main(5).zip`: contain Bananza's profile, seven ASM sources, ten patch INIs and five custom shaders. Their shared Bananza settings include RAM compression, GPU map headroom and conservative frame scheduling.
- `Ounce2NX-MKW-main.zip`: Mario Kart World-specific runtime research and boot tooling. Its shader/graphics and SDK changes require an ABI and regression review before adoption in Bananza.
- `pkp2nx-rw-main.zip`: Pokopia-specific profiles and tools plus broader performance/testing documentation. Do not import Pokopia title IDs, patches or assets.
- `Ounce2NX-CN-main.zip`: no `games/bananza` profile in the supplied snapshot; its broader runtime changes are not automatically compatible.

## Compatibility constraints

1. Keep Bananza's `title_id`, `version` and `module_id` unchanged until an independently verified game update requires changes.
2. Preserve `gpu_frame_ahead=off`, `gpu_kick_split=off` and `gpu_bind_cache=off`: the current profile documents visual corruption, freezes or slowdowns when enabled.
3. Preserve Bananza's existing patch and shader sources; verify instruction originals and code-cave allocation against the exact target module before merging any new ASM.
4. Test memory, NVN graphics, shader translation and GPU scheduling changes **individually** on hardware, not as a combined unreviewed runtime replacement.
5. Treat CI static checks as a guard against malformed profiles only, not as evidence of a playable or faster game.

## First integration checkpoint

- Added `scripts/check_bananza_profile.py` to check the profile identity format, key stability, duplicate settings, patch options and instruction word syntax.
- Added `.github/workflows/bananza-profile.yml` to run the check when Bananza profile or guard files change.
- No new FPS or hardware compatibility claims are made by these changes.

## Hardware verification to collect before runtime merges

Record console model, Atmosphere version, game update/build ID, clocks and RAM settings, cold-boot outcome, first-frame outcome, 10-minute play stability, GPU/CPU frame times, memory peak, and any crash reports. Compare every candidate against the same unmodified Bananza build.
