"""Downloads the scanned materials the museum uses, and checks each file.

    python3 tools/museum/fetch_materials.py [--to ../museo/texturas]

`materials.json` says where each one comes from, who made it, its licence and
the SHA-256 it has to have; all are CC0 but the moon's map, which is NASA's and
says its own conditions. What is downloaded stays out of the repository. A file that is already there and right isn't downloaded again,
and one that comes wrong is deleted. `--pin` writes down the SHA-256 of the
new ones in the list, the first time they are taken.
"""

import argparse
import hashlib
import json
import pathlib
import sys
import time
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
LIST = HERE / "materials.json"
# A plain name: nothing of whoever runs it goes in the request.
AGENT = {"User-Agent": "museum-materials/1.0"}
MOST_BYTES = 200 * 1024 * 1024


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while piece := file.read(1 << 20):
            digest.update(piece)
    return digest.hexdigest()


def download(url: str, target: pathlib.Path) -> None:
    """To a file beside it first: one cut short never looks finished."""
    if not url.startswith("https://"):
        raise ValueError(f"not https: {url}")
    part = target.with_name(target.name + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as answer:
        with part.open("wb") as file:
            taken = 0
            while piece := answer.read(1 << 18):
                taken += len(piece)
                if taken > MOST_BYTES:
                    raise ValueError(f"more than {MOST_BYTES} bytes: {url}")
                file.write(piece)
    part.replace(target)


def unpack(archive: pathlib.Path, folder: pathlib.Path) -> None:
    """Only the pictures, by their bare name: nothing in the archive decides
    where it is written."""
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as packed:
        for member in packed.infolist():
            name = pathlib.PurePosixPath(member.filename).name
            if name.lower().endswith((".jpg", ".png")) and member.file_size <= MOST_BYTES:
                (folder / name).write_bytes(packed.read(member))


def finer(material: dict, size: str) -> None:
    """The same scan with more points: another file, whose SHA-256 is still to be known."""
    for file in material["files"]:
        if "/jpg/2k/" in file["url"] and file["name"].endswith("_2k.jpg"):
            file["name"] = file["name"].replace("_2k.jpg", f"_{size}.jpg")
            file["url"] = file["url"].replace("/2k/", f"/{size}/").replace("_2k.", f"_{size}.")
            del file["sha256"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--to", type=pathlib.Path, default=HERE.parents[2] / "museo" / "texturas")
    parser.add_argument(
        "--pin", action="store_true", help="write down the SHA-256 of the new files"
    )
    parser.add_argument(
        "--finer", metavar="4k", help="with --pin: the scans of Poly Haven at 2k, at that size"
    )
    args = parser.parse_args()
    listed = json.loads(LIST.read_text(encoding="utf-8"))
    if args.finer:
        for material in listed["materials"].values():
            finer(material, args.finer)
    wrong = 0
    for name, material in listed["materials"].items():
        folder = args.to / name
        folder.mkdir(parents=True, exist_ok=True)
        for file in material["files"]:
            target = folder / file["name"]
            if not target.exists():
                download(file["url"], target)
                time.sleep(0.5)
            found = sha256(target)
            if not file.get("sha256") and args.pin:
                file["sha256"] = found
            if found != file.get("sha256"):
                wrong += 1
                print(f"{name}: {file['name']} isn't the listed file: deleted", file=sys.stderr)
                target.unlink()
                continue
            if target.suffix == ".zip":
                unpack(target, folder)
        print(f"{name}: {material['licence']}, {material['author']}")
    if args.pin:
        LIST.write_text(json.dumps(listed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
