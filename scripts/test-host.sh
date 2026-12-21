#!/usr/bin/env bash
# Run the portable regression suite without a Switch toolchain.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

cc=${CC:-gcc}
cxx=${CXX:-g++}
# Check all common C sources that can be compiled without deko3d.
# The three NVN backend files require the Switch SDK headers.
for source in src/common/*.c; do
    case "$source" in
        src/common/nvn_fmt.c|src/common/nvn_state.c|src/common/nvn_vmap.c) continue ;;
    esac
    if [[ ${O2N_ANALYZE:-0} == 1 ]]; then
        "$cc" -std=gnu11 -Wall -Wextra -Werror -Iinclude -O0 -fanalyzer \
            -c "$source" -o "$tmp/analyze.o"
    else
        "$cc" -std=gnu11 -Wall -Wextra -Werror -Iinclude -fsyntax-only "$source"
    fi
done
python3 -I scripts/nvn-entry-order.py --check
python3 -m unittest discover -s tests -v
"$cxx" -std=c++17 -Wall -Wextra -Werror src/gui/json.cpp tests/test_gui_json.cpp -o "$tmp/gui_json"
"$tmp/gui_json"
"$cxx" -std=c++17 -Wall -Wextra -Werror -pthread src/gui/proc.cpp tests/test_gui_process.cpp -o "$tmp/gui_process"
"$tmp/gui_process"
flags=(-std=gnu11 -Wall -Wextra -Werror -Iinclude)
# Optional instrumentation for the portable C tests.
if [[ ${O2N_SANITIZE:-0} == 1 ]]; then
    flags+=(-g -O1 -fsanitize=address,undefined -fno-omit-frame-pointer)
fi
"$cc" "${flags[@]}" src/common/nso.c src/common/codec.c src/common/util.c tests/test_nso.c -o "$tmp/nso"
"$tmp/nso"
"$cc" "${flags[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections src/common/content.c src/common/dump.c src/common/dlc.c src/common/remove.c src/common/util.c tests/test_content_ids.c -o "$tmp/content_ids"
"$tmp/content_ids"
"$cc" "${flags[@]}" src/common/pgate.c tests/test_sgt_streak.c -o "$tmp/sgt_streak"
"$tmp/sgt_streak"
"$cc" "${flags[@]}" src/common/starve.c tests/test_starve_ticks.c -o "$tmp/starve_ticks"
"$tmp/starve_ticks"
"$cc" "${flags[@]}" src/common/dlc.c src/common/util.c tests/test_dlc_indices.c -o "$tmp/dlc_indices"
"$tmp/dlc_indices"
"$cc" "${flags[@]}" src/common/romfs.c src/common/util.c tests/test_romfs.c -o "$tmp/romfs"
"$tmp/romfs"
"$cc" "${flags[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections src/common/config.c src/common/util.c src/common/patch.c src/common/bisect.c src/common/peek.c tests/test_config_reset.c -o "$tmp/config_reset"
"$tmp/config_reset"
"$cc" "${flags[@]}" src/common/util.c tests/test_util_format.c -o "$tmp/util_format"
"$tmp/util_format"
"$cc" "${flags[@]}" src/common/slab.c tests/test_slab.c -o "$tmp/slab"
"$tmp/slab"
"$cc" "${flags[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections src/common/nro.c src/common/util.c tests/test_nro_tables.c -o "$tmp/nro_tables"
"$tmp/nro_tables"
"$cc" "${flags[@]}" -ffunction-sections -fdata-sections -Wl,--gc-sections src/common/patch.c src/common/util.c tests/test_patch_bounds.c -o "$tmp/patch_bounds"
"$tmp/patch_bounds"
"$cc" "${flags[@]}" -pthread src/common/spanset.c tests/test_spanset.c -o "$tmp/spanset"
"$tmp/spanset"
"$cc" "${flags[@]}" src/common/nvn_cmd.c src/common/util.c tests/test_nvn_walk.c -o "$tmp/nvn_walk"
"$tmp/nvn_walk"
"$cc" "${flags[@]}" -pthread tests/test_recent.c -o "$tmp/recent"
"$tmp/recent"
"$cc" "${flags[@]}" tests/test_ctl_hash.c -o "$tmp/ctl_hash"
"$tmp/ctl_hash"
"$cc" "${flags[@]}" tests/test_vmap_kind.c -o "$tmp/vmap_kind"
"$cc" "${flags[@]}" src/common/nvn_vmap_core.c tests/test_vmap_core.c -o "$tmp/vmap_core"
"$tmp/vmap_core"
"$tmp/vmap_kind"
"$cc" "${flags[@]}" tests/test_gpu_grains.c -o "$tmp/gpu_grains"
"$tmp/gpu_grains"
python3 -I scripts/check_bananza_profile.py
echo "Host regression suite passed."
