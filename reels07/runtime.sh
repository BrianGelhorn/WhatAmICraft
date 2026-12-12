#!/usr/bin/env bash
# Use only this application's unpacked dependencies. Leave the login shell unchanged.
set -euo pipefail
base="$HOME/.local/opt/whatamicraft07"
root="${WAC_RUNTIME:-$base/runtime}"
if [[ -d "$root/usr" ]]; then
    lib="$root/usr/lib"
    dirs=("$lib" "$root/lib" "$lib"/*-linux-gnu* "$root"/lib/*-linux-gnu*)
    for dir in "${dirs[@]}"; do
        for sub in "$dir" "$dir"/blas "$dir"/lapack "$dir"/openblas*; do
            if [[ -d "$sub" ]]; then
                export LD_LIBRARY_PATH="$sub${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
            fi
        done
    done
    export PYTHONPATH="$lib/python3/dist-packages${PYTHONPATH:+:$PYTHONPATH}"
    export PATH="$root/usr/bin:$PATH"
    export FONTCONFIG_FILE="$root/fonts.conf"
fi
export WAC_RUNTIME_ACTIVE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec "$@"
