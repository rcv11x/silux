#!/usr/bin/env bash
# The guard's round in grey boxes, as a video: some Blenders share the pictures
# out, and running it again goes on from where it was.
#
#   tools/museum/walk.sh FOLDER [--width 1920] [--samples 12] [--only 5]
#   tools/museum/walk.sh FOLDER --join     only joins the pictures there are
#
# PARTS  how many Blenders at once (3)
#
# In a corner, the second it is and the name of the room, to talk about it.
# `--only 5` makes five pictures in each Blender and says how long the rest
# would take. The computer doesn't suspend meanwhile.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -eq 0 || "$1" == -h || "$1" == --help ]]; then
    sed -n '2,13s/^# \{0,1\}//p' "$0"
    exit 0
fi
folder="$1"
shift
mkdir -p "$folder"
fps=24
total=$(python3 "$here/walk.py" --count)

join() {
    local list="$folder/list.txt" step number whole=0
    # The finest pass that is whole, as in `video.sh`.
    for step in 1 2 4 8 16; do
        whole=1
        : > "$list"
        for ((number = 0; number < total; number += step)); do
            if [[ ! -s "$folder/$(printf %04d "$number").png" ]]; then whole=0; break; fi
            printf "file '%04d.png'\nduration %s\n" "$number" \
                "$(LC_ALL=C awk -v s="$step" -v f="$fps" 'BEGIN {printf "%.6f", s / f}')" >> "$list"
        done
        (( whole )) && break
    done
    if (( ! whole )); then
        echo "Not enough pictures yet to join." >&2
        return 1
    fi
    local look="font=DejaVu Sans:fontcolor=white:borderw=2:bordercolor=black@0.7:x=36"
    local filter="drawtext=$look:fontsize=44:y=30:text='%{eif\\:t\\:d} s'"
    local start end name
    while IFS=$'\t' read -r start end name; do
        filter+=",drawtext=$look:fontsize=30:y=84:text='$name':enable='gte(t,$start)*lt(t,$end)'"
    done < <(python3 "$here/walk.py" --captions)
    ffmpeg -hide_banner -loglevel error -y -f concat -i "$list" -fps_mode cfr -r "$fps" \
        -vf "$filter" -c:v libx264 -preset medium -crf 17 -pix_fmt yuv420p -movflags +faststart \
        -map_metadata -1 "$folder/round.mp4"
    echo "$folder/round.mp4: one picture of every $step."
}

if [[ "${1:-}" == --join ]]; then
    join
    exit
fi

parts="${PARTS:-3}"
awake=()
if command -v systemd-inhibit > /dev/null; then
    awake=(systemd-inhibit --what=sleep:idle --who=museum --why="Rendering a video")
fi
jobs=()
stop() { kill "${jobs[@]}" 2> /dev/null || true; }
trap stop INT TERM
for ((part = 0; part < parts; part++)); do
    "${awake[@]}" "$here/blender.sh" "$here/render_walk.py" --out "$folder" \
        --part "$part/$parts" "$@" > "$folder/part-$part.log" 2>&1 &
    jobs+=($!)
done
wrong=0
for job in "${jobs[@]}"; do wait "$job" || wrong=1; done
grep -hE '^picture|rror:' "$folder"/part-?.log | grep -v CUEW | tail -n "$parts"
if (( wrong )); then
    echo "A Blender closed before finishing: its lines are in $folder/part-*.log." >&2
    exit 1
fi
[[ " $* " == *" --only "* ]] || join
