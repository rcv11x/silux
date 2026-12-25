#!/usr/bin/env bash
# Runs a script of the museum in Blender and leaves room for whoever is using
# the computer: two threads and some 3 GB of memory free. It stops by itself
# if the system runs low.
#
#   tools/museum/blender.sh SCRIPT.py [the script's arguments]
#
# MUSEUM   the folder Blender is unpacked in (../museo/blender by default)
# THREADS  how many threads (all but two)
# CAP      the most memory it may take (what is free, less 3 GB)
# NICE     its priority, from 0, like any program, to 19, the lowest (0)
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
museum="${MUSEUM:-$here/../../../museo/blender}"
blender="$museum/blender-5.2.6-linux-x64/blender"
if [[ $# -eq 0 || "$1" == -h || "$1" == --help ]]; then
    sed -n '2,11s/^# \{0,1\}//p' "$0"
    exit 0
fi
if [[ ! -x "$blender" ]]; then
    echo "No Blender in $museum: see tools/museum/README.md" >&2
    exit 2
fi

need_mb=5000    # free before starting
keep_mb=3000    # left for everything else
stop_mb=1800    # below this, something else is filling the memory: it stops
free_mb() { awk '/^MemAvailable/ {print int($2 / 1024)}' /proc/meminfo; }
if (( $(free_mb) < need_mb )); then
    echo "Only $(free_mb) MB of memory free: not starting." >&2
    exit 3
fi
cap="${CAP:-$(( $(free_mb) - keep_mb ))M}"
threads="${THREADS:-$(( $(nproc) > 3 ? $(nproc) - 2 : 1 ))}"

# Its settings and caches stay in that folder, not in the home's.
export BLENDER_USER_RESOURCES="$museum/user"
mkdir -p "$BLENDER_USER_RESOURCES"

script="$1"
shift
limits=()
# Asked for what it needs and not for `is-system-running`: one failed service
# of the session makes that say no.
if command -v systemd-run > /dev/null && systemctl --user show-environment > /dev/null 2>&1; then
    limits=(systemd-run --user --scope --quiet --collect -p "MemoryMax=$cap" -p MemorySwapMax=0)
fi
# And should the system run out all the same, it goes before anything else.
command -v choom > /dev/null && limits+=(choom -n 1000 --)
"${limits[@]}" nice -n "${NICE:-0}" "$blender" --background --factory-startup \
    --threads "$threads" --python-exit-code 1 --python "$script" -- "$@" &
job=$!
trap 'kill "$job" 2> /dev/null || true' INT TERM
while kill -0 "$job" 2> /dev/null; do
    if (( $(free_mb) < stop_mb )); then
        echo "Only $(free_mb) MB of memory left: stopping Blender." >&2
        kill "$job" 2> /dev/null || true
        wait "$job" 2> /dev/null || true
        exit 4
    fi
    sleep 1
done
wait "$job"
