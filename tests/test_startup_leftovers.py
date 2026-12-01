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


if __name__ == "__main__":
    unittest.main()
