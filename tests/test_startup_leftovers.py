"""What starting the window leaves in memory for nothing.

Checked in a process of its own: in the suite's, every module is already
imported and every cache already full.
"""

import os
import pathlib
import subprocess
import sys
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _in_a_new_process(code: str) -> str:
    environment = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, "-c", textwrap.dedent(code)],
                          cwd=str(ROOT), env=environment, capture_output=True,
                          text=True, timeout=180)
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout.strip()


class TestNoSourceKeptInLinecache(unittest.TestCase):
    """PySide6 reads the source of every module imported after it
    (`inspect.getsource`, to see whether it uses `__feature__`), and
    `linecache` kept those files whole for the rest of the session: 8 MB.
    """

    def test_the_window_starts_with_it_empty(self):
        kept = _in_a_new_process("""
            import linecache
            from silux.ui import app
            qapp, window, args = app.build_app([])
            print("\\n".join(name for name in linecache.cache if "silux" in name))
        """)
        self.assertEqual(kept, "")


class TestBenchmarkBuildsNothingOnImport(unittest.TestCase):
    """The window imports `benchmark` to show its results, and the 4 MB its
    workloads chew on were built right then, though the test runs in a child
    process."""

    def test_importing_it_takes_no_megabytes(self):
        kib = _in_a_new_process("""
            import tracemalloc
            tracemalloc.start()
            import silux.benchmark
            statistics = tracemalloc.take_snapshot().statistics("filename")
            print(sum(s.size for s in statistics
                      if s.traceback[0].filename.endswith("silux/benchmark.py")) // 1024)
        """)
        self.assertLess(int(kib), 256)


class TestTheWindowLoadsNoNetwork(unittest.TestCase):
    """Looking for a new version loaded `urllib`, `http.client`, `email` and
    `ssl` into the window, 3-6 MB for the whole session. It runs in a child,
    and here, offline, it says there is no connection."""

    NETWORK = ("ssl", "urllib.request", "http.client", "email")

    def test_after_a_version_check(self):
        answer = _in_a_new_process(f"""
            import sys
            from silux.i18n import _
            from silux.ui import app
            qapp, window, args = app.build_app([])
            window.buscar_actualizacion()
            window._tarea_de_red.wait(60000)
            qapp.processEvents()
            print(_("updates.err.network") in window.settings_page.update_status.text())
            print("loaded:" + ",".join(m for m in {self.NETWORK!r} if m in sys.modules))
        """)
        said_offline, loaded = answer.splitlines()
        self.assertEqual(said_offline, "True")
        self.assertEqual(loaded, "loaded:")


if __name__ == "__main__":
    unittest.main()
