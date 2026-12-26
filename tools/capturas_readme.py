#!/usr/bin/env python3
"""The screenshots of `capturas/`: the real window, anonymous.

    python3 tools/capturas_readme.py --appimage silux-x86_64.AppImage
                                   # to ~/Imágenes/silux-test/capturas-readme/

Run after publishing a version that changes what these pages show, not
after every version (`docs/convenciones.md`), with the published AppImage:
its code, its Qt and its version are the ones in the pictures. Without it,
this tree's. The README and the release
announcement take them from `master` by fixed URLs, so renewing them here
renews them there. Portable Linux Apps keeps a copy of its own, made from
the address in its `apps/silux`: a picture moved or renamed here stays old
there until a pull request gives it the new address.

A window of `SIZE` painted at `SCALE`, not enlarged afterwards: GitHub
shows it at less than its pixels, and it stays sharp opened whole.

It refuses if the machine isn't at rest: a game or a build in the
background shows in every figure. Then it gives it a light load of its own
while the charts fill, so they aren't flat lines: real readings all the
same. The graphics card gets `vkcube`, in a window of its own on this
desktop. Nothing asks for a password, and what the pictures leave out is the
notices (permissions, a missing driver, the ask for a report) and any IP
address, the anonymizer's examples too: one there reads as somebody's. Each
page in Spanish and in English, with this user's settings and tests copied
to folders of its own (the default accent, nothing of theirs written), and
the CPU test last, rendering, because it heats the processor. Each image is a WebP
with `silux-anonimo` in its XMP, which is what `comprobar_privacidad.py`
looks for.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import pathlib
import re
import shutil
import signal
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
# GitHub shows them at half their width or less: a small window, and the next
# letter after the normal one. CPU's and Graphics' charts have no room there
# for their guides.
SIZE = "1280x800"
LETTER = "grande"
SCALE = 2
# How much of the picture's foot may be left empty so that no line of text
# is cut there, in the window's pixels: a table's row and its header.
FOOT_ROOM = 90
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


# A light load, so the charts have something to draw: a few threads busy in
# waves, and a file read again and again from the disk. Run as a program of
# its own, `python -c LOAD FOLDER`.
LOAD = """
import math, os, pathlib, sys, threading, time
path = pathlib.Path(sys.argv[1]) / "carga.bin"
def disk():
    path.write_bytes(os.urandom(1 << 20) * 128)
    with open(path, "rb", buffering=0) as file:
        os.fsync(os.open(path, os.O_RDONLY))
        while True:
            os.posix_fadvise(file.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            file.seek(0)
            for _n in range(int(6 + 5 * math.sin(time.monotonic() / 7))):
                file.read(4 << 20)
            time.sleep(0.5)
if os.fork() == 0:
    disk()
workers = max(1, (os.cpu_count() or 2) // 3)
for number in range(workers - 1):
    if os.fork() == 0:
        break
else:
    number = workers
while True:
    now = time.monotonic()
    share = 0.35 + 0.3 * math.sin(now / 9 + number / 3) + 0.15 * math.sin(now / 3.1)
    end = now + 0.1 * max(0.02, share)
    while time.monotonic() < end:
        pass
    time.sleep(max(0.0, now + 0.1 - time.monotonic()))
"""

# The same for the graphics card: a cube turning as fast as it can, let go and
# held in waves, never held for long so that the clock doesn't fall to zero.
GPU_LOAD = """
import math, signal, subprocess, time
cube = subprocess.Popen(["vkcube", "--present_mode", "0", "--width", "1280", "--height", "720"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
while cube.poll() is None:
    share = 0.55 + 0.3 * math.sin(time.monotonic() / 8) + 0.1 * math.sin(time.monotonic() / 2.7)
    time.sleep(0.05 * share)
    cube.send_signal(signal.SIGSTOP)
    time.sleep(0.05 * (1 - share))
    cube.send_signal(signal.SIGCONT)
"""


def settings_for(language: str, folder: pathlib.Path) -> pathlib.Path:
    """A config folder with this user's settings in `language`, the default
    accent and the dark theme: what is changed for the pictures, never in
    theirs. As left by somebody who has already answered: no welcome, no
    ask for this version's report, nor Home's notice of the permissions."""
    from silux import __version__, settings

    try:
        mine = json.loads(settings.config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        mine = {}
    mine.update(language=language, accent="amber", theme="dark", welcome_shown=True,
                nav_folded=False, font_scale=LETTER, density="normal",
                last_run_version=__version__, report_pending="",
                permission_notice_dismissed=True, check_updates=False)
    config = folder / f"config-{language}"
    (config / "silux").mkdir(parents=True, exist_ok=True)
    (config / "silux" / "settings.json").write_text(json.dumps(mine), encoding="utf-8")
    return config


def data_for(language: str, folder: pathlib.Path) -> dict[str, str]:
    """Data, cache and state folders of its own, with a copy of this user's
    tests: what a window saves while it is photographed never gets to theirs."""
    theirs = pathlib.Path(os.environ.get("XDG_DATA_HOME")
                          or pathlib.Path.home() / ".local" / "share") / "silux"
    own = {name: folder / f"{name.lower()}-{language}"
           for name in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME")}
    for path in own.values():
        path.mkdir()
    (own["XDG_DATA_HOME"] / "silux").mkdir(mode=0o700)
    for tests in theirs.glob("*.json"):
        shutil.copy(tests, own["XDG_DATA_HOME"] / "silux")
    return {name: str(path) for name, path in own.items()}


def inside_the_appimage(appimage: pathlib.Path, folder: pathlib.Path) -> tuple[str, dict[str, str]]:
    """Its Python and the environment its AppRun gives it, from its files
    taken out to `folder`."""
    # What it prints with its own name: the version in the pictures.
    said = subprocess.run([str(appimage), "--version"], capture_output=True, text=True, check=True)
    print(said.stdout.strip().splitlines()[-1], flush=True)
    subprocess.run([str(appimage), "--appimage-extract"], cwd=folder, check=True,
                   capture_output=True)
    root = folder / "squashfs-root"
    usr = root / "usr"
    return str(usr / "bin" / "python3"), {
        "SILUX_APPDIR": str(root), "PYTHONHOME": str(usr),
        "PYTHONPATH": str(usr / "lib" / "python"), "PYTHONNOUSERSITE": "1",
        "LD_LIBRARY_PATH": f"{usr / 'lib'}:{usr / 'lib' / 'python' / 'PySide6' / 'Qt' / 'lib'}",
        "QT_PLUGIN_PATH": str(usr / "lib" / "qt" / "plugins"),
        "QT_QPA_PLATFORM_PLUGIN_PATH": str(usr / "lib" / "qt" / "plugins" / "platforms")}


def to_webp(picture: pathlib.Path) -> pathlib.Path:
    """The PNG as the WebP that goes to `capturas/`; the PNG goes away."""
    path = picture.with_suffix(".webp")
    subprocess.run(["cwebp", "-quiet", "-q", "90", "-sharp_yuv", str(picture), "-o", str(path)],
                   check=True)
    picture.unlink()
    return path


def mark(path: pathlib.Path, folder: pathlib.Path) -> None:
    """`silux-anonimo` in the WebP's XMP: a WebP has no text chunk."""
    xmp = folder / "marca.xmp"
    xmp.write_bytes(MARK)
    subprocess.run(["webpmux", "-set", "xmp", str(xmp), str(path), "-o", str(path)],
                   check=True, capture_output=True)
    if MARK not in path.read_bytes():
        raise SystemExit(f"{path}: sin la marca de anónima")


# -- in the child: one language, one window --------------------------------------


def cut_at_the_foot(page) -> bool:
    """Whether the page's lower edge goes through a line of text or a bar, or
    through a row of a tree as tall as all its rows (Sensors')."""
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QTreeWidget, QWidget

    view = page.viewport()

    def crossed(top: int, height: int) -> bool:
        return top < view.height() < top + height

    trees = [tree for tree in page.widget().findChildren(QTreeWidget) if tree.isVisible()]
    for widget in page.widget().findChildren(QWidget):
        if not widget.isVisible() or widget.findChildren(QWidget) or not widget.height():
            continue
        if any(tree.isAncestorOf(widget) for tree in trees):
            continue
        if crossed(widget.mapTo(view, QPoint(0, 0)).y(), widget.height()):
            return True
    for tree in trees:
        top = tree.viewport().mapTo(view, QPoint(0, 0)).y()
        row = tree.topLevelItem(0)
        while row is not None:
            rect = tree.visualItemRect(row)
            if crossed(top + rect.top(), rect.height()):
                return True
            row = tree.itemBelow(row)
    return False


def put_away_the_permissions(application, page) -> None:
    """The line that asks for them, wherever the page has it: it says nothing
    of the machine."""
    from PySide6.QtWidgets import QPushButton

    from silux.i18n import _
    from silux.ui.widgets import FoldingNotice, Notice

    for button in page.findChildren(QPushButton):
        if button.text() != _("perm.read.button"):
            continue
        line = button.parentWidget()
        while line is not None and not isinstance(line, (FoldingNotice, Notice)):
            line = line.parentWidget()
        if line is not None:
            line.hide()
    application.processEvents()


def a_reading_is_alone(page) -> bool:
    """Whether some sensor's reading is outside its own minimum and maximum: a
    board chip's stray one, which Silux leaves out of them (`lone_readings`)
    and shows until the next."""
    from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItemIterator

    def figure(text: str) -> float | None:
        found = re.match(r"-?\d+(?:\.\d+)?", text.replace("\u2009", "").replace("\u202f", ""))
        return float(found.group()) if found else None

    for tree in page.findChildren(QTreeWidget):
        rows = QTreeWidgetItemIterator(tree)
        while (row := rows.value()) is not None:
            now, least, most = (figure(row.text(column)) for column in (1, 2, 3))
            if None not in (now, least, most) and not least <= now <= most:
                return True
            rows += 1
    return False


def fold_the_clocks(application, page) -> None:
    """Sensors' sixteen clocks, closed as a click closes them: the picture has
    room for more than one kind of sensor."""
    from PySide6.QtWidgets import QTreeWidget

    from silux.i18n import _

    for tree in page.findChildren(QTreeWidget):
        for number in range(tree.topLevelItemCount()):
            device = tree.topLevelItem(number)
            for branch in map(device.child, range(device.childCount())):
                if branch.text(0).startswith(_("cat.clock")):
                    branch.setExpanded(False)
    application.processEvents()


def leave_nothing_cut(application, page) -> None:
    """Shorten what the page shows until its last line is a whole one."""
    margins = page.viewportMargins()
    for room in range(FOOT_ROOM + 1):
        page.setViewportMargins(margins.left(), margins.top(), margins.right(), room)
        application.processEvents()
        if not cut_at_the_foot(page):
            return
    page.setViewportMargins(margins)
    print("  ojo: algo queda cortado por abajo", file=sys.stderr)


# What the anonymizer writes in place of a name, in Spanish whatever the
# window's language: the reports are read with it («/media/unidad1»).
SUBSTITUTES_IN_ENGLISH = {"unidad": "drive", "volumen": "volume", "interfaz": "interface"}
_SUBSTITUTE = re.compile(rf"(?<![A-Za-z])({'|'.join(SUBSTITUTES_IN_ENGLISH)})(?=\d+\b)")


def in_english(value):
    """A covered snapshot with those substitutes in English, for the pictures
    in English."""
    if isinstance(value, str):
        return _SUBSTITUTE.sub(lambda found: SUBSTITUTES_IN_ENGLISH[found[1]], value)
    if isinstance(value, tuple) and not hasattr(value, "_fields"):
        return tuple(map(in_english, value))
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        changed = {field.name: new for field in dataclasses.fields(value) if field.init
                   and (new := in_english(old := getattr(value, field.name))) != old}
        return dataclasses.replace(value, **changed) if changed else value
    return value


def without_addresses(snapshot):
    """The sample with no IP address at all."""
    return dataclasses.replace(snapshot, network=tuple(
        dataclasses.replace(interface, ipv4=None, netmask=None, ipv6=(), gateway=None)
        for interface in snapshot.network))


def in_spanish(texts, spanish: dict[str, str], english: dict[str, str]) -> list[str]:
    """Which of an English window's texts are its Spanish: a language file's,
    or a name the anonymizer gave."""
    own = {text for key, text in spanish.items() if english.get(key) != text}
    own -= set(english.values())
    return [text for text in texts if text in own or _SUBSTITUTE.search(text)]


def what_is_wrong(page, language: str) -> list[str]:
    """What the author doesn't want in a picture, to take it again: Spanish in
    the English ones."""
    from PySide6.QtWidgets import QLabel

    from silux import i18n

    if language != "en":
        return []
    folder = pathlib.Path(i18n.__file__).parent / "db" / "lang"
    files = [json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
             for name in ("es", "en")]
    shown = [label.text() for label in page.findChildren(QLabel) if label.isVisibleTo(page)]
    return [f"en español: «{text}»" for text in in_spanish(shown, *files)]


def take(destination: pathlib.Path, what: str, seconds: int, size: str = SIZE) -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_SCALE_FACTOR"] = str(SCALE)
    if "SILUX_APPDIR" not in os.environ:
        sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication, QScrollArea

    from silux import i18n
    from silux.collector import Collector
    from silux.privacidad import anonymize
    from silux.ui import app as appmod
    from silux.ui.widgets import Glide

    # Not `--anonymous`: it is for `--screenshot`. Every sample shown here is
    # covered by `sample`, and the window's own sampler isn't started.
    application, window, _options = appmod.build_app(["--dark", "--size", size])
    window.show()
    collector = Collector()

    def sample() -> None:
        covered = without_addresses(anonymize(collector.snapshot()))
        window._on_sample(in_english(covered) if i18n.current() == "en" else covered)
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
        # The open section's mark and the open tab's slide to their place.
        while any(glide._running() for glide in window.findChildren(Glide)):
            application.processEvents()
        window._blocked.hide()
        page = window.stack.currentWidget()
        if page is window.benchmarks_page:
            page = page.stack.currentWidget()
        if page is window.monitor_page:
            for _n in range(20):
                if not a_reading_is_alone(page):
                    break
                settle(1.1)
        put_away_the_permissions(application, page)
        if page is window.monitor_page:
            fold_the_clocks(application, page)
        if isinstance(page, QScrollArea):
            leave_nothing_cut(application, page)
        for wrong in what_is_wrong(page, i18n.current()):
            print(f"  ojo, {i18n.current()}/{name}: {wrong}", file=sys.stderr, flush=True)
        image = window.grab().toImage()
        # A PNG: the AppImage's Qt writes no WebP.
        path = destination / f"{name}.png"
        if not image.save(str(path), "PNG"):
            raise SystemExit(f"{path}: no se ha podido guardar")
        print(f"{destination.name}/{name}", flush=True)

    for _n in range(max(2, seconds)):
        sample()
        time.sleep(1.0)
    if what != "cputest":
        for name, section, tab in PAGES if what == "pages" else PAGES[:1]:
            if tab:
                window.benchmarks_page.select_tab(tab)
            if not window.select_section(section):
                raise SystemExit(f"no section {section}")
            settle(0.6)
            if (notices := getattr(window.stack.currentWidget(), "notices", None)) is not None:
                notices.hide()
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
    parser.add_argument("--appimage", type=pathlib.Path, default=None,
                        help="la AppImage publicada, de la que salen las fotos")
    parser.add_argument("--destino", type=pathlib.Path, default=None)
    parser.add_argument("--segundos", type=int, default=100,
                        help="cuánto se dejan llenar las gráficas antes de capturar")
    parser.add_argument("--solo-inicio", metavar="ANCHOxALTO", default=None,
                        help="solo la página de Inicio, a ese tamaño de ventana")
    parser.add_argument("--sin-comprobar", action="store_true",
                        help="para probar la herramienta: no mira si el equipo está en reposo")
    parser.add_argument("--child", nargs=3, metavar=("WHAT", "FOLDER", "SIZE"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        take(pathlib.Path(args.child[1]), args.child[0], args.segundos, args.child[2])
        return 0

    sys.path.insert(0, str(ROOT))
    for program in ("cwebp", "webpmux"):
        if shutil.which(program) is None:
            print(f"Falta {program} (en el paquete webp, libwebp o libwebp-tools): hace los "
                  "WebP y les pone la marca de anónima.", file=sys.stderr)
            return 1
    if shutil.which("vkcube") is None:
        print("Falta vkcube (en el paquete vulkan-tools): sin él, la gráfica sale parada.",
              file=sys.stderr)
        return 1
    if not args.sin_comprobar and (why := at_rest()):
        print(why, file=sys.stderr)
        return 1
    destination = args.destino or pictures()
    destination.mkdir(parents=True, exist_ok=True)
    size = args.solo_inicio or SIZE
    # On the disk the pictures go to: the system's temporary folder may be
    # in the memory, and reading a file there reads no disk.
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        folder = pathlib.Path(folder)
        python, its_own = sys.executable, {}
        if args.appimage:
            python, its_own = inside_the_appimage(args.appimage.resolve(), folder)
        homes = {language: dict(XDG_CONFIG_HOME=str(settings_for(language, folder)),
                                **data_for(language, folder)) for language in LANGUAGES}

        def children(what: str) -> list[subprocess.Popen]:
            started = []
            for language in LANGUAGES:
                out = destination / language
                out.mkdir(parents=True, exist_ok=True)
                env = dict(os.environ, **homes[language], **its_own)
                started.append(subprocess.Popen(
                    [python, __file__, "--segundos", str(args.segundos),
                     "--child", what, str(out), size], env=env))
                if what == "cputest":
                    # Each test wants the whole processor.
                    started[-1].wait()
            return started

        # The pages first, both languages under one load; the CPU test last,
        # as it heats, and with the processor to itself.
        loads = [subprocess.Popen([sys.executable, "-c", program, str(folder)], start_new_session=True)
                 for program in (LOAD, GPU_LOAD)]
        try:
            taken = children("home" if args.solo_inicio else "pages")
            failed = [child for child in taken if child.wait()]
        finally:
            for load in loads:
                os.killpg(load.pid, signal.SIGKILL)
                load.wait()
        if not failed and not args.solo_inicio:
            failed = [child for child in children("cputest") if child.wait()]
        if failed:
            return 1
        for picture in sorted(destination.glob("*/*.png")):
            mark(to_webp(picture), folder)
    print(f"Míralas antes de copiarlas a capturas/: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
