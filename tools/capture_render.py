#!/usr/bin/env python3
"""Captures of the processor test's tab: before a test, half way through, at
the end, and its large view. The real window, without a screen.

    python3 tools/capture_render.py                               # half way, 8 s in
    python3 tools/capture_render.py --state idle --size 720x900 --light
    python3 tools/capture_render.py --state done --length 60 --out FILE
    python3 tools/capture_render.py --state running --big --after 20
    python3 tools/capture_render.py --state running --simulate 128     # the panel's mosaic

Only Silux's window is captured: it is grabbed, never the screen. What it
shows comes from snapshots made anonymous, one a second as the sampler
takes them, and the image says so inside, as `--screenshot --anonymous`
does. A test still running after the capture is cancelled. Tests that end
are saved to a temporary folder's history, not to the user's. It needs a
native module with the processor test where Python finds it (for a
worktree, its `target/pyext` on PYTHONPATH). Any other option goes to the
window (`--compact`, `--font-scale`…). `--simulate N` gives the snapshots N
logical CPUs, made up from this machine's, to see the panel of a bigger
machine: the test itself still runs on this one's.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def pictures() -> pathlib.Path:
    try:
        base = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        base = str(pathlib.Path.home() / "Pictures")
    return pathlib.Path(base) / "silux-test"


def simulated(snapshot, count: int):
    """`snapshot` with `count` logical CPUs, each a copy of one of its own."""
    import dataclasses

    real = snapshot.cpu.logical
    if not count or not real:
        return snapshot
    logical = tuple(dataclasses.replace(real[i % len(real)], index=i, core_id=i // 2)
                    for i in range(count))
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
    parser.add_argument("--simulate", type=int, default=0,
                        help="logical CPUs the snapshots say this machine has")
    parser.add_argument("--out", type=pathlib.Path, default=None)
    parser.add_argument("--size", default="1100x900")
    parser.add_argument("--light", action="store_true")
    args, window_options = parser.parse_known_args()

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    # The history of what this runs, out of the user's.
    os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="silux-capture-")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import QTimer

    from silux import cputest
    from silux.collector import Collector
    from silux.privacidad import anonymize
    from silux.ui import app as appmod

    if args.state != "idle" and cputest.native_module() is None:
        print("no native module with the processor test where Python looks", file=sys.stderr)
        return 1
    out = args.out or pictures() / f"render-{args.state}{'-big' if args.big else ''}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    application, window, _options = appmod.build_app(
        ["--size", args.size, "--light" if args.light else "--dark", *window_options])
    window.show()
    collector = Collector()
    collector.interval_s = 0.1
    for step in range(3):
        if step:
            time.sleep(collector.interval_s)
        window._on_sample(simulated(anonymize(collector.snapshot()), args.simulate))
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
        simulated(anonymize(collector.snapshot()), args.simulate)))
    sampler.start()

    if args.state != "idle":
        section.start()
        if not section.running:
            print("the test didn't start", file=sys.stderr)
            return 1
    if args.big:
        section.show_big()
        section.big.resize(*(int(n) for n in args.size.split("x")))

    def capture() -> None:
        # Before leaving the loop: quitting closes the windows, and the large
        # view goes when it is closed.
        target = section.big if args.big else window
        image = target.grab().toImage()
        image.setText("silux-anonimo", "anonima")
        image.save(str(out))
        application.quit()

    if args.state == "done":
        section._run.finished.connect(lambda _results: QTimer.singleShot(1500, capture))
    else:
        QTimer.singleShot(round((args.after if args.state == "running" else 2.0) * 1000),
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
