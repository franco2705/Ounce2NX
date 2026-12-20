#!/usr/bin/env bash
# Source from any directory:
#   source /path/to/Ounce2NX/scripts/env.sh
# Sourced into the caller's shell, so it must not change shell options.

O2N_ROOT="${O2N_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)}"
export O2N_ROOT

if [ -f "$O2N_ROOT/.env" ]; then
    # Preserve the caller's allexport setting while exporting .env values.
    case $- in
        *a*) _o2n_allexport_was_set=1 ;;
        *)   _o2n_allexport_was_set=0; set -a ;;
    esac
    # shellcheck disable=SC1091
    . "$O2N_ROOT/.env"
    if [ "$_o2n_allexport_was_set" -eq 0 ]; then
        set +a
    fi
    unset _o2n_allexport_was_set
fi

if [ -z "${DEVKITPRO:-}" ]; then
    for candidate in /opt/devkitpro "$HOME/devkitpro"; do
        if [ -d "$candidate" ]; then
            DEVKITPRO="$candidate"
            break
        fi
    done
fi
export DEVKITPRO="${DEVKITPRO:-/opt/devkitpro}"
export DEVKITARM="$DEVKITPRO/devkitARM"
export DEVKITA64="$DEVKITPRO/devkitA64"
export PATH="$DEVKITPRO/tools/bin:$DEVKITPRO/devkitA64/bin:$PATH"
