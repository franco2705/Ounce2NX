#!/usr/bin/env bash
# Builds the desktop app (src/gui) into build/gui/: ounce2nx-gui and its
# resources folder. Needs cmake, ninja, a C++17 compiler and SDL2 (Linux:
# the system's). ASAN=1 builds it with AddressSanitizer for checks.
set -euo pipefail
if [ "$#" -ne 0 ]; then
    echo "build-gui: no positional arguments are supported (use ASAN=0 or ASAN=1)" >&2
    exit 2
fi
case "${ASAN:-0}" in
    0|1) ;;
    *)
        echo "build-gui: ASAN must be 0 or 1" >&2
        exit 2
        ;;
esac
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
for tool in cmake ninja; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "build-gui: missing $tool" >&2
        exit 1
    fi
    if ! "$tool" --version >/dev/null 2>&1; then
        echo "build-gui: $tool is installed but cannot run" >&2
        exit 1
    fi
done
"$ROOT/scripts/fetch-borealis.sh" >/dev/null
"$ROOT/scripts/fetch-pfd.sh" >/dev/null
"$ROOT/scripts/fetch-fonts.sh" >/dev/null
out=build/gui
if [ "${ASAN:-0}" = 1 ]; then
    out=build/gui-asan
fi
if [ ! -f "$out/build.ninja" ]; then
    if [ "${ASAN:-0}" = 1 ]; then
        asan="-fsanitize=address -fno-omit-frame-pointer"
        cmake -S src/gui -B "$out" -G Ninja -DCMAKE_BUILD_TYPE=Debug \
            -DCMAKE_C_FLAGS="$asan" -DCMAKE_CXX_FLAGS="$asan" \
            -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address" >/dev/null
    else
        cmake -S src/gui -B "$out" -G Ninja -DCMAKE_BUILD_TYPE=Release >/dev/null
    fi
fi
ninja -C "$out" ounce2nx-gui
echo "build-gui: $out/ounce2nx-gui"
