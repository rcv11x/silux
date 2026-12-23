#!/usr/bin/env bash
# The video from A to B, made to be left alone all night: each picture is
# saved as it is finished, and running it again goes on from where it was.
#
#   tools/museum/video.sh FOLDER [--device HIP] [--width 2560] [--samples 64]
#                                [--seconds 10] [--fps 24] [--only 3]
#   tools/museum/video.sh FOLDER --join     only joins the pictures there are
#
# If Blender closes by itself, it is started again; if it does so twice
# without finishing a picture, it stops and says so. The computer doesn't
# suspend meanwhile. `--only 3` makes three pictures and says how long the
# rest would take.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
if [[ $# -eq 0 || "$1" == -h || "$1" == --help ]]; then
    sed -n '2,14s/^# \{0,1\}//p' "$0"
    exit 0
fi
folder="$1"
shift
# Before anything counts what is in it: on the first night there is nothing.
mkdir -p "$folder"
made() { find "$folder" -maxdepth 1 -name '[0-9][0-9][0-9][0-9].png' 2> /dev/null | wc -l; }

join() {
    local total step list fps
    total=$(sed -n 's/.*"pictures": \([0-9]*\).*/\1/p' "$folder/video.json")
    fps=$(sed -n 's/.*"fps": \([0-9]*\).*/\1/p' "$folder/video.json")
    list="$folder/list.txt"
    # The finest pass that is whole: a night cut short gives the whole way
    # with fewer pictures a second.
    for step in 1 2 4 8 16; do
        local number whole=1
        : > "$list"
        for ((number = 0; number < total; number += step)); do
            if [[ ! -s "$folder/$(printf %04d "$number").png" ]]; then whole=0; break; fi
            printf "file '%04d.png'\nduration %s\n" "$number" \
                "$(awk -v s="$step" -v f="$fps" 'BEGIN {printf "%.6f", s / f}')" >> "$list"
        done
        (( whole )) && break
    done
    if (( ! whole )); then
        echo "Not enough pictures yet to join: $(made) of $total." >&2
        return 1
    fi
    # Not every distribution's ffmpeg has x264: the best of what this one has.
    local have codec=()
    have=$(ffmpeg -hide_banner -encoders 2> /dev/null)
    if grep -q ' libx264 ' <<< "$have"; then
        codec=(-c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p)
    elif grep -q ' libsvtav1 ' <<< "$have"; then
        codec=(-c:v libsvtav1 -preset 5 -crf 18 -pix_fmt yuv420p10le)
    elif grep -q ' libvpx-vp9 ' <<< "$have"; then
        codec=(-c:v libvpx-vp9 -crf 16 -b:v 0 -pix_fmt yuv420p)
    else
        echo "This ffmpeg has none of x264, AV1 or VP9: the pictures stay in $folder." >&2
        return 1
    fi
    SVT_LOG=1 ffmpeg -hide_banner -loglevel error -y -f concat -i "$list" -fps_mode cfr -r "$fps" \
        "${codec[@]}" -movflags +faststart -map_metadata -1 "$folder/video.mp4"
    echo "$folder/video.mp4: one picture of every $step, with ${codec[1]}."
}

if [[ "${1:-}" == --join ]]; then
    join
    exit
fi

awake=()
if command -v systemd-inhibit > /dev/null; then
    awake=(systemd-inhibit --what=sleep:idle --who=museum --why="Rendering a video")
fi
stuck=0
while true; do
    before=$(made)
    # Blender's own exit code, not that of what filters its lines.
    set +e
    "${awake[@]}" "$here/blender.sh" "$here/render_video.py" --out "$folder" "$@" 2>&1 |
        grep --line-buffered -E '^(picture|[0-9]+ of|Rendering on|Only|Blender finds)|has pictures|Error:'
    code=${PIPESTATUS[0]}
    set -e
    (( code == 0 )) && break
    if (( code == 5 )); then exit 5; fi
    if (( $(made) > before )); then stuck=0; else stuck=$((stuck + 1)); fi
    if (( stuck >= 2 )); then
        echo "Blender closed twice without finishing a picture (exit code $code): stopped." >&2
        exit 1
    fi
    echo "Blender closed (exit code $code) with $(made) pictures done: going on in 15 s."
    sleep 15
done
[[ " $* " == *" --only "* ]] || join
