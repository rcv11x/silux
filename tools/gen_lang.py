#!/usr/bin/env python3
"""Mantiene al día los archivos de idioma a partir de lo que dice el código.

    python3 tools/gen_lang.py            # informe: qué falta y qué sobra
    python3 tools/gen_lang.py --write    # actualiza los .json

Recorre el código buscando las llamadas a `_()` y compara las claves que
encuentra con las que hay en `silux/db/lang/*.json`. El español es un archivo
más: las claves son símbolos, así que `es.json` es el que dice qué frase
castellana lleva cada una. Lo que falta se añade con la traducción
vacía; lo que sobra —texto que se cambió o se quitó del programa— se saca a un
bloque aparte al final del informe en vez de borrarse sin avisar, porque
puede ser una cadena que solo cambió de sitio.

No se extrae cualquier cadena del código, solo las que ya están envueltas en
`_()`. Adivinar cuáles son texto de interfaz y cuáles son claves internas es
justo el tipo de cosa que sale mal en silencio: un `"amdgpu"` traducido rompe
la detección de la gráfica y nadie lo relaciona con el idioma.
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import sys
from typing import Iterable, Optional

RAIZ = pathlib.Path(__file__).resolve().parent.parent
LANG = RAIZ / "silux" / "db" / "lang"

# Where interface text can be: the whole package but its tables and language
# files (`db/`). Only what is already wrapped in `_()` is taken, so the
# machine's data is never at risk; a list of modules missed those that
# translate and weren't in it.
FUENTES = ("silux",)
NOT_SOURCES = ("silux/db",)

# Keys no code uses, kept on purpose. The polkit rule's message: root writes
# the rule and can't read the AppImage's language files, so
# `privileged/instalar.py` carries a copy, and `tests/test_privileged.py` keeps
# the two equal.
KEPT = frozenset({"perm.polkit.message"})


# Tablas de opciones cuyo texto se traduce al montar el desplegable, con
# `_(label)` sobre una variable. El extractor solo ve literales, así que estas
# se declaran aquí: sin ellas desaparecerían de los archivos en la siguiente
# pasada y los desplegables volverían al español a mitad de una interfaz en
# inglés.
TABLAS = {
    "silux/ui/pages/settings.py": ("THEMES", "UNITS", "DENSITIES",
                                   "FONT_SCALES", "ACCENTS", "NETWORK_UNITS",
                                   "AUTORIA", "CONSTRUIDO_CON", "DATOS_DE_TERCEROS"),
    "silux/ui/app.py": ("SECTIONS",),
    "silux/model.py": ("CATEGORIES", "CATEGORY_ORDER"),
    "silux/ui/pages/memory.py": ("MODULE_FIELDS", "TIMING_HEADERS"),
    "silux/ui/pages/cpu.py": ("PROCESSOR_FIELDS", "CLOCK_FIELDS"),
    "silux/ui/sensortree.py": ("COLUMNS",),
    "silux/providers/dmi.py": ("CHASSIS_TYPES", "_ALIMENTACION"),
    "silux/providers/hwmon.py": ("GPU_LABELS", "_POWER_SUPPLIES"),
    "silux/providers/drm.py": ("BLIND_DRIVERS", "INTEL_NOTICES", "INTEL_ENGINES"),
    # Las frases de lo que no aplica a una tarjeta. El resto de claves de esa
    # página se salvan solas porque además aparecen como literal al rellenar
    # cada ficha; estas solo viven aquí y se traducen con `_(frase)`, así que
    # sin declararlas la primera poda se las llevaba.
    "silux/ui/pages/graphics.py": ("NA_SIN_VRAM", "NA_INTEGRADA", "NA_VENTILADOR_DEL_EQUIPO"),
    # What kind of data kept the annex from being written, or took a file out.
    "silux/render.py": ("ANNEX_WHAT",),
}


def cadenas_de_tablas() -> dict[str, list[str]]:
    """El primer elemento de cada par de las tablas de opciones."""
    encontradas: dict[str, list[str]] = {}
    for origen, nombres in TABLAS.items():
        ruta = RAIZ / origen
        if not ruta.is_file():
            continue
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Assign):
                destinos = nodo.targets
            elif isinstance(nodo, ast.AnnAssign):
                destinos = [nodo.target]
            else:
                continue
            if not any(isinstance(t, ast.Name) and t.id in nombres
                       for t in destinos) or nodo.value is None:
                continue
            for hijo in ast.walk(nodo.value):
                if not isinstance(hijo, (ast.Tuple, ast.Dict)):
                    continue
                # De un par se coge el lado que parece clave, no el primero.
                # Los dos órdenes existen y son igual de naturales: un
                # desplegable es (etiqueta, valor guardado) y la ficha de
                # créditos es (nombre propio, para-qué). Dando por hecha la
                # posición, «Acerca de» salía con `about.author` en pantalla.
                elementos = (hijo.values if isinstance(hijo, ast.Dict)
                             else hijo.elts)
                for elemento in elementos:
                    if (isinstance(elemento, ast.Constant)
                            and isinstance(elemento.value, str)
                            and "." in elemento.value
                            and " " not in elemento.value):
                        encontradas.setdefault(elemento.value, []).append(origen)
    return encontradas


def cadenas_del_codigo() -> dict[str, list[str]]:
    """Cada cadena envuelta en `_()`, con los archivos donde aparece."""
    encontradas: dict[str, list[str]] = {}
    for origen in FUENTES:
        ruta = RAIZ / origen
        archivos = sorted(ruta.rglob("*.py")) if ruta.is_dir() else [ruta]
        for archivo in archivos:
            if not archivo.is_file() or _not_a_source(archivo):
                continue
            try:
                arbol = ast.parse(archivo.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            for nodo in ast.walk(arbol):
                if not (isinstance(nodo, ast.Call)
                        and isinstance(nodo.func, ast.Name)
                        and nodo.func.id == "_"
                        and nodo.args):
                    continue
                # La clave puede venir elegida con un condicional:
                # `_("sensors.count.one" if n == 1 else "…many")`. De ahí
                # solo son claves las dos ramas: el literal de la
                # comparación —`kind == "wifi"`— es un valor interno, y
                # recogerlo metía «wifi» y «data» en los archivos de idioma.
                primero = nodo.args[0]
                literales = ([primero] if isinstance(primero, ast.Constant)
                             else [n for rama in (primero.body, primero.orelse)
                                   for n in ast.walk(rama)
                                   if isinstance(n, ast.Constant)]
                             if isinstance(primero, ast.IfExp) else [])
                relativo = str(archivo.relative_to(RAIZ))
                for literal in literales:
                    if isinstance(literal.value, str):
                        encontradas.setdefault(literal.value, []).append(relativo)
    return encontradas


def _not_a_source(path: pathlib.Path) -> bool:
    relative = path.relative_to(RAIZ).as_posix()
    return any(relative == p or relative.startswith(p + "/") for p in NOT_SOURCES)


def _code_files() -> list[pathlib.Path]:
    return [f for f in sorted((RAIZ / "silux").rglob("*.py")) if not _not_a_source(f)]


# A piece of a key: a letter and a dot at least, and no space. Without it an
# f-string like `f"{a}.{b}"` or `f"{x} MB"` would match every key.
KEY_PIECE = re.compile(r"^(?=.*[A-Za-z])(?=.*\.)[^\s]+$")


def _pattern(parts: list) -> Optional[re.Pattern]:
    """The keys an f-string or a `+` can build: its literal parts as they are,
    the rest as anything. None if no literal part looks like a key's."""
    literal = "".join(p.value for p in parts
                      if isinstance(p, ast.Constant) and isinstance(p.value, str))
    if not KEY_PIECE.match(literal):
        return None
    return re.compile("".join(
        re.escape(p.value) if isinstance(p, ast.Constant) and isinstance(p.value, str)
        else ".+" for p in parts))


def written_in_the_code() -> tuple[set[str], list[re.Pattern]]:
    """Every string literal of the package's code, and the keys its f-strings
    and `+` can build. Read with `ast`, so a comment names nothing, and a key
    is whole: `net.active` isn't in `"net.active2"`."""
    literals: set[str] = set()
    patterns: list[re.Pattern] = []
    for path in _code_files():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literals.add(node.value)
                continue
            if isinstance(node, ast.JoinedStr):
                parts = list(node.values)
            elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                parts = [node.left, node.right]
            else:
                continue
            pattern = _pattern(parts)
            if pattern is not None:
                patterns.append(pattern)
    return literals, patterns


def sin_rastro_en_el_codigo(claves: Iterable[str]) -> list[str]:
    """Of the keys the extractor doesn't see, those no code can reach.

    A translated key can be missing from the extraction for two opposite
    reasons. It may be used through a variable, `_(NEED_TITLES[x])`, and must
    stay: deleting it would put a raw key on screen. Or nobody uses it any
    more, and those pile up: renaming `mem.slots.used` to `memory.slots.used`
    leaves the old one with its translation, indistinguishable from a good one.

    A key lives if the code writes it whole as a string, or builds it: an
    f-string or a `+` whose literal parts it matches (`f"{key}.one"`,
    `f"sys.taint.{bit}"`, `"net.kind." + kind`). Or if it is kept on purpose
    (`KEPT`).
    """
    literals, patterns = written_in_the_code()
    return sorted(clave for clave in claves
                  if clave not in literals and clave not in KEPT
                  and not any(p.fullmatch(clave) for p in patterns))


def actualizar(codigo: str, cadenas: dict[str, list[str]], escribir: bool,
               podar: Iterable[str] = ()) -> tuple[int, int, int]:
    """Sincroniza un idioma. Devuelve (traducidas, sin traducir, sobrantes)."""
    ruta = LANG / f"{codigo}.json"
    try:
        actual = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        actual = {}

    podar = set(podar)
    nuevo = {texto: actual.get(texto, "") for texto in sorted(cadenas)}
    sobrantes = {k: v for k, v in actual.items()
                 if k not in cadenas and v and k not in podar}

    # Lo que ya está traducido no se borra aunque el extractor no lo encuentre.
    # Puede ser una cadena que cambió de sitio, o una que se traduce con una
    # variable y aquí no se ve; en cualquier caso, tirar el trabajo de alguien
    # sin preguntar es lo peor que puede hacer esta herramienta. Se queda y se
    # dice cuántas son, para que quien mire decida.
    nuevo.update(sobrantes)
    nuevo = dict(sorted(nuevo.items()))

    if escribir:
        LANG.mkdir(parents=True, exist_ok=True)
        # `ensure_ascii=False` para que las tildes se lean en el diff de
        # GitHub, que es donde se van a revisar estos archivos.
        ruta.write_text(
            json.dumps(nuevo, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    hechas = sum(1 for v in nuevo.values() if v)
    return hechas, len(nuevo) - hechas, len(sobrantes)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true",
                        help="escribe los cambios en los .json")
    parser.add_argument("--podar", action="store_true",
                        help="borra además las claves que ya no aparecen "
                             "escritas en ninguna parte del código")
    args = parser.parse_args(argv)

    cadenas = cadenas_del_codigo()
    tablas = cadenas_de_tablas()
    for texto, donde in tablas.items():
        cadenas.setdefault(texto, []).extend(donde)
    print(f"  {len(cadenas)} cadenas traducibles "
          f"({len(tablas)} de tablas de opciones)")

    idiomas = sorted(p.stem for p in LANG.glob("*.json")) if LANG.is_dir() else []
    if not idiomas:
        idiomas = ["es", "en"]

    # Lo que sobra, separado en dos: lo que se usa con una variable y hay que
    # conservar, y lo que ya no menciona nadie.
    de_referencia = json.loads((LANG / "es.json").read_text(encoding="utf-8"))
    muertas = sin_rastro_en_el_codigo(k for k in de_referencia
                                      if k not in cadenas)

    for codigo in idiomas:
        hechas, faltan, sobran = actualizar(
            codigo, cadenas, args.write, muertas if args.podar else ())
        estado = f"  {codigo}: {hechas} traducidas, {faltan} sin traducir"
        if sobran:
            estado += (f", {sobran} que se traducen con una variable "
                       "(se conservan)")
        print(estado)

    if muertas:
        print(f"\n  {len(muertas)} claves que ya no aparecen en el código:")
        for clave in muertas:
            print(f"    {clave}")
        if not args.podar:
            print("  (con --podar se borran)")

    if not args.write:
        print("\n  (informe; con --write se actualizan los archivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
