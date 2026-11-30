#!/usr/bin/env python3
"""Captures of the processor test's tab: before a test, half way through, at
the end, and its large view. The real window, without a screen.

    python3 tools/capture_render.py                               # half way, 8 s in
    python3 tools/capture_render.py --state idle --size 720x900 --light
    python3 tools/capture_render.py --state done --length 60 --out FILE
    python3 tools/capture_render.py --state running --big --after 20
    python3 tools/capture_render.py --state running --simulate 128     # the panel's mosaic
    python3 tools/capture_render.py --state running --big --clean      # the large view after H
    python3 tools/capture_render.py --state running --hover 5          # the pointer on CPU 5
    python3 tools/capture_render.py --state done --share               # what «Guardar imagen» saves
    python3 tools/capture_render.py --state idle --busy 4              # the warning of a busy machine
    python3 tools/capture_render.py --length 300 --at 0,2,5,10,30,60  # one test, six moments
    python3 tools/capture_render.py --depth 16 --at 1,5,10          # another depth
    taskset -c 0-3 python3 tools/capture_render.py --at 1,5,10      # as on four threads

Only Silux's window is captured: it is grabbed, never the screen. What it
shows comes from snapshots made anonymous, one a second as the sampler
takes them, and the image says so inside, as `--screenshot --anonymous`
does. A test still running after the capture is cancelled. Tests that end
are saved to a temporary folder's history, not to the user's. It needs a
native module with the processor test where Python finds it (for a
worktree, its `target/pyext` on PYTHONPATH). Any other option goes to the
window (`--compact`, `--font-scale`…). `--simulate N` gives the snapshots N
logical CPUs, made up from this machine's, to see the panel of a bigger
machine: the test itself still runs on this one's; `--slow N` has them say
CPU N runs a fifth under its clock, to see its square in amber. `--hover N`
puts the pointer on CPU N's square and pastes its tooltip, a window of its
own, where it shows. `--busy N` keeps N processes busy, at the lowest priority, while
it waits: a real load, which the warning measures as it would any other.
"""

from __future__ import annotations

import argparse
import functools
import os
import pathlib
import subprocess
import sys
import tempfile
import time
from typing import Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent


def pictures() -> pathlib.Path:
    try:
        base = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        base = str(pathlib.Path.home() / "Pictures")
    return pathlib.Path(base) / "silux-test"


def simulated(snapshot, count: int, slow: Optional[int] = None):
    """`snapshot` with `count` logical CPUs, each a copy of one of its own,
    and CPU `slow`'s clock a fifth lower: made up, to see the mosaic."""
    import dataclasses

    real = snapshot.cpu.logical
    if real and count:
        logical = tuple(dataclasses.replace(real[i % len(real)], index=i, core_id=i // 2)
                        for i in range(count))
    else:
        logical = tuple(real)
    if slow is not None:
        logical = tuple(dataclasses.replace(cpu, freq_hz=round(cpu.freq_hz * 0.8))
                        if cpu.index == slow and cpu.freq_hz else cpu for cpu in logical)
    return dataclasses.replace(snapshot, cpu=dataclasses.replace(snapshot.cpu, logical=logical))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", choices=("idle", "running", "done"), default="running")
    parser.add_argument("--after", type=float, default=8.0,
                        help="seconds from the start to a capture half way")
    parser.add_argument("--length", type=float, default=None,
                        help="the test's length, one of those the tab offers")
    parser.add_argument("--threads", choices=("all", "one", "both"), default=None)
    parser.add_argument("--big", action="store_true", help="capture the large view")
    parser.add_argument("--clean", action="store_true",
                        help="the large view without frames or captions, as after H")
    parser.add_argument("--hover", type=int, default=None,
                        help="the CPU whose square the pointer is on")
    parser.add_argument("--share", action="store_true",
                        help="save what «Guardar imagen» saves instead of the window")
    parser.add_argument("--busy", type=int, default=0,
                        help="processes kept busy while it waits")
    parser.add_argument("--at", default="",
                        help="seconds from the start, «0,2,5»: a capture of the same test "
                             "at each, named after it")
    parser.add_argument("--depth", type=int, default=None,
                        help="passes of a tile each thread takes in a row (the test's, "
                             "by default)")
    parser.add_argument("--simulate", type=int, default=0,
                        help="logical CPUs the snapshots say this machine has")
    parser.add_argument("--slow", type=int, default=None,
                        help="a CPU the snapshots say runs a fifth under its clock")
    parser.add_argument("--out", type=pathlib.Path, default=None)
    parser.add_argument("--size", default="1100x900")
    parser.add_argument("--light", action="store_true")
    args, window_options = parser.parse_known_args()

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    # The history of what this runs, out of the user's.
    os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="silux-capture-")
    sys.path.insert(0, str(ROOT))
    from silux import cputest

    if args.depth is not None:
        os.environ[cputest.DEPTH_VARIABLE] = str(args.depth)

    if args.state != "idle" and cputest.native_module() is None:
        print("no native module with the processor test where Python looks", file=sys.stderr)
        return 1
    if args.share and args.state != "done":
        print("--share needs --state done: the image is of a finished test", file=sys.stderr)
        return 1
    out = args.out or pictures() / f"render-{args.state}{'-big' if args.big else ''}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    spinners = [subprocess.Popen([sys.executable, "-c", "while True: pass"],
                                 preexec_fn=lambda: os.nice(19))
                for _index in range(args.busy)]
    try:
        return run(args, window_options, out)
    finally:
        for spinner in spinners:
            spinner.kill()
            spinner.wait()


def pasted_tooltip(image, target) -> None:
    """The tooltip on show, a window of its own, painted where it is: the
    mosaic places it over the square."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QPainter
    from PySide6.QtWidgets import QApplication

    for widget in QApplication.topLevelWidgets():
        if widget.metaObject().className() == "QTipLabel" and widget.isVisible():
            tip = widget.grab().toImage()
            at = widget.pos() - target.mapToGlobal(QPoint(0, 0))
            painter = QPainter(image)
            painter.drawImage(at, tip)
            painter.end()


def hover(mosaic, cpu: int, target) -> None:
    """The pointer on `cpu`'s square, as a move of the mouse puts it."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    index = next(i for i, logical in enumerate(mosaic._cpus) if logical.index == cpu)
    at = mosaic._cell(index).center()
    QApplication.sendEvent(mosaic, QMouseEvent(
        QEvent.Type.MouseMove, at, QPointF(mosaic.mapToGlobal(at.toPoint())),
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


def run(args, window_options, out: pathlib.Path) -> int:
    from PySide6.QtCore import QTimer

    from silux import cputest
    from silux.collector import Collector
    from silux.privacidad import anonymize
    from silux.ui import app as appmod

    application, window, _options = appmod.build_app(
        ["--size", args.size, "--light" if args.light else "--dark", *window_options])
    window.show()
    collector = Collector()
    collector.interval_s = 0.1
    for step in range(3):
        if step:
            time.sleep(collector.interval_s)
        window._on_sample(simulated(anonymize(collector.snapshot()), args.simulate, args.slow))
        application.processEvents()
    collector.interval_s = 1.0
    window.select_section("nav.benchmark")
    window.benchmarks_page.select_tab("cpu")
    section = window.benchmarks_page.render_test
    if args.length is not None:
        section.length_box.setCurrentIndex(cputest.DURATIONS.index(args.length))
    if args.threads is not None:
        section.threads_box.setCurrentIndex(section.threads_box.findData(args.threads))
    section._describe()

    sampler = QTimer()
    sampler.setInterval(1000)
    sampler.timeout.connect(lambda: window._on_sample(
        simulated(anonymize(collector.snapshot()), args.simulate, args.slow)))
    sampler.start()

    if args.state != "idle":
        section.start()
        if not section.running:
            print("the test didn't start", file=sys.stderr)
            return 1
    if args.big:
        section.show_big()
        section.big.resize(*(int(n) for n in args.size.split("x")))
        if args.clean:
            section.big.toggle_overlays()

    def capture() -> None:
        # Before leaving the loop: quitting closes the windows, and the large
        # view goes when it is closed.
        target = section.big if args.big else window
        if args.share:
            image = section.share_image()
        else:
            if args.hover is not None:
                hover(section.cores_panel.mosaic, args.hover, target)
                application.processEvents()
            image = target.grab().toImage()
            if args.hover is not None:
                pasted_tooltip(image, target)
        image.setText("silux-anonimo", "anonima")
        image.save(str(out))
        application.quit()

    def capture_at(seconds: float, last: bool) -> None:
        # As it reaches the screen: a timer fires between the layouts'
        # requests, and the window caught halfway is one nobody sees.
        for _turn in range(5):
            application.processEvents()
        image = (section.big if args.big else window).grab().toImage()
        image.setText("silux-anonimo", "anonima")
        image.save(str(out.with_name(f"{out.stem}-{seconds:g}s{out.suffix}")))
        if last:
            application.quit()

    if args.at:
        moments = sorted(float(second) for second in args.at.split(","))
        for second in moments:
            QTimer.singleShot(round(second * 1000),
                              functools.partial(capture_at, second, second == moments[-1]))
    elif args.state == "done":
        section._run.finished.connect(lambda _results: QTimer.singleShot(1500, capture))
    else:
        # A busy machine is said after some 3 s of snapshots, and this, at
        # the lowest priority among busy processes, takes them late.
        idle_s = 9.0 if args.busy else 2.0
        QTimer.singleShot(round((args.after if args.state == "running" else idle_s) * 1000),
                          capture)
    application.exec()
    sampler.stop()
    section.stop()
    deadline = time.monotonic() + cputest.GRACE_S + 3
    while section.running and time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.05)
    print(f"capture saved in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
