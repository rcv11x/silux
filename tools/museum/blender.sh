#!/usr/bin/env bash
# Runs a script of the museum in Blender without getting in the way of
# whatever else the computer is doing: lowest priority, a few threads, a cap
# on its memory, and it stops by itself if the system runs low.
#
#   tools/museum/blender.sh SCRIPT.py [the script's arguments]
#
# MUSEUM   the folder Blender is unpacked in (../museo/blender by default)
# THREADS  how many threads (4)       CAP  the most memory it may take (3500M)
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
museum="${MUSEUM:-$here/../../../museo/blender}"
blender="$museum/blender-5.2.6-linux-x64/blender"
if [[ $# -eq 0 || "$1" == -h || "$1" == --help ]]; then
    sed -n '2,10s/^# \{0,1\}//p' "$0"
    exit 0
fi
if [[ ! -x "$blender" ]]; then
    echo "No Blender in $museum: see tools/museum/README.md" >&2
    exit 2
fi

need_mb=5000    # free before starting
floor_mb=2500   # below this, it stops
free_mb() { awk '/^MemAvailable/ {print int($2 / 1024)}' /proc/meminfo; }
if (( $(free_mb) < need_mb )); then
    echo "Only $(free_mb) MB of memory free: not starting." >&2
    exit 3
fi

# Its settings and caches stay in that folder, not in the home's.
export BLENDER_USER_RESOURCES="$museum/user"
mkdir -p "$BLENDER_USER_RESOURCES"

script="$1"
shift
limits=()
# Asked for what it needs and not for `is-system-running`: one failed service
# of the session makes that say no.
if command -v systemd-run > /dev/null && systemctl --user show-environment > /dev/null 2>&1; then
    limits=(systemd-run --user --scope --quiet --collect
            -p "MemoryMax=${CAP:-3500M}" -p MemorySwapMax=0 -p CPUWeight=5)
fi
"${limits[@]}" nice -n 19 ionice -c3 "$blender" --background --factory-startup \
    --threads "${THREADS:-4}" --python-exit-code 1 --python "$script" -- "$@" &
job=$!
while kill -0 "$job" 2> /dev/null; do
    if (( $(free_mb) < floor_mb )); then
        echo "Only $(free_mb) MB of memory left: stopping Blender." >&2
        kill "$job" 2> /dev/null || true
        wait "$job" 2> /dev/null || true
        exit 4
    fi
    sleep 1
done
wait "$job"
