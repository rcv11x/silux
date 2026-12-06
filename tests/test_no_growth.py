"""A session does not grow.

After warming up (every page open, the charts full), forty rounds of every
page with two snapshots in turn, hiding and showing, two changes of theme and
the report opened and closed. At the end: the same `QObject`s as after
warming up, neither more nor fewer; less than 256 KB more of Python; and at
most three of the session's snapshots alive. A page or a dialog let go but
kept by a reference, a cache with no top, a snapshot held by a page: any of
them shows here.

The charts fill while warming up (`charts.POINTS_KEPT`): filling them is not
growing. Warming up also changes the theme there and back: rebuilt pages can
wrap a row of chips over one line more than at startup, at the width they
have then, and that is layout, not growth.
"""

import collections
import dataclasses
import gc
import tracemalloc
import unittest

from tests import pantalla, qt
from tests.interval import later
from tests.test_chart_series import _cpu_temp
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtCore import QObject
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

ROUNDS = 40
PYTHON_GROWTH = 256 * 1024
SNAPSHOTS_ALIVE = 3


def interned_table_filters() -> list:
    """Python 3.10's pathlib interns every path component. Interned strings
    are mortal, but the slots they leave in the interpreter's table come
    back only when the table is rebuilt, and tracemalloc sees the new table
    at the line that interned, not the old one go if it was made before
    tracing began: megabytes that nothing keeps. Only those calls are left
    out; the components themselves and the paths still count where they are
    made."""
    import inspect
    import pathlib

    flavour = getattr(pathlib, "_Flavour", None)
    if flavour is None or not hasattr(flavour, "parse_parts"):
        return []
    lines, first = inspect.getsourcelines(flavour.parse_parts)
    return [tracemalloc.Filter(False, pathlib.__file__, first + offset)
            for offset, line in enumerate(lines) if "sys.intern(" in line]


@unittest.skipIf(QApplication is None, "no PySide6")
class _Session(unittest.TestCase):
    dump = ""

    def setUp(self):
        qt.app()
        self.first = shared_snapshot(EQUIPOS / self.dump)
        # Two samples that differ, so every page rewrites what it shows.
        self.second = _cpu_temp(self.first, 71.0)
        self.second = dataclasses.replace(self.second, cpu=dataclasses.replace(
            self.second.cpu, usage_percent=63.0))
        self.seconds = 0.0

    def sample(self, window) -> None:
        self.seconds += 1.0
        turn = self.second if int(self.seconds) % 2 else self.first
        window._on_sample(later(turn, self.seconds))
        QApplication.processEvents()

    def every_page(self, window, sections) -> None:
        for section in sections:
            window.select_section(section)
            self.sample(window)

    def settle(self) -> None:
        qt.flush_deletes()
        gc.collect()

    def theme(self, window, name: str) -> None:
        window._on_preferences(dataclasses.replace(window.prefs, theme=name))
        self.settle()

    def report(self, window) -> None:
        window.open_report(send=False)
        QApplication.processEvents()
        dialog = window._report_preview
        dialog.cancel_annex()
        dialog.close()
        self.settle()

    @staticmethod
    def kinds(window) -> collections.Counter:
        """The window's QObjects by class, and by parent's class."""
        return collections.Counter(
            f"{type(o).__name__} in {type(o.parent()).__name__}"
            for o in window.findChildren(QObject))

    @staticmethod
    def snapshots_alive() -> dict:
        """Every snapshot alive in the process, by id()."""
        from silux.model import Snapshot
        gc.collect()
        return {id(o): o for o in gc.get_objects() if isinstance(o, Snapshot)}

    def hide_and_show(self, window) -> None:
        window.hide()
        self.sample(window)
        self.sample(window)
        window.show()

    def test_it_does_not_grow(self):
        # Other tests in the same process leave their snapshots: only those
        # born in this session count. Kept, not only their ids, so that no
        # new one can take the id of one let go meanwhile.
        alive_before = self.snapshots_alive()
        with pantalla.Ventana(self.first) as window:
            # From the start: tracemalloc only counts as freed what it saw
            # allocated, and the pages warming up builds are let go later.
            tracemalloc.start()
            try:
                sections = [name for name in window.section_names()
                            if window.select_section(name)]
                # Once each thing the session does, so what is only done the
                # first time (an import, a cache) is not counted as growth.
                self.every_page(window, sections)
                self.hide_and_show(window)
                self.theme(window, "light")
                self.theme(window, "dark")
                self.report(window)
                window.select_section(sections[0])
                from silux.charts import POINTS_KEPT
                for _point in range(POINTS_KEPT + 4):
                    self.sample(window)
                self.every_page(window, sections)
                self.settle()
                objects = self.kinds(window)
                before = tracemalloc.take_snapshot()

                for turn in range(ROUNDS):
                    if turn == 10:
                        self.hide_and_show(window)
                    elif turn == 15:
                        self.theme(window, "light")
                    elif turn == 25:
                        self.theme(window, "dark")
                    elif turn == 30:
                        self.report(window)
                    self.every_page(window, sections)
                self.settle()
                after = tracemalloc.take_snapshot()
            finally:
                tracemalloc.stop()

            # The same ones, not just not more: a theme change rebuilds the
            # pages, and with them what a leak in a page had piled up.
            now = self.kinds(window)
            self.assertEqual((dict(now - objects), dict(objects - now)), ({}, {}),
                             "QObjects that grew, and that went")
            ignore = [tracemalloc.Filter(False, tracemalloc.__file__), *interned_table_filters()]
            growth = after.filter_traces(ignore).compare_to(before.filter_traces(ignore), "lineno")
            grown = sum(stat.size_diff for stat in growth)
            self.assertLess(grown, PYTHON_GROWTH, "\n".join(str(stat) for stat in growth[:10]))
            born = [i for i in self.snapshots_alive() if i not in alive_before]
            self.assertLessEqual(len(born), SNAPSHOTS_ALIVE)


class TestThe5800X3D(_Session):
    dump = "5800x3d"


class TestALaptopWithABattery(_Session):
    dump = "ryzen-ai9-hx370"


del _Session

if __name__ == "__main__":
    unittest.main()
