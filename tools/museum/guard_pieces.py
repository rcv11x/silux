"""What of the guard comes from outside, whose it is and under which licence: the mesh, the bones
and the features of MakeHuman, and one of its skins. All the rest of him is made here.

    python3 tools/museum/guard_pieces.py [--pin]

It checks that each file is the one `guard_pieces.json` lists, by its SHA-256; with `--pin`, it
writes the list out of what `guard_body.py` and `guard_skin.py` use. The files stay out of the
repository, as the scanned materials do. No Blender.
"""

import argparse
import json
import pathlib
import sys

from fetch_materials import sha256
from guard_body import FEATURES, FOLDER
from guard_skin import PIECES, SKIN

LIST = pathlib.Path(__file__).resolve().parent / "guard_pieces.json"
ABOUT = {
    "about": "What of the guard comes from outside, taken on 2026-12-27. All CC0 1.0: "
    "https://github.com/makehumancommunity/makehuman/blob/master/LICENSE.ASSETS.md",
    # As the head of `base.obj` says.
    "author": "The MakeHuman team (Data Collection AB, Joel Palmius and Jonas Hauquier)",
    "licence": "CC0 1.0",
}
FROM = {
    "mesh": "https://github.com/makehumancommunity/makehuman, makehuman/data: 3dobjs, rigs",
    "features": "https://github.com/makehumancommunity/makehuman, makehuman/data/targets",
    "skin": "https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/"
    "makehuman_system_assets_cc0.zip, skins/middleage_caucasian_male",
}


def used():
    """Every file that is read, by which part it is of."""
    ears = {f"{side}-ear-scale-incr" for side in "lr"}
    features = sorted(ears | {name for name, share in FEATURES.items() if share})
    return {
        "mesh": [FOLDER / name for name in ("base.obj", "default.mhskel", "default_weights.mhw")],
        "features": [FOLDER / "rasgos" / f"{name}.target" for name in features],
        "skin": [PIECES / SKIN],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pin", action="store_true", help="write the list anew")
    found = {
        part: {"source": FROM[part], "files": {path.name: sha256(path) for path in paths}}
        for part, paths in used().items()
    }
    if parser.parse_args().pin:
        text = json.dumps({**ABOUT, "parts": found}, indent=2, ensure_ascii=False) + "\n"
        LIST.write_text(text, encoding="utf-8")
    listed = json.loads(LIST.read_text(encoding="utf-8"))["parts"]
    wrong = [
        name
        for part, told in found.items()
        for name, digest in told["files"].items()
        if listed[part]["files"].get(name) != digest
    ]
    for name in wrong:
        print(f"{name} isn't the listed file", file=sys.stderr)
    if not wrong:
        print(f"{sum(len(told['files']) for told in found.values())} files, and all as listed")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
