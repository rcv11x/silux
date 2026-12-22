#!/usr/bin/env python3
"""What each family of SATA disks keeps in its SMART attributes, from smartmontools.

    python3 tools/gen_smart_units.py            # downloads drivedb.h and writes the table
    python3 tools/gen_smart_units.py --offline  # uses the cached copy

smartmontools' drive database names each attribute per family of disks, and
the name says what it holds. This much is kept, for every family, in
`silux/db/smart_units.json`, with its model and firmware patterns:

- the unit of the write and read counters (241, 242, 246 and 247): most
  disks count 512-byte sectors, but a Kingston A400 counts GiB, and read as
  sectors its 73 TB came out as 33 MB (`Lifetime_Writes_GiB`,
  `Host_Writes_32MiB`, `Total_LBAs_Written`);
- which attributes hold its life: a WD Blue's 233 is the gigabytes its flash
  wrote, not its life (`silux.drivedb.LIFE_NAMES`);
- which of those count the life used in their raw half, so that the
  normalized one has to be 100 minus it (`silux.drivedb.USED_NAMES` and
  `RAW_COUNTS_USED`);
- which of those that count a fault on almost any disk hold something else
  (`silux.drivedb.NO_FAULT_NAMES`).

Every family goes in, also those with neither: a disk of a known family
without a life attribute is not one whose family is unknown. The file's
revision goes too: Silux reads the system's drivedb.h instead when that one
is newer (`silux/drivedb.py`).

drivedb.h is GPL-2.0-or-later; its notice is in THIRD_PARTY_NOTICES.md. A new
version is a new DRIVEDB_COMMIT and its hash, and running this again.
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
sys.path.insert(0, str(ROOT))

from silux.drivedb import entries, table, tokens, unit_of, version  # noqa: E402,F401

OUTPUT = ROOT / "silux" / "db" / "smart_units.json"
DEFAULT_CACHE = pathlib.Path.home() / ".cache" / "silux" / "sources"

REPO = "https://github.com/smartmontools/smartmontools"
# The drivedb/8.0 branch, which smartmontools keeps updating between releases.
DRIVEDB_BRANCH = "drivedb/8.0"
DRIVEDB_COMMIT = "7c784fff5accda88c8fb66c9d678f30dfa04eaf9"
DRIVEDB_DATE = "2026-11-29"
DRIVEDB_FILE = "drivedb/drivedb.h"
DRIVEDB_SHA256 = "43cbd6cffb1eacaac238f5feca2b530804565e6431eb13990cd1283ba1e57331"
DRIVEDB_URL = (f"https://raw.githubusercontent.com/smartmontools/smartmontools/"
               f"{DRIVEDB_COMMIT}/{DRIVEDB_FILE}")


def drivedb(cache: pathlib.Path, offline: bool) -> str:
    path = cache / "smartmontools" / DRIVEDB_COMMIT / "drivedb.h"
    if not path.exists():
        if offline:
            raise SystemExit(f"no hay copia de drivedb.h en {path} y se pidió --offline")
        print(f"  bajando drivedb.h de {DRIVEDB_BRANCH} ({DRIVEDB_COMMIT[:7]})…", file=sys.stderr)
        request = urllib.request.Request(DRIVEDB_URL,
                                         headers={"User-Agent": "silux-gen-smart-units"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != DRIVEDB_SHA256:
        raise SystemExit(f"{path} no es el drivedb.h esperado (sha256 {digest})")
    return data.decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="no baja nada")
    parser.add_argument("--cache", type=pathlib.Path, default=DEFAULT_CACHE)
    args = parser.parse_args()
    source = drivedb(args.cache, args.offline)
    said = version(source)
    if said is None:
        raise SystemExit("drivedb.h sin línea de versión")
    rows, left_out = [], []
    for row in table(source):
        try:
            re.compile(row["model"])
            re.compile(row["firmware"] or "")
        except re.error:
            # Python's re doesn't take it: Silux couldn't match it either.
            left_out.append(row["family"])
            continue
        rows.append(row)
    salida = {
        "schema": 4,
        "sources": {"smartmontools": {
            "repo": REPO, "branch": DRIVEDB_BRANCH, "commit": DRIVEDB_COMMIT,
            "date": DRIVEDB_DATE, "file": DRIVEDB_FILE}},
        "revision": said[0],
        "drives": rows,
    }
    OUTPUT.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"  {len(rows)} familias de drivedb.h r{said[0]} → {OUTPUT.relative_to(ROOT)}",
          file=sys.stderr)
    for family in left_out:
        print(f"  fuera (su expresión no compila en Python): {family}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
