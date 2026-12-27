#!/bin/sh
# Inside a system where the window, or nothing, can go, as a user and with
# nothing installed: what the trial AppImage says, in both languages. Never a
# «not found» of the shell's nor a Python traceback.
#
#   refused.sh nothing «what it says in English» «what it says in Spanish»
#   refused.sh window  …the same, and the terminal has to work
#
# /ai holds the AppImage ($AI).
set -eu
what="$1" english="$2" spanish="$3"
export APPIMAGE_EXTRACT_AND_RUN=1 HOME=/tmp WAYLAND_DISPLAY=wayland-0
cd /tmp

fail() {
    echo "::error::$1"
    cat said.txt
    exit 1
}

for language in C es_ES.UTF-8; do
    if LANG="$language" "/ai/$AI" > said.txt 2>&1; then fail "it opened"; fi
    case "$language" in C) wanted="$english" ;; *) wanted="$spanish" ;; esac
    grep -qF "$wanted" said.txt || fail "it does not say why: $wanted"
    if grep -i -E 'traceback|: not found|no such file' said.txt; then fail "and more than that"; fi
    cat said.txt
done

if "/ai/$AI" --report report.md --without-permissions > said.txt 2>&1; then
    [ "$what" = window ] || fail "a report where nothing can run"
    test -s report.md || fail "an empty report"
    echo "== and the terminal works"
else
    [ "$what" = nothing ] || fail "the terminal does not work"
    grep -qF "$english" said.txt || fail "the terminal does not say why"
fi
