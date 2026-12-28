#!/usr/bin/env python3
"""Checks the AppImages of a release before they are published.

    python3 tools/comprobar_appimages.py ETIQUETA CARPETA [--sin-arm]

CARPETA is what `gh run download -n appimages` left from the publishing
commit's CI: the two AppImages for x86, the one for ARM, what that one says
of itself (`silux-aarch64.txt`) and `SHA256SUMS`. All must match their sums
and say, with `--version`, exactly ETIQUETA. An AppImage built before the
publishing commit calls itself the previous version, and the updater compares
the tag with what the AppImage says: it would offer the release forever to
whoever installed it. The one for ARM can't be asked on an x86: the CI asked
it where it was built, and wrote the answer beside its sum.

With `--sin-arm`, the one for ARM must be nowhere, in the sums either: a
version whose sums name it is one its copies would try to download. Exits
with 1, saying why, if anything is off. `tools/publish_release.py`, which
publishes, asks it before.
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

APPIMAGES = (updates.NORMAL, updates.COMPAT)
ARM = updates.ARM
# Its sum and its `--version`, a line each, as the CI wrote them on an ARM.
ARM_SAYS = "silux-aarch64.txt"
SUMS = "SHA256SUMS"
WITHOUT_ARM = ("gh workflow run appimage.yml --ref master -f without_arm=true, y luego "
               "--sin-arm con lo que deje")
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


def files_of(without_arm: bool = False) -> tuple[str, ...]:
    """The AppImages a release has."""
    return APPIMAGES if without_arm else (*APPIMAGES, ARM)


def problems_with_what_it_says(name: str, output: str, tag: str, commit: str | None) -> list[str]:
    """What is wrong with an AppImage's `--version`."""
    found = []
    said = version_of(output)
    if said != tag:
        found.append(f"{name}: dice «{said}» y la etiqueta es «{tag}»")
    built_from = commit_of(output)
    if re.search(r"\+(?:-compat)?\)\s*$", output):
        found.append(f"{name}: hecha con cambios sin commitear")
    elif commit is not None and not (built_from and commit.startswith(built_from)):
        found.append(f"{name}: hecha desde {built_from}, y este commit es {commit[:9]}")
    return found


def problems_with_the_one_for_arm(folder: pathlib.Path, digest: str, tag: str,
                                  commit: str | None) -> list[str]:
    """The same of the one for ARM, from what the CI wrote; and that it is
    for ARM."""
    if updates.architecture_of(folder / ARM) != "aarch64":
        return [f"{ARM}: no es una AppImage para ARM de 64 bits"]
    try:
        text = (folder / ARM_SAYS).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [f"falta {ARM_SAYS}, donde el CI apunta qué versión dice {ARM}"]
    if text.split()[:2] != [digest, ARM]:
        return [f"{ARM_SAYS} es de otra AppImage: no lleva la suma de {ARM}"]
    return problems_with_what_it_says(ARM, text, tag, commit)


def problems(tag: str, folder: pathlib.Path, commit: str | None = None,
             without_arm: bool = False) -> list[str]:
    """What stops publishing them as `tag`; with `commit`, also not having
    been built from it. `without_arm`: only the ones for x86, on purpose."""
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
    if without_arm and ARM in sums:
        found.append(f"{SUMS} nombra {ARM}, y los equipos ARM irían a bajar un archivo que no "
                     f"estaría. Lanza el CI sin ella: {WITHOUT_ARM}")
    for name in files_of(without_arm):
        # Whole: a bare name, from its own folder, would be looked for on the PATH.
        path = (folder / name).resolve()
        if not path.is_file():
            found.append(f"falta {name}" + (f". Para publicar sin ella, a propósito: {WITHOUT_ARM}"
                                            if name == ARM else ""))
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != sums.get(name):
            found.append(f"{name}: no coincide con {SUMS}")
            continue
        if name == ARM:
            found += problems_with_the_one_for_arm(folder, digest, tag, commit)
            continue
        path.chmod(path.stat().st_mode | 0o111)
        try:
            run = subprocess.run([str(path), "--version"], capture_output=True,
                                 text=True, timeout=120)
        except (OSError, subprocess.SubprocessError) as error:
            found.append(f"{name}: no arranca ({error})")
            continue
        found += problems_with_what_it_says(name, run.stdout + run.stderr, tag, commit)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("etiqueta", help="la de la release, sin «v»: 2026.12.7")
    parser.add_argument("carpeta", type=pathlib.Path, help="lo que dejó gh run download")
    parser.add_argument("--sin-arm", action="store_true",
                        help="solo las de x86, a propósito, de un CI lanzado sin la de ARM")
    args = parser.parse_args(argv)
    found = problems(args.etiqueta, args.carpeta, without_arm=args.sin_arm)
    if found:
        print("No se publica:\n  " + "\n  ".join(found))
        return 1
    print(f"Las {'dos' if args.sin_arm else 'tres'} AppImage coinciden con {SUMS} y dicen "
          f"{args.etiqueta}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
