#!/usr/bin/env python3
"""The only way a release is published: it checks everything, then does it.

    python3 tools/publish_release.py CARPETA NOTAS              # what it would do
    python3 tools/publish_release.py CARPETA NOTAS --publicar   # asks, and does it

CARPETA is what `gh run download` left from the CI of the publishing commit;
NOTAS, the release's notes. The tag isn't asked for: it is the version this
code says. So what it guards against can't happen: an AppImage that calls
itself the previous version, to which the updater would offer the release
forever.

It refuses unless the version is newer than the last one published, heads
both CHANGELOGs, and is what both AppImages say; unless they were built from
this very commit, and it is `master`'s; and unless the notes are finished.
Without `--publicar` it publishes nothing: it shows what it would. With it,
the author writes the OK at that moment, «publicar 2026.12.23», at a
terminal: a script, or an assistant, can't answer for them.
"""

from __future__ import annotations

import argparse
import datetime
import pathlib
import re
import shlex
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import comprobar_appimages  # noqa: E402

from silux import __version__, updates  # noqa: E402

CHANGELOGS = ("CHANGELOG.md", "CHANGELOG.en.md")
# What the template and the draft leave to be filled in.
UNFINISHED = re.compile(r"VERSION\b|\b20\d\d\.\d+\.\d*X\b|^- (?:\*\*)?…|^<!--", re.MULTILINE)


def ask(*words: str) -> str:
    """What a command says, or nothing if it fails."""
    run = subprocess.run(words, cwd=ROOT, capture_output=True, text=True, timeout=60)
    return run.stdout.strip() if run.returncode == 0 else ""


def problems_with_the_version(version: str, published: list[str]) -> list[str]:
    order = updates.version_order(version)
    if order is None:
        return [f"«{version}» no es una versión que lea el actualizador"]
    newest = max((tag for tag in published if updates.version_order(tag)),
                 key=updates.version_order, default=None)
    if newest is not None and order <= updates.version_order(newest):
        return [f"el código dice {version} y ya está publicada la {newest}: cambia "
                "`__version__` en silux/__init__.py, antes que nada, y construye otra vez"]
    return []


def problems_with_the_changelogs(version: str, root: pathlib.Path = ROOT) -> list[str]:
    found = []
    for name in CHANGELOGS:
        heading = re.search(r"^## (.*)$", (root / name).read_text(encoding="utf-8"), re.MULTILINE)
        if heading is None or heading[1].split()[0] != version:
            found.append(f"{name} empieza por «{heading[1] if heading else ''}», no por {version}")
    return found


def problems_with_the_commit() -> list[str]:
    found = []
    if ask("git", "--no-optional-locks", "status", "--porcelain", "-uno"):
        found.append("hay cambios sin commitear")
    head = ask("git", "rev-parse", "HEAD")
    master = ask("git", "ls-remote", "origin", "refs/heads/master").split()
    if not head or not master or master[0] != head:
        found.append("este commit no es el último de `master` en GitHub")
    return found


def problems_with_the_notes(version: str, notes: str) -> list[str]:
    found = []
    if left := sorted(set(UNFINISHED.findall(notes))):
        found.append(f"las notas están sin acabar: {', '.join(left)}")
    if f"/blob/{version}/CHANGELOG" not in notes:
        found.append(f"las notas no enlazan el CHANGELOG de la {version}")
    return found


def published_tags() -> list[str]:
    said = ask("gh", "release", "list", "--limit", "100", "--json", "tagName",
               "--jq", ".[].tagName")
    return said.split()


def approved(version: str) -> bool:
    """The author's OK, written now, and at a terminal."""
    if not sys.stdin.isatty():
        print("No se publica: el visto bueno se escribe a mano, en una terminal.")
        return False
    phrase = f"publicar {version}"
    try:
        said = input(f"\nPara publicarla, escribe «{phrase}»: ")
    except (EOFError, KeyboardInterrupt):
        said = ""
    if said.strip() != phrase:
        print("No se publica.")
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("carpeta", type=pathlib.Path, help="lo que dejó gh run download")
    parser.add_argument("notas", type=pathlib.Path, help="las notas de la release, acabadas")
    parser.add_argument("--titulo", help="si no es la versión: con su nombre en clave")
    parser.add_argument("--publicar", action="store_true", help="publicarla, si todo está bien y lo confirmas al momento")
    args = parser.parse_args(argv)

    version = __version__
    published = published_tags()
    found = [] if published else ["no se ha podido preguntar a GitHub qué hay publicado"]
    found += problems_with_the_version(version, published)
    found += problems_with_the_changelogs(version)
    found += problems_with_the_commit()
    notes = args.notas.read_text(encoding="utf-8")
    found += problems_with_the_notes(version, notes)
    title = args.titulo or version
    if not title.startswith(version):
        found.append(f"el título «{title}» no empieza por {version}")
    head = ask("git", "rev-parse", "HEAD")
    found += comprobar_appimages.problems(version, args.carpeta, head)
    if found:
        print("No se publica:\n  " + "\n  ".join(found))
        return 1

    today = datetime.date.today()
    if not re.match(rf"{today.year}\.{today.month}\.{today.day}(\.|$)", version):
        print(f"Ojo: la versión es {version} y hoy es {today:%d-%m-%Y}.")
    files = [(args.carpeta / name).resolve()
             for name in (*comprobar_appimages.APPIMAGES, comprobar_appimages.SUMS)]
    command = ["gh", "release", "create", version, *map(str, files), "--target", head,
               "--title", title, "--notes-file", str(args.notas.resolve()), "--latest"]
    print(f"Todo bien. Se publicaría:\n"
          f"  versión y etiqueta: {version}, desde {head[:9]}\n"
          f"  título: {title}\n"
          f"  notas: {args.notas}, {len(notes.splitlines())} líneas\n"
          + "".join(f"  archivo: {file.name}, {file.stat().st_size / 1e6:.1f} MB\n"
                    for file in files)
          + f"  orden: {shlex.join(command)}")
    if not args.publicar:
        print("Es una prueba: no se ha publicado nada. Para publicarla, la misma orden "
              "con --publicar.")
        return 0
    if not approved(version):
        return 1
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
