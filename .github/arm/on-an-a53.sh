#!/bin/sh
# On an ARM runner: the processor test, and the rest on the oldest processor
# the AppImage is for ($1).
#
# The floor is a Cortex-A53: ARMv8.0, without the LSE atomics. The runner has
# them, so it proves nothing by itself: here the Python, Qt, PySide6 and the
# native module inside run on an emulated A53, where one instruction it lacks
# ends the process. That it does is checked first.
set -eu
AI="$(realpath "$1")"
WORK="$(mktemp -d)"
cd "$WORK"

# That it works, not how fast: these machines are nobody's board.
APPIMAGE_EXTRACT_AND_RUN=1 XDG_DATA_HOME="$WORK/data" "$AI" --cpu-test --duration 5 > cpu-test.json
python3 -c 'import json; r = json.load(open("cpu-test.json")); assert r["rays_per_s"] > 0 and r["checked"] > 0 and not r["wrong"] and r["isa"] == "neon", r; print(r["checked"], "units with NEON, none wrong")'

sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends qemu-user gcc libc6-dev \
    libgl1 libegl1 libdbus-1-3 libfontconfig1 libfreetype6 libxkbcommon0 fonts-dejavu-core \
    libvulkan1 mesa-vulkan-drivers > /dev/null
a53() { qemu-aarch64 -cpu cortex-a53 "$@"; }
printf 'int main(void){long v=1,o;__asm__(".arch armv8.1-a\\nldadd %%1,%%0,[%%2]":"=r"(o):"r"(v),"r"(&v):"memory");return 0;}' > lse.c
gcc -o lse lse.c && ./lse
if a53 ./lse 2> /dev/null; then echo '::error::the emulated A53 runs LSE'; exit 1; fi

"$AI" --appimage-extract > /dev/null
root="$WORK/squashfs-root"
# As its AppRun sets them.
export PYTHONHOME="$root/usr" PYTHONPATH="$root/usr/lib/python" PYTHONNOUSERSITE=1
export LD_LIBRARY_PATH="$root/usr/lib:$root/usr/lib/python/PySide6/Qt/lib"
export QT_PLUGIN_PATH="$root/usr/lib/qt/plugins" QT_QPA_PLATFORM=offscreen
export HOME="$WORK/home" && mkdir -p "$HOME"
export APPDIR="$root" SILUX_APPDIR="$root"
# Vulkan's drivers are the system's, and the AppImage's Python has to find
# them: with no graphics card here, the one that draws with the processor.
"$root/usr/bin/python3" -c '
from silux import gpuapi
said = gpuapi.query()
names = [device["name"] for device in said["vulkan"]]
assert any("llvmpipe" in name for name in names), said
print("Vulkan, by a driver of the system:", *names, *said["vulkan_icds"])'
a53 "$root/usr/bin/python3" -c '
import bz2, ctypes, hashlib, json, lzma, sqlite3, ssl, zlib
ssl.create_default_context()
data = bytes(range(256)) * 4096
for name in ("md5", "sha1", "sha256", "sha512", "blake2b"):
    hashlib.new(name, data).hexdigest()
for module in (bz2, lzma, zlib):
    assert module.decompress(module.compress(data)) == data
import PySide6.QtCore, PySide6.QtDBus, PySide6.QtGui, PySide6.QtWidgets
import silux_bench
print("Python, Qt", PySide6.QtCore.qVersion(), "PySide6 and silux_bench load on ARMv8.0")'
# The whole window, painted.
a53 "$root/usr/bin/python3" -m silux.ui.app --anonymous --screenshot "$WORK/a53.png" --page Sistema
test -s a53.png || { echo '::error::no window on an emulated Cortex-A53'; exit 1; }
echo "a window on an emulated Cortex-A53"
