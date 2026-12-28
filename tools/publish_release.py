#!/usr/bin/env python3
"""The only way a release is published: it checks everything, then does it.

    python3 tools/publish_release.py CARPETA NOTAS              # what it would do
    python3 tools/publish_release.py CARPETA NOTAS --publicar   # asks, and does it

CARPETA is what `gh run download -n appimages` left from the CI of the
publishing commit; NOTAS, the release's notes. The tag isn't asked for: it is
the version this code says. So what it guards against can't happen: an
AppImage that calls itself the previous version, to which the updater would
offer the release forever.

It refuses unless the version is newer than the last one published, heads
both CHANGELOGs, and is what every AppImage says; unless they were built from
this very commit, it is `master`'s and its CI passed; and unless the notes
are finished and have every point of the version's CHANGELOG, in English and
in Spanish. The AppImage for ARM is one of them: if it can't go, the version
waits, or comes out without it on purpose (`--sin-arm`). Without `--publicar`
it publishes nothing: it shows what it would. With it, the author writes the
OK at that moment, «publicar 2026.12.23», at a terminal. That stops a slip or
a script that didn't mean to, not somebody set on it: with their GitHub
session anyone could publish without this tool.
"""

from __future__ import annotations

import argparse
import datetime
import pathlib
import re
import shlex
import subprocess
import sys
from typing import Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import check_version  # noqa: E402
import comprobar_appimages  # noqa: E402

from silux import __version__, updates  # noqa: E402

CHANGELOGS = ("CHANGELOG.md", "CHANGELOG.en.md")
# What the template and the draft leave to be filled in.
UNFINISHED = re.compile(
    r"VERSION\b|\b20\d\d\.\d+\.\d*X+\b|^\s*- (?:\*\*)?(?:…|\.\.\.)|^\s*-\s*$|<!--|"
    r"\bTODO\b|\bSin publicar\b|\bUnreleased\b", re.MULTILINE)


def ask(*words: str) -> Optional[str]:
    """What a command says; None if it fails or isn't there."""
    try:
        run = subprocess.run(words, cwd=ROOT, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return run.stdout.strip() if run.returncode == 0 else None


def today() -> datetime.date:
    return datetime.date.today()


def day_of(version: str) -> Optional[datetime.date]:
    """The day a version says, or None if there is no such day or it isn't
    written as they are: «2026.21.23», «2026.12.07»."""
    parts = version.split(".")
    if not 3 <= len(parts) <= 4 or any(not p.isdecimal() or p != str(int(p)) for p in parts):
        return None
    try:
        return datetime.date(*map(int, parts[:3]))
    except ValueError:
        return None


def problems_with_the_version(version: str, published: list[str]) -> list[str]:
    order = updates.version_order(version)
    day = day_of(version)
    if order is None or day is None:
        return [f"«{version}» no es una versión: la fecha, AAAA.M.D, y un cuarto número "
                "si corrige otra"]
    # The eve is fine: a few came out just before midnight. Further on, a
    # slip would leave everybody without updates until that day.
    if day > today() + datetime.timedelta(days=1):
        return [f"la versión es {version}, y ese día no ha llegado"]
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
        said = heading[1] if heading else ""
        if said.split()[:1] != [version]:
            found.append(f"{name} empieza por «{said}», no por {version}")
        elif not re.search(r"\(\d{4}-\d\d-\d\d\)$", said):
            found.append(f"a la cabecera de {name} le falta el día: «{said}»")
    return found


def problems_with_the_commit(version: str, head: Optional[str]) -> list[str]:
    if head is None:
        return ["no se ha podido preguntar a git en qué commit está esto"]
    found = []
    changes = ask("git", "--no-optional-locks", "status", "--porcelain", "-uno")
    if changes is None:
        found.append("no se ha podido mirar si hay cambios sin commitear")
    elif changes:
        found.append("hay cambios sin commitear")
    master = ask("git", "ls-remote", "origin", "refs/heads/master")
    if master is None:
        found.append("no se ha podido preguntar a GitHub por `master`")
    elif master.split()[:1] != [head]:
        found.append("este commit no es el último de `master` en GitHub")
    # The packages are there before the tests end: `built`, in a red run.
    runs = ask("gh", "run", "list", "--repo", updates.REPO, "--workflow", "appimage.yml",
               "--commit", head, "--json", "conclusion", "--jq", ".[].conclusion")
    if runs is None:
        found.append("no se ha podido preguntar a GitHub por el CI de este commit")
    elif "success" not in runs.split():
        found.append("este commit no tiene ningún CI en verde")
    # GitHub takes a tag that exists wherever it is, whatever it is told.
    try:
        tagged = check_version.tagged_commit(version)
    except (OSError, subprocess.SubprocessError):
        found.append("no se ha podido preguntar a GitHub por las etiquetas")
    else:
        if tagged and tagged != head:
            found.append(f"la etiqueta {version} ya existe, en otro commit ({tagged[:9]}): "
                         "la release saldría de ese")
    return found


def problems_with_the_notes(version: str, notes: str) -> list[str]:
    found = []
    if left := sorted({match.strip() for match in UNFINISHED.findall(notes)}):
        found.append(f"las notas están sin acabar: {', '.join(left)}")
    linked = set(re.findall(r"/blob/([^/\s]+)/(CHANGELOG(?:\.en)?\.md)", notes))
    for name in CHANGELOGS:
        if (version, name) not in linked:
            found.append(f"las notas no enlazan el {name} de la {version}")
    if others := sorted({tag for tag, _name in linked if tag != version}):
        found.append(f"las notas enlazan el CHANGELOG de otra versión: {', '.join(others)}")
    return found


def problems_with_arm_in_the_notes(notes: str, without_arm: bool) -> list[str]:
    """Each language's table says which file is for ARM, unless there is
    none: then neither names it."""
    english, _mark, spanish = notes.partition("<details>")
    named = [comprobar_appimages.ARM in text for text in (english, spanish)]
    if without_arm and any(named):
        return [f"las notas ofrecen {comprobar_appimages.ARM}, y esta versión sale sin ella"]
    if not without_arm and not all(named):
        return [f"las notas no dicen para qué es {comprobar_appimages.ARM} en los dos idiomas"]
    return []


def points(text: str) -> list[str]:
    """The lines of its lists, whole: one that goes on in the next is one."""
    found: list[str] = []
    going_on = False
    for line in text.splitlines():
        if re.match(r"- ", line):
            found.append(line[2:].strip())
            going_on = True
        elif going_on and re.match(r"\s+\S", line):
            found[-1] += " " + line.strip()
        else:
            going_on = False
    return [" ".join(point.split()) for point in found]


def problems_with_what_is_left_out(version: str, notes: str, root: pathlib.Path = ROOT) -> list[str]:
    """Every point of the version's entry, in both CHANGELOGs, is in the
    notes as written there: the English in the open, the Spanish in the
    <details> under it."""
    english, _mark, spanish = notes.partition("<details>")
    found = []
    for name, said in zip(("CHANGELOG.en.md", "CHANGELOG.md"), (english, spanish)):
        entry = re.search(rf"^## {re.escape(version)}(?=\s|$).*?(?=^## |\Z)",
                          (root / name).read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
        wanted = points(entry[0]) if entry else []
        if not wanted:
            found.append(f"no hay ningún punto de la {version} en {name}")
            continue
        there = set(points(said))
        if left_out := [point for point in wanted if point not in there]:
            found.append(f"a las notas les faltan {len(left_out)} de los {len(wanted)} puntos de {name}, "
                         "o no están igual: " + " · ".join(f"«{point}»" for point in left_out))
    return found


def releases(drafts: bool) -> Optional[list[str]]:
    """The tags of the published releases, or of the drafts."""
    said = ask("gh", "release", "list", "--repo", updates.REPO, "--limit", "100",
               "--json", "tagName,isDraft", "--jq",
               f".[] | select(.isDraft == {str(drafts).lower()}) | .tagName")
    return None if said is None else said.split()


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
    parser.add_argument("carpeta", type=pathlib.Path,
                        help="lo que dejó gh run download -n appimages")
    parser.add_argument("notas", type=pathlib.Path, help="las notas de la release, acabadas")
    parser.add_argument("--titulo", help="si no es la versión: con su nombre en clave")
    parser.add_argument("--publicar", action="store_true",
                        help="publicarla, si todo está bien y lo confirmas al momento")
    parser.add_argument("--sin-arm", action="store_true",
                        help="solo las de x86, a propósito, de un CI lanzado con without_arm: a los "
                             "equipos ARM se les dice que no hay versión nueva para ellos")
    args = parser.parse_args(argv)

    version = __version__
    head = ask("git", "rev-parse", "HEAD")
    published = releases(drafts=False)
    found = [] if published else ["no se ha podido preguntar a GitHub qué hay publicado"]
    found += problems_with_the_version(version, published or [])
    if version in (releases(drafts=True) or []):
        found.append(f"hay un borrador de la {version} en GitHub, quizá de una subida cortada: "
                     "míralo y bórralo antes")
    found += problems_with_the_changelogs(version)
    found += problems_with_the_commit(version, head)
    try:
        notes = args.notas.read_text(encoding="utf-8")
    except OSError as error:
        notes = ""
        found.append(f"no se pueden leer las notas: {error}")
    else:
        found += problems_with_the_notes(version, notes)
        found += problems_with_what_is_left_out(version, notes)
        found += problems_with_arm_in_the_notes(notes, args.sin_arm)
    title = args.titulo or version
    if title.split()[:1] != [version]:
        found.append(f"el título «{title}» no empieza por {version}")
    found += comprobar_appimages.problems(version, args.carpeta, head or "", args.sin_arm)
    if found:
        print("No se publica:\n  " + "\n  ".join(found))
        return 1

    files = [(args.carpeta / name).resolve()
             for name in (*comprobar_appimages.files_of(args.sin_arm), comprobar_appimages.SUMS)]
    command = ["gh", "release", "create", version, *map(str, files), "--repo", updates.REPO,
               "--target", head, "--title", title, "--notes-file", str(args.notas.resolve()),
               "--latest"]
    print(f"Todo bien. Se publicaría:\n"
          f"  versión y etiqueta: {version}, desde {head[:9]}\n"
          f"  en: github.com/{updates.REPO}\n"
          f"  título: {title}\n"
          f"  notas: {args.notas}, {len(notes.splitlines())} líneas\n"
          + "".join(f"  archivo: {file.name}, {file.stat().st_size / 1e6:.1f} MB\n"
                    for file in files)
          + ("  sin la de ARM, a propósito\n" if args.sin_arm else "")
          + f"  orden: {shlex.join(command)}")
    if day_of(version) != today():
        print(f"Ojo: la versión es {version} y hoy es {today():%d-%m-%Y}.")
    if not args.publicar:
        print("Es una prueba: no se ha publicado nada. Para publicarla, la misma orden "
              "con --publicar.")
        return 0
    if not approved(version):
        return 1
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
