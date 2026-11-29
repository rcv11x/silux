#!/usr/bin/env python3
"""A capture of the processor test's preview half way through: the real
window, without a screen, with the test running.

    python3 tools/capture_render.py                 # after 6 s, to ~/Pictures/silux-test/render.png
    python3 tools/capture_render.py --after 2 --out FILE --size 1100x900 --light

Only Silux's window is captured: it is grabbed, never the screen. What it
shows comes from a snapshot made anonymous, and the image says so inside,
as `--screenshot --anonymous` does. Any other option goes to the window
(`--compact`, `--font-scale`…). The test is cancelled after the capture: a
stopped test has no figure and isn't saved. It needs a native module with
the processor test where Python finds it (for a worktree, its
`target/pyext` on PYTHONPATH).
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def pictures() -> pathlib.Path:
    try:
        base = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        base = str(pathlib.Path.home() / "Pictures")
    return pathlib.Path(base) / "silux-test"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--after", type=float, default=6.0,
                        help="seconds from the start to the capture")
    parser.add_argument("--out", type=pathlib.Path, default=None)
    parser.add_argument("--size", default="1100x900")
    parser.add_argument("--light", action="store_true")
    args, window_options = parser.parse_known_args()

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import QTimer

    from silux import cputest
    from silux.collector import Collector
    from silux.privacidad import anonymize
    from silux.ui import app as appmod

    if cputest.native_module() is None:
        print("no native module with the processor test where Python looks", file=sys.stderr)
        return 1
    out = args.out or pictures() / "render.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    application, window, _options = appmod.build_app(
        ["--size", args.size, "--light" if args.light else "--dark", *window_options])
    window.show()
    collector = Collector()
    collector.interval_s = 0.1
    for step in range(3):
        if step:
            time.sleep(collector.interval_s)
        window._on_sample(anonymize(collector.snapshot()))
        application.processEvents()
    window.select_section("nav.benchmark")
    window.benchmarks_page.select_tab("cpu")
    card = window.benchmarks_page.render_card
    card.start()
    if not card.running:
        print("the test didn't start", file=sys.stderr)
        return 1
    QTimer.singleShot(round(args.after * 1000), application.quit)
    application.exec()
    image = window.grab().toImage()
    image.setText("silux-anonimo", "anonima")
    image.save(str(out))
    card.stop()
    deadline = time.monotonic() + cputest.GRACE_S + 3
    while card.running and time.monotonic() < deadline:
        application.processEvents()
        time.sleep(0.05)
    print(f"capture saved in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
