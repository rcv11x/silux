#!/usr/bin/env python3
"""Checks the AppImages of a release before they are published.

    python3 tools/comprobar_appimages.py ETIQUETA CARPETA

CARPETA is what `gh run download -n appimages` left from the publishing
commit's CI:
the two AppImages and `SHA256SUMS`. Both must match their sums and say,
with `--version`, exactly ETIQUETA. An AppImage built before the publishing
commit calls itself the previous version, and the updater compares the tag
with what the AppImage says: it would offer the release forever to whoever
installed it. Exits with 1, saying why, if anything is off.
`tools/publish_release.py`, which publishes, asks it before.
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux import updates  # noqa: E402

APPIMAGES = ("silux-x86_64.AppImage", "silux-x86_64-compat.AppImage")
SUMS = "SHA256SUMS"
# «silux 2026.12.7 (20261207.1a2b3c4d)», «… (20261207.1a2b3c4d-compat)».
VERSION_LINE = re.compile(r"^silux (\S+) \(")


def version_of(output: str) -> str | None:
    """The version an AppImage's `--version` says, from its last line."""
    lines = [line for line in output.splitlines() if line.strip()]
    match = VERSION_LINE.match(lines[-1]) if lines else None
    return match.group(1) if match else None


def commit_of(output: str) -> str | None:
    """The commit an AppImage's `--version` says it was built from."""
    match = re.search(r"\(\d{8}\.([0-9a-f]{7,40})\+?(?:-compat)?\)\s*$", output)
    return match.group(1) if match else None


def problems(tag: str, folder: pathlib.Path, commit: str | None = None) -> list[str]:
    """What stops publishing them as `tag`; with `commit`, also not having
    been built from it."""
    # As the updater reads it, without «v»: a date, or a date and a fourth
    # number for a correction of a published version. Any other tag reaches
    # nobody.
    if tag.startswith("v") or updates.parse_version(tag) is None:
        return [f"«{tag}» no es una versión: AAAA.M.D, o AAAA.M.D.N para corregir "
                "una ya publicada"]
    found = []
    sums_file = folder / SUMS
    if not sums_file.is_file():
        return [f"falta {SUMS} en {folder}"]
    sums = dict(reversed(line.split(maxsplit=1)) for line in
                sums_file.read_text().splitlines() if line.strip())
    sums = {name.strip().lstrip("*"): digest for name, digest in sums.items()}
    for name in APPIMAGES:
        # Whole: a bare name, from its own folder, would be looked for on the PATH.
        path = (folder / name).resolve()
        if not path.is_file():
            found.append(f"falta {name}")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != sums.get(name):
            found.append(f"{name}: no coincide con {SUMS}")
            continue
        path.chmod(path.stat().st_mode | 0o111)
        try:
            run = subprocess.run([str(path), "--version"], capture_output=True,
                                 text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as error:
            found.append(f"{name}: no arranca ({error})")
            continue
        said = version_of(run.stdout + run.stderr)
        if said != tag:
            found.append(f"{name}: dice «{said}» y la etiqueta es «{tag}»")
        built_from = commit_of(run.stdout + run.stderr)
        if re.search(r"\+(?:-compat)?\)\s*$", run.stdout + run.stderr):
            found.append(f"{name}: hecha con cambios sin commitear")
        elif commit is not None and not (built_from and commit.startswith(built_from)):
            found.append(f"{name}: hecha desde {built_from}, y este commit es {commit[:9]}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("etiqueta", help="la de la release, sin «v»: 2026.12.7")
    parser.add_argument("carpeta", type=pathlib.Path, help="lo que dejó gh run download")
    args = parser.parse_args(argv)
    found = problems(args.etiqueta, args.carpeta)
    if found:
        print("No se publica:\n  " + "\n  ".join(found))
        return 1
    print(f"Las dos AppImage coinciden con {SUMS} y dicen {args.etiqueta}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
