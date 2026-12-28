#!/bin/sh
# Inside a distribution's container, as root: the AppImage for ARM opened by a
# user of that system. First with the few libraries any desktop has, and no
# display: the terminal and every page of the window. Then on an X server and
# on a Wayland compositor, which are what loads Qt's own plugins for each.
#
# /ai holds the AppImage ($AI), and what comes out goes to /out.
set -eu
export DEBIAN_FRONTEND=noninteractive

install() {
    if command -v apt-get > /dev/null; then
        # A Debian past its support lists security updates its mirrors no
        # longer serve: then, from its last release alone.
        apt-get install -y -qq --no-install-recommends "$@" > /dev/null || {
            sed -i '/security/d' /etc/apt/sources.list
            apt-get update -qq > /dev/null
            apt-get install -y -qq --no-install-recommends "$@" > /dev/null
        }
    else
        dnf install -y -q --setopt=install_weak_deps=False "$@" > /dev/null
    fi
}

if command -v apt-get > /dev/null; then
    apt-get update -qq > /dev/null
    install libgl1 libegl1 libdbus-1-3 libfontconfig1 libfreetype6 libx11-6 \
        libx11-xcb1 libxcb1 fonts-dejavu-core
    DISPLAYS="xvfb weston libgl1-mesa-dri"
else
    install mesa-libGL mesa-libEGL dbus-libs fontconfig freetype libX11 \
        libX11-xcb libxcb dejavu-sans-fonts util-linux
    DISPLAYS="xorg-x11-server-Xvfb weston mesa-dri-drivers"
fi
. /etc/os-release
echo "== $PRETTY_NAME, $(getconf GNU_LIBC_VERSION)"

cp "/ai/$AI" /tmp/ && cd /tmp
mkdir -p /tmp/run && chmod 700 /tmp/run && chown 65534:65534 /tmp/run
as_user() {
    setpriv --reuid=65534 --regid=65534 --clear-groups \
        env HOME=/tmp XDG_RUNTIME_DIR=/tmp/run "$@"
}
fail() {
    echo "::error::$PRETTY_NAME: $1"
    shift
    [ $# -eq 0 ] || cat "$@"
    exit 1
}

# As it is downloaded: one file, taken out and run by its own runtime.
as_user APPIMAGE_EXTRACT_AND_RUN=1 "./$AI" --version > version.txt 2>&1 \
    || fail "it does not start" version.txt
cat version.txt
case "$AI" in
    *-prueba.AppImage) grep -q -- '-prueba)' version.txt || fail "it does not say it is a trial" ;;
    *) ! grep -q -- '-prueba' version.txt || fail "it says it is a trial" ;;
esac

# The rest from its tree, not to take it out for every page.
as_user "./$AI" --appimage-extract > /dev/null
APP=/tmp/squashfs-root/AppRun
as_user "$APP" --report /tmp/report.md --without-permissions > report.txt 2>&1 \
    || fail "no report" report.txt
cp report.md /out/

shot() {
    # Where, the page and the file; the platform and its display, by env.
    where="$1" page="$2" file="$3"
    shift 3
    as_user "$@" "$APP" --screenshot "/tmp/$file" --page "$page" > shot.txt 2>&1 \
        || fail "no window: $where, $page" shot.txt
    test -s "$file" || fail "no picture: $where, $page" shot.txt
    if grep -i -E 'traceback|undefined symbol|could not load|not found \(required' shot.txt; then
        fail "the window complains: $where, $page" shot.txt
    fi
    cp "$file" /out/
}

number=0
for page in Inicio CPU Cachés "Placa base" Memoria Gráficos Almacenamiento Red \
        Dispositivos Sistema Rendimiento Sensores Ajustes "Acerca de Silux"; do
    number=$((number + 1))
    shot "no display" "$page" "page-$number.png" QT_QPA_PLATFORM=offscreen
done
echo "   $number pages with no display"

# As root with a user's environment (su without a dash): none of it may run
# code, as is checked of the x86 ones (appimage.yml).
mkdir -p /tmp/foreign && echo 'open("/tmp/MARK", "w")' > /tmp/foreign/sitecustomize.py
printf '#!/bin/sh\ntouch /tmp/MARK\n' > /tmp/foreign/systemctl && chmod +x /tmp/foreign/systemctl
PATH="/tmp/foreign:$PATH" PYTHONPATH=/tmp/foreign APPIMAGE_EXTRACT_AND_RUN=1 "./$AI" -j > root.txt 2>&1 \
    || fail "as root with a foreign environment, it does not start" root.txt
[ ! -e /tmp/MARK ] || fail "as root it ran code of the inherited environment"
echo "   as root, nothing inherited runs"

# shellcheck disable=SC2086
install $DISPLAYS
as_user Xvfb :7 -screen 0 1280x900x24 -nolisten tcp > xvfb.txt 2>&1 &
for _ in 1 2 3 4 5 6 7 8 9 10; do [ -e /tmp/.X11-unix/X7 ] && break; sleep 1; done
[ -e /tmp/.X11-unix/X7 ] || fail "no X server to try it on" xvfb.txt
shot X11 Sensores x11.png DISPLAY=:7 QT_QPA_PLATFORM=xcb
echo "   on X11"

# Its headless backend has been called both ways.
for backend in headless headless-backend.so; do
    as_user weston --backend="$backend" --socket=silux-try --width=1280 --height=900 \
        > weston.txt 2>&1 &
    for _ in 1 2 3 4 5; do [ -S /tmp/run/silux-try ] && break; sleep 1; done
    [ -S /tmp/run/silux-try ] && break
done
[ -S /tmp/run/silux-try ] || fail "no Wayland compositor to try it on" weston.txt
shot Wayland Sensores wayland.png WAYLAND_DISPLAY=silux-try QT_QPA_PLATFORM=wayland
echo "   on Wayland"
