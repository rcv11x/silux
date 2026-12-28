#!/usr/bin/env python3
"""Empaqueta silux como AppImage: un fichero que se ejecuta sin instalar nada.

    python3 tools/build_appimage.py                 # construye dist/silux-x86_64.AppImage
    python3 tools/build_appimage.py --appdir-only   # solo el árbol, para depurar
    python3 tools/build_appimage.py --keep          # no borra el AppDir al terminar

La gracia de un AppImage es que quien lo prueba no tiene que instalar Python ni
Qt ni saber qué es PySide6: descarga, `chmod +x` y abre. El precio es meter
dentro todo lo que hace falta, y ahí está el trabajo: PySide6 completo son 51 MB
de bindings y Qt arrastra otros 100 en bibliotecas. Casi nada de eso se usa.

Lo que se hace para que quepa:

- **De PySide6, cuatro módulos.** silux solo usa QtCore, QtDBus, QtGui y QtWidgets. Los
  otros treinta (Quick, 3D, Charts, Multimedia, WebEngine) se quedan fuera.
- **Las bibliotecas se resuelven con `ldd`**, no a mano, y se copian solo las
  que hagan falta de verdad. Las que trae cualquier Linux (glibc, X11, los
  drivers gráficos) se dejan al sistema: meterlas dentro es lo que rompe un
  AppImage al abrirlo en otra distribución.
- **De la stdlib de Python se quita lo que no se usa**: los tests del propio
  Python, tkinter, idlelib y compañía suman bastante y no pintan nada aquí.
- **`strip` a todo binario** y compresión zstd del resultado.

Both builds carry a Python from python-build-standalone, which `uv`
downloads already compiled: the standard library's C parts and OpenSSL
linked in, asking only for glibc 2.17. The normal one carries 3.14; the
`--compat` one 3.10, the code's floor, because its PySide6 6.9 predates 3.14.

Lo que más pesa y no se puede quitar es ICU, la tabla de internacionalización
de la que depende Qt: 38 MB en disco. Comprime a una fracción porque son datos
tabulares, así que se queda.
"""

from __future__ import annotations

import argparse
import bisect
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import urllib.request
from typing import Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Una distribución vieja y genérica. Lo que se compila contra una glibc antigua
# funciona en las nuevas, pero no al revés; y sus paquetes van para x86-64
# básico, no para las extensiones que solo tienen los procesadores recientes.
IMAGEN_BASE = "docker.io/library/ubuntu:22.04"
# The compat one's is older: the libraries it takes from its base set its
# glibc floor, 2.30 with these, where PySide6 6.9 alone asks for 2.28. Those
# of 22.04 ask for 2.34, as much as the normal build.
COMPAT_BASE_IMAGE = "docker.io/library/ubuntu:20.04"

# An AppImage carries the binaries of the machine it is built on, so this is
# what it is for: x86-64, or aarch64, whose is a release's too and has no compat.
ARCH = platform.machine()
ARM = ARCH != "x86_64"
# One file for every 64-bit ARM system, the old ones too: built on the compat's
# base. The PySide6 and the Python that go with it, by RANGO_PYSIDE.
ARM_BASE_IMAGE = COMPAT_BASE_IMAGE
# `--trial`, aarch64's alone: one handed to somebody to try. It has another
# name and says so (`updates.TRIAL_MARK`), it is of no release, and it never
# updates itself. Set by `main`, as COMPAT.
TRIAL = False
TRIAL_MARK = "-prueba"

# Se la pone `construir_en_contenedor` a la construcción de dentro, que si no
# no tiene forma de saber dónde está. Sin ella el aviso final recomendaba
# construir en un contenedor a quien acababa de hacerlo.
EN_CONTENEDOR = "SILUX_EN_CONTENEDOR"
DIST = ROOT / "dist"
APPDIR = DIST / "silux.AppDir"
APP_ID = "silux"

# The only Qt modules Silux imports; the rest is left out. QtDBus keeps the
# machine awake during a test (`inhibit.py`). A test compares this list with
# what the code imports.
QT_MODULES = ("QtCore", "QtDBus", "QtGui", "QtWidgets")

# Plugins de Qt sin los que la ventana no abre o se ve mal.
QT_PLUGINS = (
    "platforms",         # wayland y xcb: sin esto no hay ventana
    "imageformats",      # el icono es un SVG
    "iconengines",
    "wayland-shell-integration",
    "wayland-decoration-client",
    "wayland-graphics-integration-client",
)

# `platformthemes` se queda fuera a propósito: arrastra GTK entero y los iconos
# de Breeze, unos 40 MB, para integrar el programa con el tema del escritorio.
# silux fija el estilo Fusion en `ui/theme.py` y se pinta él mismo, así que no
# lo usaría de todas formas.

# De `platforms`, todos menos el de VNC, que sirve la ventana por la red: es
# el único que pide QtNetwork, y QtNetwork arrastra Kerberos y `libresolv`,
# que es de glibc. Silux no se usa así.
PLATAFORMAS_FUERA = ("libqvnc.so",)

# De `imageformats` solo estos. Los demás tiran de los códecs de vídeo del
# sistema (x265, aom, SVT-AV1) que suman otros 35 MB por poder abrir un HEIF o
# un AVIF que aquí no se abre nunca.
IMAGEFORMATS = ("qsvg", "qico", "qjpeg", "qgif")

# Bibliotecas que trae cualquier Linux de escritorio. Empaquetarlas es la causa
# más común de que un AppImage funcione en la máquina donde se hizo y en
# ninguna otra: la copia de dentro choca con los drivers de fuera.
# Bibliotecas que se dejan al anfitrión. Se comparan por principio de nombre,
# no por subcadena: escrito como "libxcb" a secas, el filtro también descartaba
# libxcb-cursor, libxcb-icccm y las otras nueve auxiliares que necesita el
# plugin xcb de Qt. No son parte del protocolo con el servidor X, son utilidades
# que muchas distribuciones no instalan de serie, y sin ellas el programa no
# levanta ventana: «xcb-cursor0 or libxcb-cursor0 is needed».
DEL_SISTEMA = (
    # El tiempo de ejecución de C y C++, que tiene que ser el del sistema.
    # `libutil` también es de glibc: la pide el Python de python-build-standalone.
    # `libresolv`, igual: hoy no la pide nada de dentro, y si algo la pide, la
    # del sistema.
    "libc.so", "libm.so", "libpthread.so", "libdl.so", "librt.so",
    "libutil.so", "libresolv.so", "ld-linux", "libgcc_s.so", "libstdc++.so",
    # Aceleración gráfica: esto es el driver de la tarjeta que haya puesta.
    "libGL.so", "libGLX.so", "libGLdispatch.so", "libEGL.so", "libOpenGL.so",
    "libdrm.so", "libgbm.so",
    # Quien habla con el servidor gráfico y con el bus del escritorio. Estas
    # sí van por protocolo y deben ser las de la máquina.
    "libX11.so", "libX11-xcb.so", "libxcb.so", "libdbus-1.so",
    "libwayland-client.so", "libwayland-cursor.so", "libwayland-egl.so",
    "libwayland-server.so",
    # Con estado en /run y /sys.
    "libudev.so", "libselinux.so",
    # Las fuentes de la máquina, con la configuración que su fontconfig sabe
    # leer: una copia vieja dentro llena la terminal de avisos con la de una
    # distribución al día. La lista de exclusión de AppImage las deja fuera
    # por lo mismo, y cualquier escritorio las trae.
    "libfontconfig.so", "libfreetype.so",
    # Nothing inside asks for expat: it came in as fontconfig's. A copy inside
    # takes the place of the system's for fontconfig and for the graphics
    # drivers, and a newer Mesa needs symbols an older expat doesn't have.
    "libexpat.so",
)

# De la biblioteca estándar de Python: lo que no se usa y ocupa.
STDLIB_FUERA = (
    # `site-packages` es lo primero de la lista y por un buen motivo: vive
    # dentro de la biblioteca estándar y contiene todo lo que el usuario haya
    # instalado con pip. Copiarla entera metía 300 MB de paquetes ajenos (el
    # PySide6 completo entre ellos, justo el que se está podando) en un
    # AppImage que solo necesita la stdlib.
    "site-packages", "dist-packages",
    "test", "tests", "idlelib", "tkinter", "turtledemo", "lib2to3",
    "ensurepip", "pydoc_data", "distutils", "unittest/test",
    "config-*", "__pycache__", "*.pyc",
)

# Módulos de extensión de la biblioteca estándar que este programa no usa y
# que arrastran media distribución detrás: `nis` se lleva Kerberos entero,
# `_curses` la terminfo, `_tkinter` medio Tcl. Se quitan para no copiar sus
# dependencias, no por lo que ocupan ellos. `_ssl` no está: sin él no se abre
# ninguna URL `https://`, y el actualizador habla con GitHub. Lo comprueba
# `comprobar_tls` en cada construcción. En el 3.14 casi todos van dentro del
# intérprete y no se pueden quitar, pero tampoco arrastran nada: van enlazados
# estáticamente. `_sqlite3` sí va: el historial de las gráficas es una base
# SQLite (`history_store`), y su `libsqlite3` sale con él por las dependencias.
DYNLOAD_FUERA = (
    "nis", "ossaudiodev", "audioop", "spwd", "_dbm", "_gdbm", "_tkinter",
    "_curses", "_curses_panel", "readline", "_crypt",
    "_test", "_xx", "xx",
)

# Qué PySide6 se empaqueta. Sin `--compat` la última que funciona, que es la
# que trae los arreglos de Qt —los de Wayland, sobre todo, que es donde más se
# mueve—. Con `--compat`, la última serie que sigue compilándose para x86-64 a
# secas.
#
# El normal no lleva techo porque lleva Python 3.14. La 6.12.0 resta una
# referencia a `None` en cada método que devuelve `void`; desde 3.12 `None` es
# inmortal y no se nota, pero en 3.10 el proceso muere con «none_dealloc» al
# pintar la primera gráfica. Y la 6.11 en 3.10 libera dos veces la llamada
# encolada de un `QScrollBar` (docs/empaquetado.md). Con 3.14 dentro, ninguna
# de las dos llega al paquete.
RANGO_PYSIDE = {False: "PySide6>=6.12", True: "PySide6>=6.6,<6.10"}

# Which Python goes in each build, asked of `uv`: the plain `x86_64` variant,
# not v2 or v3, so the processor isn't asked for more than Qt asks. Never the
# base image's own: Ubuntu 22.04's 3.10 needs glibc 2.35 (`hypot`), more than
# the normal build. The CI runs the suite with these two pairs, and
# `tests/test_empaquetado.py` compares its matrix with this table.
PYTHON = {False: "3.14", True: "3.10"}
PYTHON_STANDALONE = "cpython-{version}-linux-" + ARCH + "-gnu"

# aarch64's: the last PySide6 whose wheels ask for glibc 2.31, 6.8.0.2; from
# 6.8.1 on they ask for 2.39 (their names on PyPI: manylinux_2_31 and
# manylinux_2_39). With 2.39, Debian 12 and Ubuntu 22.04 had no window. Its
# Python is the newest those wheels take.
ARM_PYSIDE = "PySide6>=6.8,<6.8.1"
ARM_PYTHON = "3.13"


def pyside_range(compat: bool) -> str:
    """Which PySide6 goes in what is built on this machine."""
    return ARM_PYSIDE if ARM else RANGO_PYSIDE[compat]


def python_version(compat: bool) -> str:
    """Which Python goes in what is built on this machine."""
    return ARM_PYTHON if ARM else PYTHON[compat]

# Lo pone `main` al arrancar. Lo miran el nombre del archivo y la guarda.
COMPAT = False

# Lo que sigue lo escribe `tools/build_appimage.py` cuando el Qt empaquetado
# pide más de lo que garantiza un x86-64. `%%JUEGOS%%` son los nombres tal y
# como los publica `/proc/cpuinfo`. Va justo antes de arrancar la interfaz y
# no antes de repartir los argumentos: el CLI no importa Qt y corre en ese
# procesador, y el `--report` que el mensaje recomienda es lo que se le pide a
# quien no puede abrir el programa.
#
# El idioma se elige como lo elige cualquier programa: `LC_ALL` manda sobre
# `LC_MESSAGES`, y los dos sobre `LANG`. Y la orden que se recomienda lleva
# `$APPIMAGE`, que es el archivo que la persona descargó; `$0` es el AppRun
# dentro del punto de montaje temporal, que desaparece al salir.
GUARDA = """
# --- procesador ------------------------------------------------------------
# Sin esto, un procesador al que le falte alguna de estas instrucciones se
# lleva un «Instrucción ilegal» y un volcado en cuanto Qt toca una cadena, sin
# nada que explique por qué. Qt trae un aviso para el caso y no da tiempo a
# que salga: revienta antes de imprimirlo.
FALTAN=""
if [ -r /proc/cpuinfo ]; then
    for BANDERA in %%JUEGOS%%; do
        grep -qw "$BANDERA" /proc/cpuinfo || FALTAN="$FALTAN $BANDERA"
    done
fi
if [ -n "$FALTAN" ]; then
    ESTE="${APPIMAGE:-$0}"
    DESCARGAS="https://github.com/rcv11x/silux/releases/latest"
    case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
      es*) LINEA="Este procesador necesita la versión compatible: descarga %%NOMBRE%%-compat.AppImage de $DESCARGAS"
           cat >&2 <<FIN
$LINEA

Le faltan instrucciones que pide la versión normal:$FALTAN
Las pide Qt 6.10 en adelante. Las tienen casi todos los PC desde 2010, pero no
los Core 2, los Atom anteriores a 2013, los Athlon II y Phenom II, ni los AMD
Llano y Bobcat. No es un fallo del equipo: la compatible es el mismo programa.

Mientras tanto, esto sí funciona y saca todo el hardware por la terminal:

    $ESTE --report informe.md
FIN
      ;;
      *) LINEA="This processor needs the compatible build: download %%NOMBRE%%-compat.AppImage from $DESCARGAS"
         cat >&2 <<FIN
$LINEA

It is missing instructions the regular build needs:$FALTAN
Qt 6.10 and later require them. Almost any PC from 2010 on has them, but not
Core 2, Atom before 2013, Athlon II and Phenom II, nor AMD's Llano and Bobcat.
Nothing is wrong with your machine: the compatible build is the same program.

In the meantime this works, and dumps all the hardware to the terminal:

    $ESTE --report report.md
FIN
      ;;
    esac
    # Opened with a double click there is no terminal to read that in: the
    # line goes as a desktop notification too, with the system's own
    # libraries and not the AppImage's.
    if [ ! -t 2 ] && command -v notify-send >/dev/null 2>&1; then
        env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH -u QT_PLUGIN_PATH \
            -u QT_QPA_PLATFORM_PLUGIN_PATH notify-send -a Silux Silux "$LINEA" 2>/dev/null || true
    fi
    exit 1
fi
# --- fin procesador --------------------------------------------------------
"""

# ARM's guards: where the AppImage can't go, why. Only in aarch64's AppRun
# (`write_arm_guards`); on a system with a 32-bit kernel nothing inside runs,
# not even this, so that one is told where it is downloaded.
#
# The first goes before anything starts Python: without the system's 64-bit
# loader it ends in «not found», about a file that is there. A 64-bit kernel
# with 32-bit programs is what Raspberry Pi OS (32-bit) boots on a Pi 4 or 5,
# and `uname -m` says «aarch64» there: what tells it is the system's own
# shell, whose fifth byte is 1 in a 32-bit program and 2 in a 64-bit one.
ARM_GUARD_SYSTEM = """
# --- the system's programs -------------------------------------------------
# In Spanish or English, as any program chooses it.
say_why_not() {
    case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
      es*) LINE="$1"; MORE="$2" ;;
      *) LINE="$3"; MORE="$4" ;;
    esac
    printf '%s\\n\\n%s\\n' "$LINE" "$MORE" >&2
    # Opened with a double click there is no terminal to read that in.
    [ -t 2 ] && return 0
    set -- env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH -u QT_PLUGIN_PATH \\
        -u QT_QPA_PLATFORM_PLUGIN_PATH
    if command -v notify-send >/dev/null 2>&1; then
        "$@" notify-send -a Silux Silux "$LINE" 2>/dev/null && return 0
    fi
    if command -v zenity >/dev/null 2>&1; then
        "$@" zenity --error --no-markup --title=Silux --text="$LINE" 2>/dev/null || true
    fi
}
if [ ! -e /lib/ld-linux-aarch64.so.1 ]; then
    if [ "$(head -c 5 /bin/sh | tail -c 1)" = "$(printf '\\001')" ]; then
        say_why_not \\
"Silux necesita un sistema de 64 bits, y este es de 32." \\
"El procesador es de 64 bits, pero el sistema que tiene instalado no: pasa
con la versión de 32 bits de Raspberry Pi OS, por ejemplo. Con la de 64 bits,
Silux sí funciona." \\
"Silux needs a 64-bit system, and this one is 32-bit." \\
"The processor is 64-bit, but the system installed on it isn't: the 32-bit
version of Raspberry Pi OS, for example. Silux does work on the 64-bit one."
    else
        say_why_not \\
"Silux no puede abrirse en este sistema: le falta la biblioteca glibc." \\
"Silux está hecho para sistemas con glibc, como Debian, Ubuntu, Fedora o
Arch. Alpine y postmarketOS usan otra. En NixOS, ábrelo con appimage-run." \\
"Silux can't open on this system: it has no glibc library." \\
"Silux is made for systems with glibc, such as Debian, Ubuntu, Fedora or
Arch. Alpine and postmarketOS use another one. On NixOS, open it with
appimage-run."
    fi
    exit 1
fi
# --- end of the system's programs ------------------------------------------
"""

# The second, before the window alone: the terminal needs no Qt, and runs on
# any 64-bit ARM system with glibc. Help needs nothing, and with nowhere to
# open a window Silux goes on in the terminal by itself. A glibc that doesn't
# say its version is let through.
ARM_GUARD_GLIBC = """
# --- glibc -----------------------------------------------------------------
GLIBC="$(getconf GNU_LIBC_VERSION 2>/dev/null | sed -n 's/^glibc 2\\.\\([0-9][0-9]*\\).*/\\1/p')"
if [ -n "$GLIBC" ] && [ "$GLIBC" -lt %%MINOR%% ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    case "${1:-}" in
      -h|--help) ;;
      *)
        THIS="${APPIMAGE:-$0}"
        say_why_not \\
"La ventana de Silux no puede abrirse: este sistema es demasiado antiguo." \\
"Necesita glibc 2.%%MINOR%% y este sistema tiene la 2.$GLIBC. Debian 11, Ubuntu
20.04 y los posteriores sí la traen. En la terminal, Silux funciona también
aquí y enseña todo el hardware:

    $THIS --report informe.md" \\
"Silux's window can't open: this system is too old." \\
"It needs glibc 2.%%MINOR%%, and this system has 2.$GLIBC. Debian 11, Ubuntu 20.04
and anything newer have it. In the terminal, Silux works here too and shows
all the hardware:

    $THIS --report report.md"
        exit 1 ;;
    esac
fi
# --- end of glibc ----------------------------------------------------------
"""

APPRUN = """#!/bin/sh
# Punto de entrada del AppImage.
# As root, only an environment Silux chose (silux/as_root.py, the same
# list), before anything else runs: with `sudo -E` or `su` without a dash
# the user's PYTHONPATH, the drivers' variables or PATH would choose what
# runs as root. Anything else there and it starts again with nothing but
# that list, a fixed PATH and root's own HOME. Its own variables, set
# below, come after this.
# Where /bin/sh is bash, it imports exported functions, and `command`,
# `env` or `[` could be the user's: undone first. `unset` is a special
# builtin no function can stand in for.
unset -f command env sed grep getent cut id tr test '[' readlink dirname 2>/dev/null
# Not even `id` from the PATH it came with: that would choose it too.
if [ "$(command -p id -u)" = 0 ]; then
    HEREDADO="${PATH:-}"
    PATH=/usr/sbin:/usr/bin:/sbin:/bin
    # Without the names it can't tell what came: it doesn't go on blind.
    if [ ! -r /proc/$$/environ ]; then
        echo "silux: /proc is not readable; as root, Silux needs it" >&2
        exit 1
    fi
    # The terminal's and the language's, only without a path or a format,
    # as sudo keeps them: LANGUAGE=/folder makes gettext load its catalogue
    # from there, LC_ALL=/folder glibc its locale data (silux/as_root.py).
    for NOMBRE in $(tr '\\n\\0' '?\\n' < /proc/$$/environ \\
            | grep -E '^(TERM|LANG|LANGUAGE|LC_[A-Z_]+)=.*[/%]' | sed 's/=.*//'); do
        unset "$NOMBRE"
        HEREDADO=sucio
    done
    # The names as the kernel keeps them, one a variable: through `env`, a
    # value with a newline in it read as two, and the second half as a name
    # that never went away, so it started again forever. An imported
    # function («BASH_FUNC_…») is a name here too, and it starts again.
    SOBRA="$(tr '\\n\\0' '?\\n' < /proc/$$/environ | sed -n 's/=.*//p' | grep -v -x -E 'TERM|LANG|LANGUAGE|LC_[A-Z_]+|NO_COLOR|COLUMNS|LINES|APPIMAGE|APPDIR|ARGV0|OWD|PWD|OLDPWD|SHLVL|_|PATH|HOME|SUDO_UID|SUDO_GID|SUDO_USER|PKEXEC_UID|DOAS_USER|SILUX_SYSROOT')"
    HOGAR="$(getent passwd 0 | cut -d: -f6)"
    if [ -n "$SOBRA" ] || [ "$HEREDADO" != /usr/sbin:/usr/bin:/sbin:/bin ] \\
            || [ "${HOME:-}" != "${HOGAR:-/root}" ]; then
        # Each one whole, spaces and all, and only if it is set: the
        # locale's as glibc names them.
        exec env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME="${HOGAR:-/root}" \\
            ${TERM+"TERM=$TERM"} ${LANG+"LANG=$LANG"} ${LANGUAGE+"LANGUAGE=$LANGUAGE"} \\
            ${LC_ALL+"LC_ALL=$LC_ALL"} ${LC_CTYPE+"LC_CTYPE=$LC_CTYPE"} \\
            ${LC_MESSAGES+"LC_MESSAGES=$LC_MESSAGES"} ${LC_NUMERIC+"LC_NUMERIC=$LC_NUMERIC"} \\
            ${LC_TIME+"LC_TIME=$LC_TIME"} ${LC_COLLATE+"LC_COLLATE=$LC_COLLATE"} \\
            ${LC_MONETARY+"LC_MONETARY=$LC_MONETARY"} ${LC_PAPER+"LC_PAPER=$LC_PAPER"} \\
            ${LC_MEASUREMENT+"LC_MEASUREMENT=$LC_MEASUREMENT"} \\
            ${NO_COLOR+"NO_COLOR=$NO_COLOR"} ${COLUMNS+"COLUMNS=$COLUMNS"} \\
            ${LINES+"LINES=$LINES"} ${APPIMAGE+"APPIMAGE=$APPIMAGE"} \\
            ${APPDIR+"APPDIR=$APPDIR"} ${ARGV0+"ARGV0=$ARGV0"} ${OWD+"OWD=$OWD"} \\
            ${SUDO_UID+"SUDO_UID=$SUDO_UID"} ${SUDO_GID+"SUDO_GID=$SUDO_GID"} \\
            ${SUDO_USER+"SUDO_USER=$SUDO_USER"} ${PKEXEC_UID+"PKEXEC_UID=$PKEXEC_UID"} \\
            ${DOAS_USER+"DOAS_USER=$DOAS_USER"} ${SILUX_SYSROOT+"SILUX_SYSROOT=$SILUX_SYSROOT"} \\
            "$0" "$@"
    fi
fi
AQUI="$(dirname "$(readlink -f "$0")")"
# Where all of this lives, for `silux.system_env` to take it out of what the
# programs of the system inherit. The runtime's APPDIR is not there when the
# AppImage is run extracted.
export SILUX_APPDIR="$AQUI"
export PYTHONHOME="$AQUI/usr"
# Only its own: the AppImage brings all its Python needs, and an empty entry
# is the current folder (a json.py in Descargas, loaded before the standard
# library). «…:$PYTHONPATH» made one with nothing inherited.
export PYTHONPATH="$AQUI/usr/lib/python"
# Not the user's site-packages, whose .pth files run code at start; and from
# Python 3.11 on, no current folder first. `silux.system_env` takes both out
# of what the programs of the system inherit.
export PYTHONNOUSERSITE=1
export PYTHONSAFEPATH=1
# El segundo directorio es para cuando PySide6 trae su propio Qt: el de PyPI
# lo guarda junto a sus módulos y no en el sitio de siempre.
export LD_LIBRARY_PATH="$AQUI/usr/lib:$AQUI/usr/lib/python/PySide6/Qt/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# Que Qt encuentre sus plugins dentro y no los del sistema, que pueden ser de
# otra versión y no cargar.
export QT_PLUGIN_PATH="$AQUI/usr/lib/qt/plugins"
export QT_QPA_PLATFORM_PLUGIN_PATH="$AQUI/usr/lib/qt/plugins/platforms"
# Con qué se arranca. La interfaz es lo normal, pero el volcado en terminal
# tiene que estar a mano: «--report» es lo primero que se le pide a quien dice
# que algo no le sale, y quien usa el AppImage no tiene otra forma de sacarlo.
# Everything else, `--help` and the one-letter options included, goes to
# `silux.launch`, which answers the help itself and sends each option where
# it belongs.
# `-m` mete el directorio desde el que se llama al principio de sys.path, así
# que un `silux/` en la carpeta actual gana al que va dentro del paquete: el
# AppImage ejecutaba código ajeno sin decir nada. Se ve lanzándolo desde una
# copia del repositorio, donde enseñaba la versión del árbol de trabajo en vez
# de la suya.
# The same start as Silux's own children (`silux.pychild.START`, kept equal
# by a test): every relative entry out of the path before anything but `sys`
# is imported. Python 3.10, the compat build's, has no PYTHONSAFEPATH and
# looks for `runpy` on the path.
ARRANQUE='import sys
sys.path[:] = [entry for entry in sys.path if entry.startswith("/")]
import runpy
runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)'

case "${1:-}" in
    --cli) shift; exec "$AQUI/usr/bin/python3" -c "$ARRANQUE" silux.cli "$@" ;;
    --report|--report=*|--json|--sensors|--watch|--db-info|--no-color|--with-identifiers|--version|\
    --send|--send=*|--short|--only|--only=*|--get|--get=*|--without-permissions|\
    --cpu-test|--cpu-test=*|--threads|--threads=*|--duration|--duration=*|\
    --completion|--completion=*)
        exec "$AQUI/usr/bin/python3" -c "$ARRANQUE" silux.cli "$@" ;;
esac
# %%GUARDA%%
# Through silux.launch, which loads no Qt: with no display, the terminal; with
# one, the window once Qt is known to load, and if it can't, why, never a
# traceback (a server without libGL died on «--help»).
exec "$AQUI/usr/bin/python3" -c "$ARRANQUE" silux.launch "$@"
"""

def entrada_de_menu() -> str:
    """La entrada que lleva dentro el AppImage, de donde la copian los
    gestores como AppManager o AppImageLauncher al integrarlo en el menú.

    Sale de `silux/desktop.py`, la misma que escribe el botón de Ajustes: a
    mano en dos sitios se separan, y esta se había quedado sin las palabras
    de búsqueda y con el nombre en minúscula. `Exec=silux` es lo que pide la
    norma del AppImage; cada gestor lo cambia por la ruta del archivo.
    """
    sys.path.insert(0, str(ROOT))
    from silux import desktop

    return desktop.entry_text(desktop.Launcher(
        "appimage", desktop.APP_ID, "Silux", "Silux", (APP_ID,)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--appdir-only", action="store_true",
                        help="construye el árbol pero no lo empaqueta")
    parser.add_argument("--keep", action="store_true",
                        help="conserva el AppDir después de empaquetar")
    parser.add_argument("--compat", action="store_true",
                        help="empaqueta la última serie de Qt que se compila "
                             "para x86-64 a secas, para procesadores "
                             "anteriores a 2008 (Intel) o 2011 (AMD)")
    parser.add_argument("--trial", action="store_true",
                        help="de ARM, para que la pruebe alguien: con otro nombre, "
                             "de ninguna release, y sin actualizarse sola")
    parser.add_argument("--container", metavar="IMAGEN", nargs="?",
                        const=True,
                        help="construye dentro de un contenedor con una "
                             "distribución antigua, para que el resultado "
                             "funcione en procesadores y sistemas viejos")
    parser.add_argument("--pyside-range", action="store_true",
                        help="imprime qué PySide6 hace falta para lo que se "
                             "va a construir, y no hace nada más")
    parser.add_argument("--python-version", action="store_true",
                        help="imprime qué Python va dentro de lo que se va a "
                             "construir, y no hace nada más")
    args = parser.parse_args()

    # Quien construye sin `--container` se trae el PySide6 que tenga puesto,
    # así que el techo hay que ponerlo antes de instalarlo y fuera de aquí. La
    # acción de GitHub lo pregunta por esto en vez de repetir el rango: escrito
    # a mano en los dos sitios es como se le quedó un «>=6.6» sin techo, y con
    # él llegó un Qt que no arranca en los procesadores del paquete compat.
    if args.pyside_range:
        print(pyside_range(args.compat))
        return 0
    if args.python_version:
        print(python_version(args.compat))
        return 0

    if ARM and args.compat:
        parser.error(f"--compat is for x86-64; this machine is {ARCH}")
    if args.trial and not ARM:
        parser.error(f"--trial is for aarch64; this machine is {ARCH}")

    global COMPAT, TRIAL
    COMPAT, TRIAL = args.compat, args.trial

    if args.container:
        imagen = args.container if isinstance(args.container, str) else (
            ARM_BASE_IMAGE if ARM else COMPAT_BASE_IMAGE if args.compat else IMAGEN_BASE)
        return construir_en_contenedor(imagen, args.compat, args.trial)

    if APPDIR.exists():
        shutil.rmtree(APPDIR)
    (APPDIR / "usr" / "bin").mkdir(parents=True)
    (APPDIR / "usr" / "lib").mkdir(parents=True)

    print("· intérprete de Python")
    bibliotecas = copiar_python()
    print("· silux")
    copiar_silux()
    print("· the native module")
    bibliotecas |= copy_native_module()
    print("· PySide6, solo", ", ".join(QT_MODULES))
    bibliotecas |= copiar_pyside()
    print("· Qt's translations")
    copy_qt_translations()
    print("· plugins de Qt")
    bibliotecas |= copiar_plugins()
    print("· bibliotecas compartidas")
    copiar_bibliotecas(bibliotecas)
    print("· strip")
    quitar_simbolos()
    print("· comprobación")
    if not comprobar_tls() or not check_gpuapi_child():
        print(f"No se empaqueta: el AppDir queda en {APPDIR} para mirarlo.",
              file=sys.stderr)
        return 1
    if comprobar_autocontenido():
        # No se empaqueta: un paquete al que le falta una biblioteca arranca
        # aquí, donde está puesta, y no en la máquina de quien lo descarga.
        # Así llegó a la v0.2.0 uno sin siete `libxcb-*`, con el aviso
        # escrito en el registro y el código de salida a cero.
        print(f"No se empaqueta: el AppDir queda en {APPDIR} para mirarlo.",
              file=sys.stderr)
        return 1
    # Before the AppRun is written: what comes out decides whether it gets a
    # guard and what flags it looks for. After the strip, so what ships is
    # what is measured: a stripped library keeps `.dynsym`, and the native
    # module, kept whole, the names of its functions.
    banderas = comprobar_juego_de_instrucciones()
    print("· metadatos")
    escribir_metadatos(banderas)
    if not draw_file_icon():
        print(f"No se empaqueta: el AppDir queda en {APPDIR} para mirarlo.",
              file=sys.stderr)
        return 1
    sellar_build()
    print("· bytecode")
    if not compilar_bytecode():
        print(f"No se empaqueta: el AppDir queda en {APPDIR} para mirarlo.",
              file=sys.stderr)
        return 1

    total = sum(f.stat().st_size for f in APPDIR.rglob("*") if f.is_file())
    print(f"\nAppDir listo: {total / 1024**2:.0f} MB sin comprimir")
    avisar_de_compatibilidad()

    if args.appdir_only:
        print(f"En {APPDIR}")
        return 0

    destino = empaquetar()
    if destino is None:
        return 1
    print(f"\n{destino}  ({destino.stat().st_size / 1024**2:.0f} MB)")
    if not args.keep:
        shutil.rmtree(APPDIR)
    return 0


# Ubuntu's security mirror can list a package its pool doesn't serve: on 9
# December 2026 security.ubuntu.com announced libdbus-1-3 1.12.20-2ubuntu4.3
# and answered 404 for it for hours. archive.ubuntu.com serves the same pool:
# an install that fails is tried once more from there.
APT_INSTALL = """apt_install() {
    apt-get install -y -qq --no-install-recommends "$@" || {
        sed -i 's|http://security.ubuntu.com|http://archive.ubuntu.com|' \\
            "${APT_SOURCES:-/etc/apt/sources.list}"
        apt-get update -qq
        apt-get install -y -qq --no-install-recommends "$@"
    }
}"""

RECETA = APT_INSTALL + """
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
# Las libxcb-* auxiliares hacen falta *instaladas* aunque luego se empaqueten:
# `ldd` solo informa de lo que puede resolver, así que una biblioteca que no
# esté en la imagen no aparece como dependencia y se queda fuera sin ruido.
apt_install \
    python3 python3-pip python3-venv file binutils desktop-file-utils patchelf \
    ca-certificates curl gcc libc6-dev \
    libgl1 libegl1 libdbus-1-3 libfontconfig1 \
    libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
    libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
    libxcb-shape0 libxcb-sync1 libxcb-util1 libxcb-xfixes0 \
    libxcb-xinerama0 libxcb-xinput0 libxcb-xkb1 libsm6 libice6 \
    libwayland-client0 libwayland-cursor0 libwayland-egl1 >/dev/null
# El PySide6 de PyPI viene compilado para manylinux: glibc antigua y x86-64
# básico. El de la distribución iría atado a la versión de Qt del sistema.
#
# La versión la elige quien llama: `--compat` pone el techo de 6.10, y sin él
# se coge la última que funciona. Ver `RANGO_PYSIDE`.
#
# El techo no es capricho. Qt 6.10 pasó a compilarse con `-march=x86-64-v2`, y
# no en rutas aparte que se eligen mirando la CPU, sino en funciones normales:
# `QString`, `QUtf8::convertToUnicode`, `QPainterPath::quadTo`. En un
# procesador sin SSE4.1 el programa se cae con «Instrucción ilegal» antes de
# pintar nada, y ni siquiera llega a salir el aviso que Qt trae para eso.
# x86-64-v2 es Nehalem (2008) en Intel y Bulldozer (2011) en AMD: deja fuera
# los Core 2, los Athlon II y los Phenom II, que es justo la clase de equipo
# cuyo dueño quiere saber qué lleva dentro. 6.9 es la última serie que se
# compila para x86-64 a secas.
#
# Neither build uses the image's Python but python-build-standalone's, which
# `uv` downloads: already compiled, with OpenSSL inside and glibc 2.17 as its
# floor, so it doesn't raise the image's. `copiar_python` then follows the
# virtual environment's link to the real interpreter.
pip3 install --quiet "uv>=0.13,<0.14"
uv venv --quiet --managed-python --python "$SILUX_PYTHON" /opt/silux-python
uv pip install --quiet --python /opt/silux-python/bin/python "$PYSIDE"
# The native module isn't compiled here: both packages install the one file
# built once before either of them (`build_native_module`).
uv pip install --quiet --python /opt/silux-python/bin/python /fuente/dist/native/*.whl
cd /fuente
/opt/silux-python/bin/python tools/build_appimage.py "$@"
"""


def _marca_de_construccion() -> str:
    """La marca de git, leída aquí fuera para pasársela al contenedor."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from silux import _ask_git

    return _ask_git()


def construir_en_contenedor(imagen: str, compat: bool = False, trial: bool = False) -> int:
    """Repite la construcción dentro de una distribución antigua.

    Un AppImage se lleva dentro los binarios de donde se construyó. Hecho en
    una distribución moderna, exige una glibc reciente y las extensiones de
    procesador que ella use, y deja fuera a quien no las tenga. Hecho en una
    antigua, funciona en las dos.
    """
    motor = next((m for m in ("podman", "docker") if shutil.which(m)), None)
    if motor is None:
        print("Hace falta podman o docker para construir en contenedor.\n"
              "  sudo pacman -S podman        (Arch, CachyOS)\n"
              "  sudo dnf install podman      (Fedora)\n"
              "  sudo apt install podman      (Debian, Ubuntu)", file=sys.stderr)
        return 1

    # `flush` porque justo detrás va un proceso que escribe directo: sin él,
    # esta línea se queda en el búfer y sale la última en cuanto la salida
    # se canaliza a un archivo, que es cuando se quiere el registro.
    if build_native_module(motor) != 0:
        return 1
    print(f"· construyendo dentro de {imagen} con {motor}", flush=True)
    DIST.mkdir(parents=True, exist_ok=True)
    # El `pip` de dentro no ve los argumentos de aquí, así que la versión va
    # por entorno; la opción se repite para que el build de dentro sepa cómo
    # llamar al archivo y qué guarda escribir.
    dentro = ["--compat"] * compat + ["--trial"] * trial
    orden = [
        motor, "run", "--rm",
        "-v", f"{ROOT}:/fuente:z",
        "-w", "/fuente",
        "-e", f"PYSIDE={pyside_range(compat)}",
        "-e", "SILUX_PYTHON=" + PYTHON_STANDALONE.format(version=python_version(compat)),
        "-e", f"SILUX_BUILD={_marca_de_construccion()}",
        "-e", f"{EN_CONTENEDOR}=1",
        # Sin esto la salida sale desordenada y no se puede leer: dentro del
        # contenedor la stdout de Python no es un terminal, así que va por
        # bloques y se vuelca entera al final, mientras appimagetool y pip
        # escriben directos. Los pasos aparecían después de empaquetar, que
        # ocurre al revés. Hoy solo confunde; el día que falle un paso, el
        # registro no dirá en cuál.
        "-e", "PYTHONUNBUFFERED=1",
        imagen, "bash", "-c", RECETA, "--", *dentro,
    ]
    resultado = subprocess.run(orden, check=False)
    if resultado.returncode != 0:
        print("La construcción en contenedor falló.", file=sys.stderr)
    return resultado.returncode


def avisar_de_compatibilidad() -> None:
    """Dice en qué máquinas NO va a funcionar lo que se acaba de construir.

    Un AppImage se lleva dentro los binarios de la distribución donde se
    construyó, con sus exigencias. Dos de ellas dejan fuera a mucha gente y no
    se ven hasta que alguien lo ejecuta:

    * **El nivel de ISA.** Algunas distribuciones compilan para `x86-64-v3`,
      que pide AVX2 y compañía: procesadores de 2013 en adelante. En una CPU
      anterior el enlazador se niega a arrancar con un escueto «CPU ISA level
      is lower than required», que no dice de quién es la culpa. CachyOS lo
      hace por omisión, y es justo donde se está desarrollando esto.
    * **La versión de glibc.** Un binario compilado contra una glibc nueva no
      arranca en un sistema con una más vieja, aunque al revés sí funcione.

    Las dos se arreglan igual: construyendo dentro de un contenedor con una
    distribución antigua y genérica. Mientras tanto, al menos que quien
    construye sepa a quién está dejando fuera.
    """
    nivel = _nivel_isa()
    glibc = _glibc_minima()
    if not (nivel or glibc):
        return

    dentro = bool(os.environ.get(EN_CONTENEDOR))
    print("\nCompatibilidad de lo construido:")

    # Cuántos de los avisos son cosas que quien construye puede arreglar. La
    # línea del final se contaba sola —decía «las dos cosas» hubiera salido una
    # o dos— y encima recomendaba lo que se acababa de hacer.
    pendientes = 0

    if nivel and nivel != "x86-64-baseline":
        pendientes += 1
        print(f"  ⚠ Exige {nivel}: no arrancará en procesadores anteriores a "
              f"{'2013 (Haswell / Zen)' if nivel.endswith('v3') else '2009'}.")
        print("    El error que verán es «CPU ISA level is lower than required».")

    if glibc and dentro:
        # Construido en la imagen base, ese suelo es el que se buscaba y no un
        # problema. Marcarlo con un aviso hace dudar de un paquete que está
        # bien, que es justo lo contrario de para lo que existe este bloque.
        print(f"  · Exige glibc {glibc}, la de la imagen base: es el suelo que")
        print("    se buscaba construyendo aquí dentro. Para bajarlo hace falta")
        print("    una base más antigua, no una opción.")
    elif glibc:
        pendientes += 1
        print(f"  ⚠ Exige glibc {glibc} o superior.")

    if not pendientes:
        return
    if dentro:
        # Que quede algo pendiente construyendo ya en la imagen antigua es la
        # sorpresa que hay que contar: no lo arregla el contenedor.
        print("  Y eso construyendo ya dentro del contenedor, así que no lo")
        print("  arregla la imagen: lo pide algo de lo que se está empaquetando.")
    else:
        arreglo = "Se resuelve" if pendientes == 1 else "Las dos se resuelven"
        print(f"  {arreglo} construyendo en un contenedor con una distribución")
        print("  antigua; ver la sección «Compatibilidad» del README.")


def _nivel_isa() -> Optional[str]:
    """El nivel de instrucciones más alto que exige el intérprete empaquetado."""
    binario = APPDIR / "usr" / "bin" / "python3"
    if not binario.exists() or not shutil.which("readelf"):
        return None
    try:
        salida = subprocess.run(["readelf", "-n", str(binario)],
                                capture_output=True, text=True, check=False).stdout
    except OSError:
        return None
    for linea in salida.splitlines():
        if "ISA needed" in linea:
            niveles = [t.strip() for t in linea.split(":", 1)[1].split(",")]
            return niveles[-1] if niveles else None
    return None


def objetos_del_appdir() -> list[pathlib.Path]:
    """Todo lo que dentro del AppDir puede pedirle algo al sistema.

    Es una sola lista y la comparten las dos comprobaciones a propósito. Cuando
    cada una recorría lo suyo, la del juego de instrucciones miraba el AppDir
    entero y la de glibc solo `usr/lib/*.so*`, y las sesenta primeras: el
    intérprete cuelga de `usr/bin` y los módulos de extensión de la biblioteca
    estándar viven en `lib-dynload`, así que la de glibc no veía ni a
    `python3`, que es justo quien pide el símbolo más alto.

    El criterio de qué es un binario es el mismo que ya usaba la de
    instrucciones: o lleva `.so` en el nombre, o tiene el bit de ejecución.
    """
    objetos = []
    for objeto in sorted(APPDIR.resolve().rglob("*")):
        if not objeto.is_file() or objeto.is_symlink():
            continue
        if ".so" not in objeto.name and not objeto.stat().st_mode & 0o111:
            continue
        objetos.append(objeto)
    return objetos


def _glibc_minima() -> Optional[str]:
    """La versión de glibc más alta que pide cualquier objeto del AppDir.

    Sin tope de cuántos se miran y sin quedarse en un directorio. Equivocarse
    aquí solo puede salir en una dirección —decir que hace falta menos glibc de
    la que hace falta—, y esa es la que manda a alguien a descargar un paquete
    que no le va a arrancar. Estuvo diciendo 2.34 cuando eran 2.35, que es la
    diferencia entre que RHEL 9 valga o no valga.
    """
    if not shutil.which("objdump"):
        return None
    mayor = (0, 0)
    for binario in objetos_del_appdir():
        try:
            salida = subprocess.run(["objdump", "-T", str(binario)],
                                    capture_output=True, text=True, check=False).stdout
        except OSError:
            continue
        for pieza in re.findall(r"GLIBC_(\d+)\.(\d+)", salida):
            version = (int(pieza[0]), int(pieza[1]))
            mayor = max(mayor, version)
    return f"{mayor[0]}.{mayor[1]}" if mayor > (0, 0) else None


# -- piezas ------------------------------------------------------------------

def copiar_python() -> set[str]:
    """El intérprete y su biblioteca estándar, sin lo que no se usa.

    Se empaqueta Python entero y no se usa el del sistema porque los bindings
    de PySide6 se compilan contra una versión concreta: los de aquí no cargarían
    en una máquina con otra.
    """
    destino_bin = APPDIR / "usr" / "bin" / "python3"
    shutil.copy2(sys.executable, destino_bin)
    destino_bin.chmod(0o755)
    # python-build-standalone's interpreter carries an RPATH to ../lib, which
    # it doesn't need (it asks only for glibc). An RPATH in the executable is
    # searched before LD_LIBRARY_PATH for every library the process loads, so
    # the graphics drivers' child (`check_gpuapi_child`) got the AppImage's
    # older copies even with the system's library path.
    subprocess.run(["patchelf", "--remove-rpath", str(destino_bin)], check=True)

    origen = pathlib.Path(sysconfig.get_paths()["stdlib"])
    destino = APPDIR / "usr" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}"

    def ignorar(directorio, nombres):
        return {n for n in nombres
                if any(pathlib.PurePath(n).match(patron) for patron in STDLIB_FUERA)}

    shutil.copytree(origen, destino, ignore=ignorar, symlinks=True,
                    ignore_dangling_symlinks=True)

    # Los módulos de extensión de la biblioteca estándar tienen sus propias
    # dependencias, y hasta ahora solo se miraban las del ejecutable. Por eso
    # `_hashlib` se quedaba sin `libcrypto` y `_lzma` sin `liblzma`: dos de las
    # cinco cargas del benchmark reventaban en cualquier máquina que no las
    # trajera puestas, y en las distribuciones con OpenSSL 1.1 eso es siempre.
    # Desde la escala v4 la compresión pesada usa `_bz2`, así que `libbz2` está
    # en la misma situación: sale sola por aquí mientras nadie meta `_bz2` en
    # `DYNLOAD_FUERA`, y si alguien lo mete, la carga revienta en otras
    # máquinas.
    dynload = destino / "lib-dynload"
    bibliotecas = set(dependencias(destino_bin))
    for modulo in sorted(dynload.glob("*.so")) if dynload.is_dir() else ():
        if modulo.name.startswith(DYNLOAD_FUERA):
            modulo.unlink()
            continue
        bibliotecas |= set(dependencias(modulo))
    return bibliotecas


def copiar_silux() -> None:
    destino = APPDIR / "usr" / "lib" / "python" / "silux"
    shutil.copytree(ROOT / "silux", destino,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # La GPL pide que el binario vaya con su licencia, y la BSD-2 de libcpuid
    # que su aviso vaya en lo que acompaña al binario. Los avisos ya van
    # dentro del paquete, junto a la tabla, que es de donde los lee «Acerca
    # de»; aquí, además, donde se buscan en cualquier sistema.
    doc = APPDIR / "usr" / "share" / "doc" / APP_ID
    doc.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", doc / "LICENSE")
    shutil.copy2(ROOT / "silux" / "db" / "THIRD_PARTY_NOTICES.md",
                 doc / "THIRD_PARTY_NOTICES.md")


# The native benchmarks' module is one file for both packages: the processor
# test's score has to be the same whichever of them a machine runs, and that
# takes the same machine code. It is built once, for plain x86-64 and on the
# older of the two bases, so that its glibc floor is the compat's. Its AVX2
# and AVX-512 paths are functions chosen after asking the CPU, named for
# their set (`read_avx2`).
NATIVE_MODULE = "silux_bench"
# «generic» is ARMv8.0 on aarch64, a Cortex-A53's: anything newer, like the LSE
# atomics, goes behind a question to the CPU.
NATIVE_TARGET_CPU = "generic" if ARM else "x86-64"
NATIVE_WHEELS = DIST / "native"

NATIVE_RECIPE = APT_INSTALL + """
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt_install \
    python3 python3-pip ca-certificates curl gcc libc6-dev >/dev/null
pip3 install --quiet "uv>=0.13,<0.14"
uv venv --quiet --managed-python --python "$SILUX_PYTHON" /opt/silux-python
curl -sSf https://sh.rustup.rs | sh -s -- -y -q --profile minimal --default-toolchain none
. "$HOME/.cargo/env"
# Its own target folder: the source's is the host's, of another glibc.
rm -rf /fuente/dist/native
mkdir -p /fuente/dist/native
CARGO_TARGET_DIR=/tmp/silux-bench-target RUSTFLAGS="-C target-cpu=$SILUX_TARGET_CPU" \
    uv build --quiet --wheel --python /opt/silux-python/bin/python \
    --out-dir /fuente/dist/native /fuente/native/silux_bench
echo "$SILUX_NATIVE_SOURCES" > /fuente/dist/native/SOURCES
"""


def native_sources() -> str:
    """What the native module is built from, as one hash: the crate, without
    what building it leaves, and the recipe."""
    import hashlib

    crate = ROOT / "native" / NATIVE_MODULE
    digest = hashlib.sha256(NATIVE_RECIPE.encode())
    for path in sorted(crate.rglob("*")):
        inside = path.relative_to(crate)
        if path.is_file() and inside.parts[0] != "target":
            digest.update(str(inside).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def build_native_module(motor: str) -> int:
    """The native module's wheel in `dist/native`, built in the compat's base
    unless the one there is of these very sources. Both packages install it."""
    wanted = native_sources()
    stamp = NATIVE_WHEELS / "SOURCES"
    if stamp.is_file() and stamp.read_text().strip() == wanted \
            and list(NATIVE_WHEELS.glob("*.whl")):
        print("· the native module: the one already built", flush=True)
        return 0
    print(f"· the native module, in {COMPAT_BASE_IMAGE} with {motor}", flush=True)
    DIST.mkdir(parents=True, exist_ok=True)
    order = [
        motor, "run", "--rm",
        "-v", f"{ROOT}:/fuente:z",
        "-w", "/fuente",
        "-e", "SILUX_PYTHON=" + PYTHON_STANDALONE.format(version=PYTHON[True]),
        "-e", f"SILUX_TARGET_CPU={NATIVE_TARGET_CPU}",
        "-e", f"SILUX_NATIVE_SOURCES={wanted}",
        COMPAT_BASE_IMAGE, "bash", "-c", NATIVE_RECIPE,
    ]
    built = subprocess.run(order, check=False)
    if built.returncode != 0 or len(list(NATIVE_WHEELS.glob("*.whl"))) != 1:
        print("The native module could not be built.", file=sys.stderr)
        return built.returncode or 1
    return 0


def copy_native_module() -> set[str]:
    """The native module, from the interpreter building this, into the
    AppDir; and what it links to. Without it the tests run their simple
    measure, and the build says so."""
    import importlib.util

    spec = importlib.util.find_spec(NATIVE_MODULE)
    if spec is None or spec.origin is None:
        print(f"  without {NATIVE_MODULE}: the memory and disk tests will be the simple ones",
              file=sys.stderr)
        return set()
    origin = pathlib.Path(spec.origin)
    target = APPDIR / "usr" / "lib" / "python"
    target.mkdir(parents=True, exist_ok=True)
    if spec.submodule_search_locations:
        package = origin.parent
        shutil.copytree(package, target / package.name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyi"))
        objects = list((target / package.name).glob("*.so"))
    else:
        shutil.copy2(origin, target / origin.name)
        objects = [target / origin.name]
    found: set[str] = set()
    for item in objects:
        found |= set(dependencias(item))
    return found


def qt_propio() -> list[pathlib.Path]:
    """Dónde busca `ldd` las bibliotecas de Qt además de las del sistema.

    El PySide6 de PyPI trae su propio Qt dentro del paquete; el de una
    distribución usa el del sistema. Sin mirar en los dos sitios, los módulos
    y los plugins aparecen como si no dependieran de nada y el AppImage sale
    sin Qt: arranca con `offscreen`, que apenas necesita nada, y revienta en
    cuanto hay una pantalla de verdad delante.
    """
    import PySide6
    origen = pathlib.Path(PySide6.__file__).parent
    return [origen / "Qt" / "lib", origen]


def copiar_pyside() -> set[str]:
    """Solo los módulos que se usan, y sus bibliotecas."""
    import PySide6
    import shiboken6

    origen = pathlib.Path(PySide6.__file__).parent
    destino = APPDIR / "usr" / "lib" / "python" / "PySide6"
    destino.mkdir(parents=True)


    bibliotecas: set[str] = set()
    (destino / "__init__.py").write_bytes((origen / "__init__.py").read_bytes())
    for modulo in QT_MODULES:
        for fichero in origen.glob(f"{modulo}.*.so"):
            copia = destino / fichero.name
            shutil.copy2(fichero, copia)
            bibliotecas |= set(dependencias(copia, extra=qt_propio()))
        for pyi in origen.glob(f"{modulo}.pyi"):
            pass                          # las anotaciones no hacen falta en tiempo de ejecución

    # shiboken es el puente entre Python y C++; sin él no carga ningún módulo.
    origen_shiboken = pathlib.Path(shiboken6.__file__).parent
    destino_shiboken = APPDIR / "usr" / "lib" / "python" / "shiboken6"
    shutil.copytree(origen_shiboken, destino_shiboken,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyi", "docs"))
    for so in destino_shiboken.rglob("*.so*"):
        bibliotecas |= set(dependencias(so, extra=qt_propio() + [origen_shiboken]))
    return bibliotecas


def qt_translations_dir() -> pathlib.Path:
    import PySide6
    return pathlib.Path(PySide6.__file__).parent / "Qt" / "translations"


def copy_qt_translations() -> None:
    """Qt's texts (a standard dialog's buttons) in each interface language,
    where `silux.ui.qt_translations` looks for them. English is Qt's own."""
    source = qt_translations_dir()
    target = APPDIR / "usr" / "lib" / "python" / "PySide6" / "Qt" / "translations"
    target.mkdir(parents=True, exist_ok=True)
    for language in sorted(p.stem for p in (ROOT / "silux" / "db" / "lang").glob("*.json")):
        if language == "en":
            continue
        qm = source / f"qtbase_{language}.qm"
        if not qm.is_file():
            raise SystemExit(f"falta la traducción de Qt {qm.name} en {source}")
        shutil.copy2(qm, target / qm.name)


def copiar_plugins() -> set[str]:
    raiz = plugins_de_qt()
    if raiz is None:
        print("  aviso: no se encontraron los plugins de Qt", file=sys.stderr)
        return set()

    destino_raiz = APPDIR / "usr" / "lib" / "qt" / "plugins"
    bibliotecas: set[str] = set()
    for nombre in QT_PLUGINS:
        origen = raiz / nombre
        if not origen.is_dir():
            continue
        destino = destino_raiz / nombre
        if nombre == "imageformats":
            destino.mkdir(parents=True)
            # Los archivos se llaman `libqsvg.so`. Y el que no aparezca
            # tumba la construcción: sin `qsvg` la interfaz arranca igual,
            # pero sin un solo icono, y eso no lo ve nadie hasta abrirla.
            for base in IMAGEFORMATS:
                so = origen / f"lib{base}.so"
                if not so.is_file():
                    raise SystemExit(
                        f"falta el complemento de imágenes {so.name} en {origen}")
                shutil.copy2(so, destino / so.name)
        else:
            shutil.copytree(origen, destino,
                            ignore=shutil.ignore_patterns(*PLATAFORMAS_FUERA))
        for so in destino.rglob("*.so"):
            bibliotecas |= set(dependencias(so, extra=qt_propio()))
    return bibliotecas


def copiar_bibliotecas(rutas: set[str]) -> None:
    """Resuelve el cierre de dependencias y copia lo que no trae el sistema."""
    destino = APPDIR / "usr" / "lib"
    pendientes = [r for r in rutas if r]
    vistas: set[str] = set()

    # Los directorios de donde salieron las primeras, para que las siguientes
    # se resuelvan igual: las de Qt dependen unas de otras y viven juntas.
    origenes = {pathlib.Path(r).parent for r in pendientes if r}

    while pendientes:
        ruta = pendientes.pop()
        if ruta in vistas:
            continue
        vistas.add(ruta)
        nombre = os.path.basename(ruta)
        if nombre.startswith(DEL_SISTEMA):
            continue
        copia = destino / nombre
        if not copia.exists():
            try:
                shutil.copy2(ruta, copia, follow_symlinks=True)
            except OSError:
                continue
        pendientes.extend(dependencias(copia, extra=sorted(origenes)))


# Instrucciones que un x86-64 de 2003 no tiene. Están todas por encima de
# SSE2, que es lo único que la arquitectura garantiza; el nivel «x86-64-v2»
# las agrupa y equivale a un Intel de 2008 o un AMD de 2011.
# Cada juego con el nombre que le da `/proc/cpuinfo`, que es donde lo va a
# buscar la guarda del AppRun. El orden importa: se prueba de arriba abajo y
# gana el primero que casa, así que lo específico va antes que lo general.
#
# Solo están las de x86-64-v2, que es el escalón que decide si un equipo de
# antes de 2008 arranca o no. AVX y BMI se probaron y hubo que quitarlas: un
# compilador no las mete sin que se las pidan, así que donde aparecen es casi
# siempre detrás de una pregunta a la CPU hecha dentro de la propia función
# —Qt lo hace así en `QUtf8::convertToUnicode`, zstd en sus bloques—, y eso no
# se ve leyendo el desensamblado. Con ellas dentro, la comprobación marcaba
# igual el paquete bueno y el malo, que es no comprobar nada.
JUEGOS = (
    ("sse4_2", re.compile(r"\b(crc32|pcmpistr\w|pcmpestr\w)\b")),
    ("popcnt", re.compile(r"\bpopcnt\b")),
    ("sse4_1", re.compile(r"\b(pblendw|blendvp[sd]|roundp?[sd]|pmovzx\w+|"
                          r"pmovsx\w+|ptest|pminu[dw]|pmaxu[dw]|pmulld|"
                          r"packusdw|insertps|extractps|mpsadbw|phminposuw)\b")),
    ("ssse3", re.compile(r"\b(pshufb|palignr|phadd\w*|phsub\w*|pmaddubsw|"
                         r"pmulhrsw|psign[bwd]|pabs[bwd])\b")),
    ("pni", re.compile(r"\b(addsubp[sd]|haddp[sd]|hsubp[sd]|lddqu|movddup|"
                       r"movshdup|movsldup)\b")),
)

# Bibliotecas que eligen su camino dentro de la propia función, preguntando a
# la CPU en tiempo de ejecución. Se sabe porque son las de siempre —compresión
# y criptografía, donde media docena de instrucciones deciden el rendimiento— y
# porque llevan décadas corriendo en cualquier procesador. Su `deflate` usa
# CRC32 si lo hay y una tabla si no. Se anotan aparte en vez de esconderlas.
DESPACHO_INTERNO = frozenset({
    "libz.so.1", "libzstd.so.1", "liblz4.so.1", "liblzma.so.5",
    "libcrypto.so.3", "libssl.so.3", "libgcrypt.so.20", "libpng16.so.16",
    "libicuuc.so.73", "libicui18n.so.73", "libicudata.so.73", "libbsd.so.0",
    "libk5crypto.so.3",
})

# The same for aarch64: what an ARMv8.0 like the Cortex-A53 lacks, by
# /proc/cpuinfo's names. By the whole instruction, as objdump writes it. The
# conversions to and from half precision are ARMv8.0's; the rest of its
# arithmetic isn't.
ARM_SETS = (
    ("atomics", re.compile(r"\t(?:casp?|swp|(?:ld|st)(?:add|clr|eor|set|[su]max|[su]min))"
                           r"(?:al|a|l)?[bh]?\t")),
    ("lrcpc", re.compile(r"\tldapu?r\w*\t")),
    ("asimddp", re.compile(r"\t[su]dot\t")),
    ("asimdhp", re.compile(r"\tf(?!cvt)\w+\t(?:v\d+\.[48]h|h\d+,)")),
    ("asimdrdm", re.compile(r"\tsqrdml[as]h\t")),
    ("fcma", re.compile(r"\tfc(?:mla|add)\t")),
    ("jscvt", re.compile(r"\tfjcvtzs\t")),
    ("sha3", re.compile(r"\t(?:eor3|rax1|xar|bcax|sha512\w+)\t")),
    ("sha2", re.compile(r"\tsha256\w+\t")),
    ("sha1", re.compile(r"\tsha1\w+\t")),
    ("aes", re.compile(r"\taes(?:e|d|i?mc)\t")),
    ("pmull", re.compile(r"\tpmull2?\t[^,]*\.1q")),
    ("sve", re.compile(r"\t(?:ptrue|whilel\w|rdvl|cnt[bhwd])\t")),
    ("paca", re.compile(r"\t(?:reta[ab]|b(?:l)?ra[ab]z?|ldra[ab])\b")),
)
SETS = ARM_SETS if ARM else JUEGOS

SOBRE_LA_BASE = re.compile(
    "|".join(patron.pattern for _juego, patron in SETS))

# Cómo se llama una función que el propio código elige después de preguntarle
# a la CPU qué sabe hacer. Esas pueden llevar lo que quieran: no se ejecutan
# si no toca. El resto no tiene escapatoria.
CON_DESPACHO = re.compile(r"(sse\d|ssse3|avx\d*|fma|bmi\d?|neon|sve|_v[234]$"
                          r"|dispatch|resolver"
                          # GCC's and LLVM's atomics, which ask for LSE, and
                          # OpenSSL's names for its own on ARM.
                          r"|^__aarch64_(?:cas|swp|ld)|armv8|_v8_|eor3)", re.IGNORECASE)


def comprobar_juego_de_instrucciones() -> set[str]:
    """Avisa si algo del AppDir exige más de lo que garantiza un x86-64.

    Esto se aprendió por el camino largo: alguien con un Athlon II X2 de 2009
    ejecutó el AppImage y le salió «Instrucción ilegal» y un volcado. La causa
    era Qt 6.10, que pasó a compilarse con `-march=x86-64-v2` sin que aquí lo
    notara nadie, porque el `pip install` no tenía techo de versión y las dos
    máquinas donde se probaba son modernas.

    Lo que hace falta comprobar no es si la instrucción aparece —libcrypto y
    zlib llevan AVX-512 y funcionan en cualquier sitio—, sino si aparece en
    una función a la que se llega siempre. Las rutas que el código elige
    mirando antes qué CPU hay se reconocen por el nombre, que lleva dentro el
    juego que usan: `qt_convert_rgb888_to_rgb32_ssse3` no se ejecuta en un
    procesador sin SSSE3. Los símbolos siguen ahí después del `strip` porque
    `.dynsym` no se toca.
    """
    faltan = [t for t in ("objdump", "readelf") if shutil.which(t) is None]
    if faltan:
        # Decir «arranca en cualquier sitio» sin haber podido mirar es peor
        # que no decir nada: es justo la frase que hace que nadie lo revise.
        print(f"  sin {' ni '.join(faltan)}: no se pudo comprobar qué "
              "procesador exige el paquete", file=sys.stderr)
        return set()

    sospechosos: dict[str, list[str]] = {}
    conocidas: set[str] = set()
    banderas: set[str] = set()
    for objeto in objetos_del_appdir():
        malos, juegos = _simbolos_sin_escapatoria(objeto)
        if not malos:
            continue
        if objeto.name in DESPACHO_INTERNO:
            conocidas.add(objeto.name)
            continue
        sospechosos[objeto.name] = malos
        banderas |= juegos

    if ARM:
        # Said, and no guard written: whether it starts on an ARMv8.0 is what
        # the workflows try, on an emulated Cortex-A53.
        print("  ARMv8.0: " + ("nothing exported asks for more" if not sospechosos
                               else f"to look at, {' '.join(sorted(banderas))} in"))
        for name, symbols in sorted(sospechosos.items()):
            print(f"    {name}  ({len(symbols)}: {', '.join(symbols[:4])[:110]})")
        return set()

    if not sospechosos:
        print("  x86-64 sin extras: arranca en cualquier procesador de 64 bits")
        if conocidas:
            print(f"    ({len(conocidas)} bibliotecas eligen su camino "
                  "mirando la CPU: " + ", ".join(sorted(conocidas)[:4]) + "…)")
        return set()

    print(f"  exige {' '.join(sorted(banderas))}: no arranca en un procesador "
          "anterior a 2008 (Intel) o 2011 (AMD)")
    for nombre, malos in sorted(sospechosos.items(),
                                key=lambda x: (-len(x[1]), x[0]))[:6]:
        print(f"    {nombre}  ({len(malos)} símbolos, p. ej. {malos[0][:56]})")
    if not COMPAT:
        print("    → la guarda del AppRun lo dirá con palabras; el paquete "
              "para esos equipos sale con --compat")
    return banderas


def _simbolos_sin_escapatoria(
        objeto: pathlib.Path) -> tuple[list[str], set[str]]:
    """Los símbolos exportados que usan instrucciones de más sin comprobar.

    Devuelve además qué juegos hacen falta, con el nombre que les da
    `/proc/cpuinfo`: es lo que la guarda del AppRun va a buscar allí.
    """
    try:
        # Every symbol table: a stripped library has `.dynsym` alone, and the
        # native module, kept whole, its own functions in `.symtab`.
        tabla = subprocess.run(["readelf", "-sW", str(objeto)],
                               capture_output=True, text=True,
                               timeout=300).stdout
        codigo = subprocess.run(["objdump", "-d", "--no-show-raw-insn",
                                 str(objeto)], capture_output=True, text=True,
                                timeout=600).stdout
    except (OSError, subprocess.SubprocessError):
        return [], set()

    funciones = []
    for linea in tabla.splitlines():
        campos = linea.split()
        if len(campos) >= 8 and campos[3] == "FUNC":
            try:
                funciones.append((int(campos[1], 16), int(campos[2]), campos[7]))
            except ValueError:
                pass
    if not funciones:
        return [], set()
    funciones.sort()
    inicios = [f[0] for f in funciones]

    encontrados: set[str] = set()
    juegos: set[str] = set()
    for linea in codigo.splitlines():
        if not SOBRE_LA_BASE.search(linea):
            continue
        try:
            direccion = int(linea.split(":", 1)[0].strip(), 16)
        except (ValueError, IndexError):
            continue
        indice = bisect.bisect_right(inicios, direccion) - 1
        if indice < 0:
            continue
        inicio, tam, nombre = funciones[indice]
        if direccion < inicio + tam and not CON_DESPACHO.search(nombre):
            encontrados.add(nombre)
            for juego, patron in SETS:
                if patron.search(linea):
                    juegos.add(juego)
                    break
    return sorted(encontrados), juegos


def comprobar_tls() -> bool:
    """Que el Python de dentro sepa abrir una conexión segura.

    Sin `_ssl`, `urllib` no abre ninguna URL `https://` y el actualizador
    dice que no hay red: así salió un AppImage que lo quitaba por no usarse.
    Se arranca el intérprete del AppDir con su propia biblioteca y nada de la
    máquina, como lo arranca el AppRun, y se le pide un contexto con los
    certificados por defecto: lo que falta sale aquí y no en la máquina ajena.
    Los certificados de cada distribución no se miran aquí, porque son de la
    máquina donde corre; eso lo hace el actualizador al abrir la conexión.
    """
    python = APPDIR / "usr" / "bin" / "python3"
    entorno = {"PYTHONHOME": str(APPDIR / "usr"), "PYTHONNOUSERSITE": "1",
               "LD_LIBRARY_PATH": str(APPDIR / "usr" / "lib"),
               "PATH": os.environ.get("PATH", "")}
    orden = [str(python), "-s", "-c",
             "import ssl; ssl.create_default_context(); print(ssl.OPENSSL_VERSION)"]
    try:
        hecho = subprocess.run(orden, capture_output=True, text=True,
                               env=entorno, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"  error: el Python de dentro no arranca: {error}", file=sys.stderr)
        return False
    if hecho.returncode != 0:
        ultima = (hecho.stderr.strip().splitlines() or ["sin salida"])[-1]
        print(f"  error: el Python de dentro no trae TLS: {ultima}",
              file=sys.stderr)
        return False
    print(f"  TLS: {hecho.stdout.strip()}")
    return True


# Run by the AppDir's Python as the graphics drivers' child: what it imports,
# then where a library that is both inside and on any system comes from.
# zlib stands for every copy inside the drivers might ask for.
_GPUAPI_CHILD_PROBE = """\
import ctypes, json, silux.gpuapi
try:
    ctypes.CDLL("libz.so.1")
except OSError:
    pass
print("ok")
with open("/proc/self/maps") as maps:
    print(next((line.split()[-1] for line in maps if "/libz.so" in line), ""))
"""


def check_gpuapi_child() -> bool:
    """That the graphics drivers' child runs without the AppImage's libraries.

    It runs this Python with the system's `LD_LIBRARY_PATH`
    (`gpuapi.child_environment`), so the drivers load their own libraries and
    not the older copies inside. Started here as it will be, it has to import
    what it runs, and a library the drivers load has to come from outside the
    AppDir: an RPATH in the interpreter wins over `LD_LIBRARY_PATH` for the
    whole process.
    """
    python = APPDIR / "usr" / "bin" / "python3"
    env = {"PYTHONHOME": str(APPDIR / "usr"), "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(APPDIR / "usr" / "lib" / "python"),
           "PATH": os.environ.get("PATH", "")}
    command = [str(python), "-s", "-c", _GPUAPI_CHILD_PROBE]
    try:
        done = subprocess.run(command, capture_output=True, text=True,
                              env=env, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"  error: the Python inside doesn't start: {error}", file=sys.stderr)
        return False
    lines = done.stdout.splitlines()
    if done.returncode != 0 or not lines or lines[0] != "ok":
        last = (done.stderr.strip().splitlines() or ["no output"])[-1]
        print("  error: the Python inside doesn't start without the AppImage's "
              f"libraries, as the graphics drivers' child runs it: {last}", file=sys.stderr)
        return False
    loaded = lines[1] if len(lines) > 1 else ""
    if loaded and pathlib.Path(loaded).resolve().is_relative_to(APPDIR.resolve()):
        print(f"  error: the graphics drivers' child loads the AppImage's {loaded}: "
              "the system's drivers would get its older copies", file=sys.stderr)
        return False
    print("  graphics drivers' child: starts with the system's libraries")
    return True


def comprobar_autocontenido() -> dict[str, set[str]]:
    """Lo que algo del AppDir pide y el AppDir no lleva dentro.

    Devuelve cada biblioteca que falta con quién la pide, vacío si no falta
    nada, y quien llama no empaqueta si falta algo: avisar sin más no basta,
    porque un aviso en el registro de una construcción que termina bien no lo
    lee nadie. El de la v0.2.0 avisaba de siete `libxcb-*` y salió igual.

    Vale la pena aunque parezca redundante: en la máquina donde se construye
    casi todo se resuelve solo, porque el sistema tiene puesto lo mismo que se
    está empaquetando. El agujero solo se ve en la máquina ajena, y para
    entonces ya se ha repartido. Aquí se mira una a una: si la resuelve algo de
    fuera del AppDir y no está en la lista de las que se dejan al anfitrión,
    falta por copiar.

    Los objetos son los de `objetos_del_appdir`, la misma lista que usan las
    comprobaciones de glibc y del juego de instrucciones: con un `*.so*` propio
    no miraba `usr/bin/python3`.
    """
    raiz = APPDIR.resolve()
    dentro = sorted({p.parent for p in raiz.rglob("*.so*") if p.is_file()})
    faltan: dict[str, set[str]] = {}
    for objeto in objetos_del_appdir():
        resueltas, sin_resolver = dependencias(objeto, extra=dentro, ausentes=True)
        for nombre in sin_resolver:
            # Ni dentro ni en el sistema donde se construye. Esta es la peor
            # de las dos: al no resolverla, `ldd` tampoco la propone para
            # copiar, así que se cae del AppImage sin decir nada.
            if not nombre.startswith(DEL_SISTEMA):
                faltan.setdefault(nombre, set()).add(objeto.name)
        for resuelta in resueltas:
            nombre = os.path.basename(resuelta)
            if nombre.startswith(DEL_SISTEMA):
                continue
            if pathlib.Path(resuelta).resolve().is_relative_to(raiz):
                continue
            faltan.setdefault(nombre, set()).add(objeto.name)

    if not faltan:
        print("  todo resuelve dentro")
        return faltan
    print(f"  error: {len(faltan)} bibliotecas se cogen del sistema y "
          f"pueden no estar en otra máquina:", file=sys.stderr)
    for nombre, quienes in sorted(faltan.items()):
        pide = ", ".join(sorted(quienes)[:3])
        print(f"    {nombre}  ({pide})", file=sys.stderr)
    return faltan


def compilar_bytecode() -> bool:
    """Los `.pyc` de todo lo que va dentro, compilados con el Python de dentro.

    El punto de montaje es de solo lectura, así que sin ellos cada arranque
    compilaba otra vez la biblioteca estándar que usa y silux entero: 180 ms
    de los 270 de `--version`, y 330 de la ventana. Van en modo
    `unchecked-hash`, que no mira la fecha ni el contenido de la fuente: dentro
    de un AppImage la fuente no puede cambiar, y comprobarla es pagar lo mismo
    en cada importación.
    """
    python = APPDIR / "usr" / "bin" / "python3"
    entorno = {"PYTHONHOME": str(APPDIR / "usr"), "PYTHONNOUSERSITE": "1",
               "LD_LIBRARY_PATH": str(APPDIR / "usr" / "lib"),
               "PATH": os.environ.get("PATH", "")}
    arboles = [str(d) for d in sorted((APPDIR / "usr" / "lib").glob("python*"))
               if d.is_dir()]
    orden = [str(python), "-s", "-m", "compileall", "-q", "-j", "0",
             "--invalidation-mode", "unchecked-hash", *arboles]
    try:
        hecho = subprocess.run(orden, capture_output=True, text=True,
                               env=entorno, check=False, timeout=600)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"  error: no se pudo compilar: {error}", file=sys.stderr)
        return False
    if hecho.returncode != 0:
        print("  error: hay archivos que no compilan:", file=sys.stderr)
        print(hecho.stdout + hecho.stderr, file=sys.stderr)
        return False
    total = sum(1 for _ in (APPDIR / "usr" / "lib").rglob("*.pyc"))
    print(f"  {total} archivos")
    return True


def sellar_build() -> None:
    """Deja dentro del paquete de qué copia salió.

    El AppImage viaja sin repositorio, así que `silux.build()` no tiene a quién
    preguntar una vez empaquetado. Se escribe aquí, donde git todavía está a
    mano, y a partir de ese momento el dato viaja con el programa: sale en la
    barra lateral, en `--version` y en la cabecera del informe.
    """
    # Dentro del contenedor no hay git —y si lo hubiera se quejaría de que el
    # repositorio es de otro usuario—, así que la marca la calcula quien lanza
    # la construcción y viaja por entorno. Ejecutando este archivo a mano,
    # quien está en el path es `tools/` y no la raíz, de ahí el apaño.
    marca = os.environ.get("SILUX_BUILD", "")
    if not marca:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from silux import _ask_git

        marca = _ask_git()
    if not marca:
        print("  sin git: el paquete sale sin marca de construcción",
              file=sys.stderr)
        return
    # Los dos paquetes salen del mismo commit, así que sin esto llevarían la
    # misma marca y una captura no diría cuál de los dos se estaba ejecutando,
    # que es justo para lo que sirve la marca.
    if COMPAT or TRIAL:
        marca += TRIAL_MARK if TRIAL else "-compat"
    (APPDIR / "usr" / "lib" / "python" / "silux" / "_build.txt").write_text(
        marca + "\n", encoding="utf-8")
    print(f"  {marca}")


def write_arm_guards(script: str, glibc: Optional[str]) -> str:
    """aarch64's AppRun: the system's guard before anything of the AppImage
    is run, and glibc's, with the version measured in what goes inside, before
    the window. Without that measure, only the first."""
    start = 'AQUI="$(dirname'
    if script.count(start) != 1:
        raise SystemExit("the AppRun has no single place for ARM's guard")
    version = ""
    if glibc:
        version = ARM_GUARD_GLIBC.replace("%%MINOR%%", glibc.removeprefix("2."))
    return (script.replace("# %%GUARDA%%\n", version)
                  .replace(start, ARM_GUARD_SYSTEM.lstrip("\n") + start))


def escribir_metadatos(banderas: set[str] = frozenset()) -> None:
    apprun = APPDIR / "AppRun"
    # Después de repartir los argumentos y antes de arrancar la interfaz, que
    # es lo único que necesita Qt: el CLI pasa siempre.
    relleno = ""
    if banderas:
        relleno = (GUARDA.replace("%%JUEGOS%%", " ".join(sorted(banderas)))
                         .replace("%%NOMBRE%%", f"{APP_ID}-x86_64"))
    guion = APPRUN.replace("# %%GUARDA%%\n", relleno)
    apprun.write_text(write_arm_guards(APPRUN, _glibc_minima()) if ARM else guion,
                      encoding="utf-8")
    apprun.chmod(0o755)

    # El AppRun apunta a lib/python; la stdlib está en lib/pythonX.Y. Un enlace
    # deja las dos rutas donde el intérprete las busca.
    (APPDIR / "usr" / "lib" / "python").mkdir(exist_ok=True)

    (APPDIR / f"{APP_ID}.desktop").write_text(entrada_de_menu(), encoding="utf-8")
    icono = ROOT / "silux" / "ui" / "assets" / "silux.svg"
    if icono.exists():
        shutil.copy2(icono, APPDIR / f"{APP_ID}.svg")
        destino_icono = APPDIR / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps"
        destino_icono.mkdir(parents=True, exist_ok=True)
        shutil.copy2(icono, destino_icono / f"{APP_ID}.svg")


# The icon of the AppImage file itself: what file managers show, through
# `.DirIcon` (KDE's kio-extras thumbnailer, AppImageLauncher). A PNG of 256 px,
# as the AppImage specification recommends; the SVG stays for the menus.
DIR_ICON_SIZE = 256


def draw_file_icon() -> bool:
    """`silux.png` at the root, `.DirIcon` pointing to it, and its copy in
    hicolor, drawn by the AppDir's own Python and Qt from the SVG it carries.
    Without it Dolphin showed a generic icon for the file."""
    python = APPDIR / "usr" / "bin" / "python3"
    png = APPDIR / f"{APP_ID}.png"
    env = {"PYTHONHOME": str(APPDIR / "usr"), "PYTHONNOUSERSITE": "1",
           "PYTHONPATH": str(APPDIR / "usr" / "lib" / "python"),
           "LD_LIBRARY_PATH": ":".join(str(p) for p in (
               APPDIR / "usr" / "lib", APPDIR / "usr" / "lib" / "python" / "PySide6" / "Qt" / "lib")),
           "QT_PLUGIN_PATH": str(APPDIR / "usr" / "lib" / "qt" / "plugins"),
           "QT_QPA_PLATFORM": "offscreen", "PATH": os.environ.get("PATH", "")}
    command = [str(python), "-s", "-c",
               "import pathlib, sys; from silux import desktop; "
               "desktop.render_png(int(sys.argv[1]), pathlib.Path(sys.argv[2]))",
               str(DIR_ICON_SIZE), str(png)]
    try:
        done = subprocess.run(command, capture_output=True, text=True,
                              env=env, check=False, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"  error: no se pudo dibujar el icono: {error}", file=sys.stderr)
        return False
    if done.returncode != 0 or png_size(png) != (DIR_ICON_SIZE, DIR_ICON_SIZE):
        last = (done.stderr.strip().splitlines() or ["sin salida"])[-1]
        print(f"  error: el icono del archivo no salió de {DIR_ICON_SIZE} px: {last}",
              file=sys.stderr)
        return False
    dir_icon = APPDIR / ".DirIcon"
    if dir_icon.is_symlink() or dir_icon.exists():
        dir_icon.unlink()
    dir_icon.symlink_to(png.name)
    target = APPDIR / "usr" / "share" / "icons" / "hicolor" / f"{DIR_ICON_SIZE}x{DIR_ICON_SIZE}" / "apps"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(png, target / png.name)
    print(f"  icono del archivo: {png.name} de {DIR_ICON_SIZE} px, y .DirIcon")
    return True


def png_size(path: pathlib.Path) -> tuple[int, int] | None:
    """A PNG's width and height, from its IHDR chunk; None if it isn't one."""
    try:
        header = path.read_bytes()[:24]
    except OSError:
        return None
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        return None
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def quitar_simbolos() -> None:
    """Los símbolos de depuración son la mitad del tamaño de algunas libs.

    El intérprete también: el de python-build-standalone llega con ellos, y
    son más de la mitad de sus 31 MB.
    """
    if shutil.which("strip") is None:
        print("  sin strip: el paquete sale más grande de lo necesario",
              file=sys.stderr)
        return
    binarios = list((APPDIR / "usr" / "lib").rglob("*.so*"))
    binarios.append(APPDIR / "usr" / "bin" / "python3")
    for binario in binarios:
        # The native module keeps its function names: they are how the
        # instruction check knows its AVX2 paths are chosen at run time.
        if binario.name.startswith(NATIVE_MODULE):
            continue
        if binario.is_file() and not binario.is_symlink():
            subprocess.run(["strip", "--strip-unneeded", str(binario)],
                           capture_output=True, check=False)


def appimage_name(compat: bool) -> str:
    """The file built, as it is published and as the updater asks for it; a
    trial's, which neither does, by a name that says so."""
    if ARM:
        return f"{APP_ID}-{ARCH}{TRIAL_MARK if TRIAL else ''}.AppImage"
    return f"{APP_ID}-x86_64{'-compat' if compat else ''}.AppImage"


def empaquetar() -> pathlib.Path | None:
    herramienta = conseguir_appimagetool()
    if herramienta is None:
        print("Falta appimagetool y no se pudo descargar. Con --appdir-only se\n"
              "construye igualmente el árbol para empaquetarlo a mano.", file=sys.stderr)
        return None

    destino = DIST / appimage_name(COMPAT)
    # appimagetool es a su vez un AppImage, así que necesita FUSE para
    # montarse a sí mismo. Dentro de un contenedor no lo hay, y en muchas
    # distribuciones modernas tampoco: ya solo traen FUSE 3 y estos piden el 2.
    # Con esta variable se descomprime en /tmp y se ejecuta desde ahí, que
    # funciona siempre y cuesta un segundo más.
    entorno = dict(os.environ, ARCH=ARCH, APPIMAGE_EXTRACT_AND_RUN="1")
    resultado = subprocess.run(
        [str(herramienta), "--comp", "zstd", str(APPDIR), str(destino)],
        env=entorno, check=False,
    )
    if resultado.returncode != 0 or not destino.exists():
        print("appimagetool falló.", file=sys.stderr)
        return None
    return destino


def conseguir_appimagetool() -> pathlib.Path | None:
    if (ruta := shutil.which("appimagetool")):
        return pathlib.Path(ruta)
    cache = DIST / "appimagetool"
    if cache.exists():
        return cache

    url = ("https://github.com/AppImage/appimagetool/releases/download/"
           f"continuous/appimagetool-{ARCH}.AppImage")
    print(f"· descargando appimagetool de {url}")
    try:
        DIST.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, cache)
        cache.chmod(0o755)
    except (OSError, urllib.error.URLError) as error:
        print(f"  no se pudo: {error}", file=sys.stderr)
        return None
    return cache


# -- utilidades --------------------------------------------------------------

def dependencias(binario: pathlib.Path,
                 extra: Optional[list[pathlib.Path]] = None,
                 ausentes: bool = False):
    """Las bibliotecas de las que depende un binario, según `ldd`.

    `extra` son directorios donde buscar además de los del sistema. Hacen falta
    para el PySide6 de PyPI, que no usa el Qt de la distribución sino que trae
    el suyo dentro del propio paquete: sin decírselo a `ldd`, sus módulos
    aparecen como si no dependieran de nada y el AppImage sale sin Qt.
    """
    entorno = dict(os.environ)
    if extra:
        rutas = [str(d) for d in extra if d.is_dir()]
        if rutas:
            entorno["LD_LIBRARY_PATH"] = os.pathsep.join(
                rutas + ([entorno["LD_LIBRARY_PATH"]] if entorno.get("LD_LIBRARY_PATH") else []))
    try:
        salida = subprocess.run(["ldd", str(binario)], capture_output=True,
                                text=True, check=False, env=entorno).stdout
    except OSError:
        return ([], []) if ausentes else []
    encontradas, sin_resolver = [], []
    for linea in salida.splitlines():
        if "=>" not in linea:
            continue
        izquierda, derecha = linea.split("=>", 1)
        ruta = derecha.strip().split(" ")[0]
        if ruta.startswith("/") and os.path.exists(ruta):
            encontradas.append(ruta)
        elif "not found" in derecha:
            sin_resolver.append(izquierda.strip())
    return (encontradas, sin_resolver) if ausentes else encontradas


def plugins_de_qt() -> pathlib.Path | None:
    """Dónde guarda esta distribución los plugins de Qt6."""
    candidatos = []
    try:
        import PySide6
        candidatos.append(pathlib.Path(PySide6.__file__).parent / "Qt" / "plugins")
        candidatos.append(pathlib.Path(PySide6.__file__).parent / "plugins")
    except ImportError:
        pass
    candidatos += [pathlib.Path(p) for p in
                   ("/usr/lib/qt6/plugins", "/usr/lib/qt/plugins",
                    "/usr/lib64/qt6/plugins", "/usr/lib/x86_64-linux-gnu/qt6/plugins")]
    return next((c for c in candidatos if c.is_dir()), None)


if __name__ == "__main__":
    raise SystemExit(main())
