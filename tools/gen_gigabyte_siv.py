#!/usr/bin/env python3
"""The name of each temperature and fan of Gigabyte boards, by SIV.

    python3 tools/gen_gigabyte_siv.py            # downloads the configs and writes the table
    python3 tools/gen_gigabyte_siv.py --offline  # uses the cached copies

Gigabyte boards put their ITE Super I/O's probes and fan headers where each
board needs them, and the kernel can't know where: it87 and gigabyte_wmi
publish «temp3», «fan2». The out-of-tree it87 driver by Frank Crawford
keeps lm-sensors configs with Gigabyte's own names for each «SIV», an ID
Gigabyte gives each layout, which that driver puts in the chip's name
(`it8688_40050607`), and the list of boards of each SIV. Under GPL-2.0; its
notice is in THIRD_PARTY_NOTICES.md. This writes `silux/db/gigabyte_siv.json`:
each SIV's chips and names, and each board's SIVs.

Only names: a voltage's name is only right with the scale beside it, and
those stay out. A SIV whose stanzas disagree on a channel loses that name.

A new revision is a new IT87_COMMIT, its date and hashes, and running this.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "silux" / "db" / "gigabyte_siv.json"
DEFAULT_CACHE = pathlib.Path.home() / ".cache" / "silux" / "sources"

REPO = "https://github.com/frankcrawford/it87"
IT87_COMMIT = "e4acfda0b104f63d92868ec628775923b1ad9da8"
IT87_DATE = "2026-12-06"
CONFIGS = "Sensors configs/Gigabyte/configs"
# Each file and the platform it's for: the same SIV is one board on AMD and
# another on Intel. X299's two (Skylake-X, Kaby Lake-X) go with Intel; where
# they disagree with it, the channel loses its name.
FILES = {
    "gigabyte-it87-amd.conf":
        ("amd", "fd4905fd17dcf1a0fd21b183117940519b6cc678bc49d7db879194faa39d5030"),
    "gigabyte-it87-intel.conf":
        ("intel", "aed58f735143bd6f62b7493097ad3f12a6c18f066f2caa719f0e87b344caec56"),
    "gigabyte-it87-intel-kabylakex.conf":
        ("intel", "28d41ddd6ac1bb84c4fb71686a88f8bbd038b996e231a5e4131d36f02a50facd"),
    "gigabyte-it87-intel-skylakex.conf":
        ("intel", "5bcdd805bd798fcd3f1e1930036ce3b5db65964556a70093480fb4edb56c1d6a"),
}

SIV_HEADER = re.compile(r"^# SIV 0x([0-9A-Fa-f]{8})\s*$")
BOARD = re.compile(r"^#\s{3,}(\S.*?)\s*$")
CHIP = re.compile(r'"(it\d+)_([0-9a-f]{8})-\*"')
LABEL = re.compile(r'^\s+label\s+((?:temp|fan)\d+)\s+"([^"]+)"\s*$')
NOT_A_BOARD = ("Motherboards:", "Names not currently known")


def parse(text: str, chips: dict, boards: dict) -> None:
    """Adds to `chips` {«it8688_40050607»: {channel: [names]}} and to
    `boards` {board: set of SIVs}, from one file."""
    current_siv = None
    stanza: list[str] = []
    for line in text.splitlines():
        if found := SIV_HEADER.match(line):
            current_siv = found.group(1).lower()
            stanza = []
            continue
        if line.startswith("chip "):
            stanza = [f"{chip}_{siv}" for chip, siv in CHIP.findall(line)]
            for chip in stanza:
                chips.setdefault(chip, {})
            current_siv = None
            continue
        if current_siv and (found := BOARD.match(line)):
            name = found.group(1)
            if not any(name.startswith(word) for word in NOT_A_BOARD):
                boards.setdefault(name, set()).add(current_siv)
            continue
        if stanza and (found := LABEL.match(line)):
            channel, name = found.groups()
            for chip in stanza:
                chips[chip].setdefault(channel, []).append(name)


def table(texts: dict[str, list[str]]) -> dict:
    """`texts`: each platform's files."""
    result = {"sources": {"it87": {"repo": REPO, "commit": IT87_COMMIT, "date": IT87_DATE,
                                   "files": [f"{CONFIGS}/{name}" for name in FILES]}}}
    for platform, its_texts in texts.items():
        chips: dict[str, dict] = {}
        boards: dict[str, set] = {}
        for text in its_texts:
            parse(text, chips, boards)
        if not chips or not boards:
            raise SystemExit("los archivos de it87 no tienen la forma esperada")
        result[platform] = {
            # A channel named two ways is named neither.
            "chips": {chip: {channel: names[0] for channel, names in sorted(labels.items())
                             if len(set(names)) == 1}
                      for chip, labels in sorted(chips.items())},
            "boards": {board: sorted(its) for board, its in sorted(boards.items())},
        }
    return result


def config(cache: pathlib.Path, name: str, offline: bool) -> str:
    path = cache / "it87" / IT87_COMMIT / name
    if not path.exists():
        if offline:
            raise SystemExit(f"no hay copia de {name} en {path} y se pidió --offline")
        print(f"  bajando {name} de it87 ({IT87_COMMIT[:7]})…", file=sys.stderr)
        url = ("https://raw.githubusercontent.com/frankcrawford/it87/"
               f"{IT87_COMMIT}/{urllib.parse.quote(f'{CONFIGS}/{name}')}")
        request = urllib.request.Request(url, headers={"User-Agent": "silux-gen-gigabyte-siv"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != FILES[name][1]:
        raise SystemExit(f"{path} no es el {name} esperado (sha256 {digest})")
    return data.decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="no baja nada")
    parser.add_argument("--cache", type=pathlib.Path, default=DEFAULT_CACHE)
    args = parser.parse_args()
    texts: dict[str, list[str]] = {}
    for name, (platform, _digest) in FILES.items():
        texts.setdefault(platform, []).append(config(args.cache, name, args.offline))
    result = table(texts)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for platform in texts:
        print(f"{OUTPUT.relative_to(ROOT)}: {platform}, {len(result[platform]['chips'])} "
              f"chips, {len(result[platform]['boards'])} placas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
