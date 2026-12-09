#!/usr/bin/env python3
"""AMD graphics' commercial names by device ID and revision, from libdrm.

    python3 tools/gen_amdgpu_ids.py            # downloads the table and writes the JSON
    python3 tools/gen_amdgpu_ids.py --offline  # uses the cached copy

pci.ids names some AMD graphics by everything one device ID is sold as
(«Radeon 540X/550X/630 / RX 640 / E9171 MCM»). libdrm keeps, in
`data/amdgpu.ids`, the name of each device ID and revision: the table Mesa
names the card from (`amdgpu_get_marketing_name`), the one Vulkan says when
the card is awake. The revision is read from sysfs without waking it. The
table has no license header; libdrm's code reading it is MIT, and its notice
is in THIRD_PARTY_NOTICES.md. This writes `silux/db/amdgpu_ids.json`: the
lowercase hex device ID, and under it each lowercase hex revision and its
name.

A new libdrm is a new LIBDRM_TAG, the file's hash, and running this.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "silux" / "db" / "amdgpu_ids.json"
DEFAULT_CACHE = pathlib.Path.home() / ".cache" / "silux" / "sources"

REPO = "https://gitlab.freedesktop.org/mesa/libdrm"
LIBDRM_TAG = "libdrm-2.4.134"
FILE = "data/amdgpu.ids"
SHA256 = "ffd2a8f1bfa755f4d90f537b4969fc4676f116e5af051ce2f18ef93a96d8beb6"

# «6987,	C3,	AMD Radeon 540X Series»: a single tab after each comma.
ENTRY = re.compile(r"^([0-9A-Fa-f]{4}),\s*([0-9A-Fa-f]{2}),\s*(.+?)\s*$")


def _fetch(cache: pathlib.Path, offline: bool) -> str:
    local = cache / LIBDRM_TAG / pathlib.Path(FILE).name
    if not local.exists():
        if offline:
            raise SystemExit(f"falta {local}: sin --offline se descarga")
        local.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{REPO}/-/raw/{LIBDRM_TAG}/{FILE}", timeout=60) as response:
            local.write_bytes(response.read())
    data = local.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        raise SystemExit(f"{FILE} no es el de {LIBDRM_TAG}: {digest}")
    return data.decode("utf-8")


def parse(text: str) -> dict[str, dict[str, str]]:
    """Each device's revisions and their names. Comments and the table's
    version line («1.0.0») are skipped.

    A device and revision listed twice with two names (in 2.4.134, seven:
    an RX 6500 and an RX 6500M, a Vega 3 and a Vega 8…) is left out: libdrm
    takes the first, but which one the card is isn't known, and pci.ids's
    name stays."""
    names: dict[tuple[str, str], set[str]] = {}
    for line in text.splitlines():
        if line.startswith("#") or not (match := ENTRY.match(line)):
            continue
        device, revision, name = match.groups()
        names.setdefault((device.lower(), revision.lower()), set()).add(name)
    devices: dict[str, dict[str, str]] = {}
    for (device, revision), found in names.items():
        if len(found) == 1:
            devices.setdefault(device, {})[revision] = found.pop()
    return devices


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cache", type=pathlib.Path, default=DEFAULT_CACHE)
    args = parser.parse_args(argv)
    devices = parse(_fetch(args.cache, args.offline))
    table = {
        "schema": 1,
        "sources": {"libdrm": {"repo": REPO, "tag": LIBDRM_TAG, "files": [FILE]}},
        "devices": {d: dict(sorted(r.items())) for d, r in sorted(devices.items())},
    }
    OUTPUT.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    count = sum(len(r) for r in devices.values())
    print(f"{count} gráficas de AMD ({len(devices)} identificadores) → {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
