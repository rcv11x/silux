"""A change of theme can't be cut short by Python's garbage collector.

A window let go of while something still points back at it (a cycle) stays
alive in Qt until the collector finds it. A new style sheet has Qt measure
every widget alive, and measuring calls our own `minimumSizeHint`: the
collector could pass right there and delete the window Qt was going through.
The process died in `QWidgetItemV2::updateCacheIfNecessary`, under
`theme.apply`: in the suite, always in the test after one whose mock kept the
window it was called with.

Each case runs in a process of its own: the fault takes the process down.
"""

import os
import subprocess
import sys
import unittest

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

# A page as the window's (a `ScrollPage` with our labels in its layouts), let
# go of in a cycle, and the collector passing while a label is measured: the
# interpreter does it wherever it likes, but only while it is on.
SCRIPT = """
import gc
import sys

from PySide6.QtWidgets import QVBoxLayout, QWidget

from silux.ui import theme
from silux.ui.widgets import ElidingLabel, ScrollPage
from tests import qt

app = qt.app()
theme.apply(app, "dark", "normal")
measured = []


class Label(ElidingLabel):
    def minimumSizeHint(self):
        if gc.isenabled():
            measured.append(True)
            gc.collect()
        return super().minimumSizeHint()


gc.collect()
gc.disable()
page = ScrollPage()
content = QWidget()
column = QVBoxLayout(content)
for number in range(20):
    column.addWidget(Label(f"label {number}"))
page.setWidget(content)
page.setWidgetResizable(True)
page.resize(400, 300)
page.show()
app.processEvents()
page.close()
page.itself = page
del page, content, column
gc.enable()
{change}
app.processEvents()
assert gc.isenabled(), "the collector was left off"
assert not [w for w in app.topLevelWidgets() if isinstance(w, ScrollPage)], "still alive"
print("whole")
"""


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheCollectorWaits(unittest.TestCase):
    def run_with(self, change):
        done = subprocess.run(
            [sys.executable, "-c", SCRIPT.replace("{change}", change)],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn("whole", done.stdout)

    def test_a_new_theme(self):
        self.run_with('theme.apply(app, "light", "normal")')

    def test_the_suites_own_theme_put_back(self):
        self.run_with("qt.reset_theme()")


@unittest.skipIf(QApplication is None, "no PySide6")
class TestTheCollectorIsLeftAsItWas(unittest.TestCase):
    def setUp(self):
        import gc

        from tests import qt

        self.app = qt.app()
        self.addCleanup(gc.enable)

    def test_on_or_off(self):
        import gc

        from silux.ui import theme

        for before in (gc.enable, gc.disable):
            before()
            expected = gc.isenabled()
            with self.subTest(on=expected):
                theme.apply(self.app, "dark", "normal")
                self.assertEqual(gc.isenabled(), expected)

    def test_even_when_something_fails(self):
        import gc

        from silux.ui import theme

        gc.enable()
        with self.assertRaises(ValueError):
            with theme.no_collection(self.app):
                self.assertFalse(gc.isenabled())
                raise ValueError
        self.assertTrue(gc.isenabled())


if __name__ == "__main__":
    unittest.main()
