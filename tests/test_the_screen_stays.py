"""A window let go of doesn't take the screen with it.

PySide takes what `widget.screen()` returns for the widget's own. Up to 6.9,
the compat AppImage's, Python collecting the widget deleted the screen, and
the next window opened crashed in `QWidget::screen`. Seen in the CI's compat
half, in `test_restart_keeps`.
"""

import os
import pathlib
import re
import subprocess
import sys
import unittest

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

ROOT = pathlib.Path(__file__).resolve().parent.parent

# In a process of its own: what it checks for takes it down.
LET_GO = """
import gc
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget
from silux.ui.widgets import screen_of
app = QApplication([])
for _round in range(20):
    window = QMainWindow()
    window.show()
    assert screen_of(window) is not None
    window.close()
    window.itself = window
    del window
    gc.collect()
    QMainWindow().show()
    assert app.primaryScreen().availableGeometry().width() > 0
print("still here")
"""


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheScreenStays(unittest.TestCase):

    def test_after_the_window_that_asked_for_it_is_collected(self):
        done = subprocess.run([sys.executable, "-c", LET_GO], cwd=ROOT, text=True,
                              capture_output=True, timeout=60,
                              env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "still here"), done.stderr)

    def test_nobody_asks_a_widget_for_it_but_screen_of(self):
        asking = [f"{path.relative_to(ROOT)}:{number}"
                  for path in sorted((ROOT / "silux").rglob("*.py"))
                  for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
                  if re.search(r"\.screen\(\)", line.split("#")[0]) and "`" not in line]
        self.assertEqual(len(asking), 1, asking)
        self.assertTrue(asking[0].startswith("silux/ui/widgets.py:"), asking)


if __name__ == "__main__":
    unittest.main()
