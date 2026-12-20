#!/usr/bin/env bash
# Builds the settings app (src/settings, borealis) with CMake and Ninja.
#
#   scripts/build-settings.sh switch    build/Ounce2NX.nro (make runs this)
#   scripts/build-settings.sh desktop   build/settings-desktop/o2n-settings,
#                                       with AddressSanitizer
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
target=${1:-switch}
# Reject unsupported modes before checking dependencies or touching the build.
if [ "$#" -gt 1 ]; then
    echo "build-settings: expected at most one target (switch or desktop)" >&2
    exit 2
fi
case "$target" in
    switch|desktop) ;;
    *)
        echo "build-settings: switch or desktop" >&2
        exit 2
        ;;
esac
if [ ! -f external/borealis/library/CMakeLists.txt ]; then
    echo "build-settings: external/borealis is missing; run ./scripts/bootstrap.sh" >&2
    exit 1
fi
for tool in cmake ninja; do
    command -v "$tool" >/dev/null 2>&1 || { echo "build-settings: missing $tool" >&2; exit 1; }
done
if [ "$target" = switch ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "build-settings: missing python3 (required for NRO validation)" >&2
        exit 1
    fi
    if ! python3 -I scripts/validate_nro.py --help >/dev/null 2>&1; then
        echo "build-settings: python3 cannot run the NRO validator" >&2
        exit 1
    fi
fi
case "$target" in
switch)
    # shellcheck disable=SC1091
    source scripts/env.sh
    out=app/build/settings-ui
    if [ ! -f "$out/build.ninja" ]; then
        cmake -S src/settings -B "$out" -G Ninja -DPLATFORM_SWITCH=ON \
            -DCMAKE_BUILD_TYPE=Release >/dev/null
    fi
    ninja -C "$out" o2n_settings_nro
    if [ ! -f "$out/Ounce2NX.nro" ] || [ ! -s "$out/Ounce2NX.nro" ]; then
        echo "build-settings: generated NRO is missing or empty" >&2
        exit 1
    fi
    # Publish only a complete NRO; never truncate a previous good build.
    mkdir -p build
    tmp_nro="$(mktemp "build/.Ounce2NX.nro.XXXXXXXX")"
    trap 'rm -f -- "$tmp_nro"' EXIT
    # mktemp starts with mode 0600; preserve the built artifact's permissions.
    cp -p -- "$out/Ounce2NX.nro" "$tmp_nro"
    # Validate the exact staged bytes, not a source that may change after checking.
    python3 -I scripts/validate_nro.py "$tmp_nro"
    mv -f -- "$tmp_nro" build/Ounce2NX.nro
    trap - EXIT
    ;;
desktop)
    out=build/settings-desktop
    if [ ! -f "$out/build.ninja" ]; then
        asan="-fsanitize=address -fno-omit-frame-pointer"
        cmake -S src/settings -B "$out" -G Ninja -DPLATFORM_DESKTOP=ON -DCMAKE_BUILD_TYPE=Debug \
            -DCMAKE_C_FLAGS="$asan" -DCMAKE_CXX_FLAGS="$asan" \
            -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address" >/dev/null
    fi
    ninja -C "$out" o2n-settings
    ;;
esac
