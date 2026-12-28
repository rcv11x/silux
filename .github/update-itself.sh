#!/bin/sh
# On a runner: the AppImage $1 updates itself, against a GitHub made up on the
# same machine, and refuses to when it has to (tools/probar_actualizador.py).
set -eu
AI="$1"
chmod +x "$AI"
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends python3-venv \
    libgl1 libegl1 libdbus-1-3 libfontconfig1 libfreetype6 > /dev/null
python3 -m venv /tmp/mitm
/tmp/mitm/bin/pip install -q mitmproxy==12.3.2
# The new one is the same with a byte more: it opens, and its sum is another.
cp "$AI" /tmp/new.AppImage
printf '\0' >> /tmp/new.AppImage
PATH="/tmp/mitm/bin:$PATH" python3 tools/probar_actualizador.py "$AI" /tmp/new.AppImage
