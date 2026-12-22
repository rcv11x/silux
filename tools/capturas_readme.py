#!/usr/bin/env python3
"""The screenshots of `capturas/`: the real window, anonymous, at rest.

    python3 tools/capturas_readme.py        # to ~/Imágenes/silux-test/capturas-readme/

Run after publishing a version that changes what these pages show, not
after every version (`docs/convenciones.md`), and from the published
commit, so each picture carries its version. The README and the release
announcement take them from `master` by fixed URLs, so renewing them here
renews them there. Portable Linux Apps keeps a copy of its own, made from
the address in its `apps/silux`: a picture moved or renamed here stays old
there until a pull request gives it the new address.

It refuses if the machine isn't at rest: a game or a build in the
background shows in every figure. Nothing asks for a password: the
permissions notice is put aside with «Ahora no», as a person would, and
the missing driver's notice is left out of the picture. Each page in
Spanish and in English, with this user's settings copied to a folder of its
own (their language and the default accent, nothing saved), and the CPU
test last, rendering, because it heats the processor. Each image is a WebP
with `silux-anonimo` in its XMP, which is what `comprobar_privacidad.py`
looks for.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANGUAGES = ("es", "en")
# File name, section, benchmark tab.
PAGES = (("inicio", "nav.home", None), ("cpu", "nav.cpu", None),
         ("caches", "nav.caches", None), ("placa", "nav.board", None),
         ("graficos", "nav.graphics", None), ("almacenamiento", "nav.storage", None),
         ("sensores", "nav.sensors", None), ("prueba-memoria", "nav.benchmark", "memory"))
CPU_TEST = "prueba-cpu"
# How long the CPU test renders before it's taken: past the first tiles,
# with most of the picture in.
CPU_TEST_S = 35.0
SIZE = "1100x720"
# At rest: what the processor and the graphics card do with nobody using
# them, a desktop and a chat open included.
MAX_CPU_BUSY_PCT = 10.0
MAX_GPU_BUSY_PCT = 25.0
MARK = b"silux-anonimo\x00anonima"


def pictures() -> pathlib.Path:
    try:
        base = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        base = str(pathlib.Path.home() / "Pictures")
    return pathlib.Path(base) / "silux-test" / "capturas-readme"


def cpu_busy(seconds: float = 5.0) -> float:
    """The whole machine's busy share over `seconds`, from /proc/stat as the
    program reads it (`procfs.times`: a virtual machine's time not twice)."""
    from silux.providers.procfs import times

    total0, idle0 = times().get("cpu", (0, 0))
    time.sleep(seconds)
    total1, idle1 = times().get("cpu", (0, 0))
    total = total1 - total0
    return 100.0 * (total - (idle1 - idle0)) / total if total else 0.0


def gpu_busy() -> float:
    """The busiest graphics card's use now, where the driver says it."""
    found = []
    for path in pathlib.Path("/sys/class/drm").glob("card*/device/gpu_busy_percent"):
        try:
            found.append(float(path.read_text().strip()))
        except (OSError, ValueError):
            continue
    return max(found, default=0.0)


def at_rest() -> str:
    """Why the machine isn't at rest, or nothing if it is."""
    cpu, gpu = cpu_busy(), gpu_busy()
    if cpu > MAX_CPU_BUSY_PCT or gpu > MAX_GPU_BUSY_PCT:
        return (f"El equipo no está en reposo: procesador al {cpu:.0f} % "
                f"(hasta {MAX_CPU_BUSY_PCT:.0f}), gráfica al {gpu:.0f} % "
                f"(hasta {MAX_GPU_BUSY_PCT:.0f}). Cierra lo que lo esté usando "
                "(un juego, una compilación, un vídeo) y vuelve a lanzarlo.")
    return ""


def settings_for(language: str, folder: pathlib.Path) -> pathlib.Path:
    """A config folder with this user's settings in `language`, the default
    accent and the dark theme: what is changed for the pictures, never in
    theirs."""
    from silux import settings

    try:
        mine = json.loads(settings.config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        mine = {}
    mine.update(language=language, accent="amber", theme="dark", welcome_shown=True)
    config = folder / f"config-{language}"
    (config / "silux").mkdir(parents=True, exist_ok=True)
    (config / "silux" / "settings.json").write_text(json.dumps(mine), encoding="utf-8")
    return config


def mark(path: pathlib.Path, folder: pathlib.Path) -> None:
    """`silux-anonimo` in the WebP's XMP: a WebP has no text chunk."""
    xmp = folder / "marca.xmp"
    xmp.write_bytes(MARK)
    subprocess.run(["webpmux", "-set", "xmp", str(xmp), str(path), "-o", str(path)],
                   check=True, capture_output=True)
    if MARK not in path.read_bytes():
        raise SystemExit(f"{path}: sin la marca de anónima")


# -- in the child: one language, one window --------------------------------------


def take(destination: pathlib.Path, what: str, seconds: int) -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication

    from silux.collector import Collector
    from silux.privacidad import anonymize
    from silux.ui import app as appmod

    # Without --anonymous, which the window alone refuses: `sample` covers
    # every reading.
    application, window, _options = appmod.build_app(["--dark", "--size", SIZE])
    window.show()
    collector = Collector()

    def sample() -> None:
        window._on_sample(anonymize(collector.snapshot()))
        application.processEvents()

    def settle(seconds: float) -> None:
        end = time.monotonic() + seconds
        last = time.monotonic()
        while time.monotonic() < end:
            application.processEvents()
            if time.monotonic() - last >= 1.0:
                sample()
                last = time.monotonic()
            time.sleep(0.02)

    def save(name: str) -> None:
        image = window.grab().toImage()
        path = destination / f"{name}.webp"
        image.save(str(path), "WEBP", 90)
        print(path, flush=True)

    for _n in range(max(2, seconds)):
        sample()
        time.sleep(1.0)
    if what == "pages":
        # «Ahora no»: put aside for this session, nothing saved.
        window.home_page.permission_notice.snooze_button.click()
        for name, section, tab in PAGES:
            if tab:
                window.benchmarks_page.select_tab(tab)
            if not window.select_section(section):
                raise SystemExit(f"no section {section}")
            settle(0.6)
            if name == "almacenamiento":
                window.storage_page.module_notices.hide()
                application.processEvents()
            save(name)
    else:
        window.benchmarks_page.select_tab("cpu")
        window.select_section("nav.benchmark")
        test = window.benchmarks_page.render_test
        test.start()
        settle(CPU_TEST_S)
        save(CPU_TEST)
        test._cancel()
        end = time.monotonic() + 15
        while test.running and time.monotonic() < end:
            application.processEvents()
            time.sleep(0.05)
    collector.close()
    QApplication.processEvents()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", type=pathlib.Path, default=None)
    parser.add_argument("--segundos", type=int, default=30,
                        help="cuánto se dejan llenar las gráficas antes de capturar")
    parser.add_argument("--child", nargs=2, metavar=("WHAT", "FOLDER"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        take(pathlib.Path(args.child[1]), args.child[0], args.segundos)
        return 0

    sys.path.insert(0, str(ROOT))
    if shutil.which("webpmux") is None:
        print("Falta webpmux (en el paquete webp o libwebp-tools): pone la marca de "
              "anónima en cada WebP.", file=sys.stderr)
        return 1
    if why := at_rest():
        print(why, file=sys.stderr)
        return 1
    destination = args.destino or pictures()
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        # The pages first, in both languages; the CPU test last, as it heats.
        for what in ("pages", "cputest"):
            for language in LANGUAGES:
                out = destination / language
                out.mkdir(parents=True, exist_ok=True)
                env = dict(os.environ, XDG_CONFIG_HOME=str(settings_for(language, folder)))
                subprocess.run([sys.executable, __file__, "--segundos", str(args.segundos),
                                "--child", what, str(out)], env=env, check=True)
        for path in sorted(destination.glob("*/*.webp")):
            mark(path, folder)
    print(f"Míralas antes de copiarlas a capturas/: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
