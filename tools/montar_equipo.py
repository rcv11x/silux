#!/usr/bin/env python3
"""Ejecuta una orden con un equipo volcado montado, como lo montan los tests.

    python3 tools/montar_equipo.py i5-10400 python3 -m silux.ui.app --page Gráficos
    python3 tools/montar_equipo.py 5800x3d python3 -m silux.cli --json

`SILUX_SYSROOT` apuntando a la carpeta del repositorio no es lo mismo: git no
guarda carpetas vacías, y un volcado tiene muchas que cuentan (el
`drm/renderD128` de una gráfica es una). Con la variable a pelo, la integrada
del i5-10400 sale sin sus 23 unidades de ejecución, que están grabadas, y la
captura enseña un guion que el equipo de verdad no enseña. `montado`, de
`volcar_equipo.py`, copia el volcado, rehace las carpetas vacías y quita el
permiso a lo que no se dejaba leer; esto es su puerta desde la terminal.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from tools import volcar_equipo  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("nombre", help="la carpeta del volcado: i5-10400, 5800x3d…")
    parser.add_argument("orden", nargs=argparse.REMAINDER,
                        help="lo que se ejecuta con el volcado montado")
    args = parser.parse_args(argv)
    carpeta = volcar_equipo.DESTINO / args.nombre
    if not (carpeta / volcar_equipo.MANIFEST).is_file():
        parser.error(f"no hay ningún volcado que se llame {args.nombre}")
    if not args.orden:
        parser.error("falta la orden")
    # The order gets folders of its own, as the tests' windows do: with this
    # user's, a dump's report carried this machine's processor tests.
    with volcar_equipo.mounted(carpeta), tempfile.TemporaryDirectory() as home:
        own = {name: os.path.join(home, folder) for name, folder in (
            ("XDG_DATA_HOME", "data"), ("XDG_CONFIG_HOME", "config"),
            ("XDG_STATE_HOME", "state"), ("XDG_CACHE_HOME", "cache"))}
        # The dump's variable is already set in this process; the order
        # inherits it.
        return subprocess.run(args.orden, env={**os.environ, **own}).returncode


if __name__ == "__main__":
    sys.exit(main())
