"""A page header's labels and a bar's legend, as text and not in pills.

Every label of a header was a rounded pill («silux-pc», «AM4 (PGA-1331)»,
«2 × NVMe»), and so was each item of a bar's legend («Aplicaciones
9.4 GiB»). A pill says «state» or «something to press», and they were
neither. Now a header's labels are secondary text separated by «·», like
the line above them, all in its grey; a legend, its colour
square, its name and its figure. The «·» is painted, not written: the
report reads the same labels and joins them with its own.

The cases:
- every page with a header, on a desktop (`5800x3d`) and on a laptop with
  a battery (`core-ultra5-225u`): no pill in it;
- none in the accent, the first included; one alone, no «·»;
- a header that wraps at a narrow window: the first of each line without
  its «·»;
- the legends of Home, Memory and Storage: text with their square;
- what stays in pills, out of this change: the CPU's instruction sets,
  Caches' sizes and Settings' names;
- a header with no labels (Battery without a battery): nothing.
"""

import unittest

from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

TEXT = {"HeaderText"}
PILLS = {"Badge", "BadgeQuiet"}


def _labels(row):
    from silux.ui.widgets import Badge

    return [w for w in row.findChildren(Badge) if not w.isHidden()]


def _pages(dump):
    """Each page's header row and legends, by page."""
    from silux.ui.widgets import ChipRow

    found = {}
    with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
        for key, page in pantalla.recorrer(window):
            geometry.settle(qt.app())
            rows = [(row._as_text, bool(row._swatches),
                     [(w.objectName(), w._separated, w.text()) for w in _labels(row)])
                    for row in page.findChildren(ChipRow)]
            found[key] = rows
    return found


class TestHeaders(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.pages = {dump: _pages(dump) for dump in ("5800x3d", "core-ultra5-225u")}

    def test_every_header_is_text(self):
        with_labels = {}
        for dump, pages in self.pages.items():
            for key, rows in pages.items():
                # Caches' sizes are text too, but a row of data, not a
                # header: on a narrow page it wraps (test_what_stays_in_pills).
                if key == "nav.caches":
                    continue
                for as_text, _legend, labels in rows:
                    if not as_text or not labels:
                        continue
                    with_labels.setdefault(dump, set()).add(key)
                    with self.subTest(dump=dump, page=key):
                        self.assertLessEqual({kind for kind, _sep, _text in labels}, TEXT)
                        # One line here: a «·» before all but the first.
                        self.assertEqual([sep for _kind, sep, _text in labels],
                                         [False] + [True] * (len(labels) - 1))
        # Every page that still has labels in its header. Home, CPU, Board,
        # Graphics, Storage, Network and System have one line of text instead
        # (point f of the author's review). Memory has them with its modules
        # read (the laptop's soldered memory), Devices with a slow device to
        # mark (the desktop), Battery with a battery.
        self.assertEqual(with_labels, {"5800x3d": {"nav.devices"},
                                       "core-ultra5-225u": {"nav.memory", "nav.battery"}})

    def test_none_in_the_accent(self):
        # The first label went in the accent: «2 × NVMe», the machine's
        # name, and two on Graphics, singled out for no reason.
        for dump, pages in self.pages.items():
            for key, rows in pages.items():
                for as_text, _legend, labels in rows:
                    if as_text:
                        with self.subTest(dump=dump, page=key):
                            self.assertEqual({kind for kind, _sep, _text in labels} - {"HeaderText"},
                                             set())

    def test_legends_are_text(self):
        for page in ("nav.home", "nav.memory", "nav.storage"):
            with self.subTest(page=page):
                legends = [labels for _text, legend, labels in self.pages["5800x3d"][page]
                           if legend]
                self.assertTrue(legends)
                for labels in legends:
                    self.assertEqual({kind for kind, _sep, _text in labels}, {"LegendItem"})

    def test_what_stays_in_pills(self):
        # The CPU's instruction sets. Caches' sizes went to text (points c
        # and h of the author's review).
        pills = [labels for as_text, legend, labels in self.pages["5800x3d"]["nav.cpu"]
                 if not as_text and not legend and labels]
        self.assertTrue(pills)
        for labels in pills:
            self.assertLessEqual({kind for kind, _sep, _text in labels}, PILLS)
        caches = [labels for as_text, legend, labels in self.pages["5800x3d"]["nav.caches"]
                  if labels]
        self.assertTrue(caches)
        for labels in caches:
            self.assertLessEqual({kind for kind, _sep, _text in labels}, TEXT)

    def test_no_battery_no_labels(self):
        rows = self.pages["5800x3d"].get("nav.battery", [])
        self.assertFalse([labels for as_text, _legend, labels in rows if as_text and labels])


class TestANarrowHeader(unittest.TestCase):

    def test_each_line_starts_without_its_dot(self):
        # The CPU's labels in a window too narrow for them on one line.
        from silux.ui.widgets import ChipRow

        qt.app()
        row = ChipRow(as_text=True)
        row.set_chips(["Ryzen 7 (Vermeer)", "AM4 (PGA-1331)", "TSMC N7FF", "x86_64"],
                      highlight_first=True)
        row.resize(160, 200)
        row.show()
        geometry.settle(qt.app())
        try:
            labels = _labels(row)
            lines = {}
            for label in labels:
                lines.setdefault(label.y(), []).append(label)
            self.assertGreater(len(lines), 1, "it wraps")
            for line in lines.values():
                line.sort(key=lambda w: w.x())
                self.assertEqual([w._separated for w in line],
                                 [False] + [True] * (len(line) - 1))
            # The «·» isn't its text: what the report reads is the label.
            self.assertEqual([w.text() for w in labels],
                             ["Ryzen 7 (Vermeer)", "AM4 (PGA-1331)", "TSMC N7FF", "x86_64"])
        finally:
            qt.close_and_delete(row)


if __name__ == "__main__":
    unittest.main()
