"""The report says the why the window gives on hover.

What only says a datum can't be read moved from the page to the tooltip of
its «—», and what a card doesn't have to its title's tooltip. The report
has no hover: a «—» with its why is written «— (why)», and a card title's
tooltip goes under the title, so a tester's report still says why each
datum is missing. Rows of a card that share a why have it once, on the first.

The cases: a CPU row at «—» with its why (fx-8150's base); a graphics row at
«—» with its driver's why (fx-8150's card); a card title's tooltip (an
Intel iGPU's «Relojes y enlace», i5-10400). Not said: a value's tooltip
that isn't a «—» (an AMD's unpublished power limits on its TDP's).
"""

import unittest
from unittest import mock

from silux.i18n import _
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheReportSaysWhy(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from silux.ui import full_report

        cls.snapshot = shared_snapshot(EQUIPOS / "fx-8150")
        cls.report = full_report.build(cls.snapshot, sections=["cpu", "graficos"],
                                       anonymous=True)

    def test_a_cpu_dash_with_its_why(self):
        note = next(n for n in self.snapshot.notes if n.path == "cpu.clocks.base_hz")
        self.assertIn(f"- {_('cpu.clock.base')}: — ({note.message}", self.report)

    def test_a_card_titles_tooltip_under_it(self):
        # An Intel iGPU's «Relojes y enlace»: no SoC, profile nor PCIe link.
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "i5-10400"),
                                   sections=["graficos"], anonymous=True)
        lines = report.splitlines()
        title = lines.index(f"#### {_('gpu.card.clocks')}")
        self.assertEqual(lines[title + 1], "")
        self.assertIn(_("gpu.na.intel.clocks"), lines[title + 2])

    def test_the_folded_line_is_a_list_of_its_own(self):
        # Each why a bullet and a blank line after: bare lines ran, with the
        # figures under them, into one Markdown paragraph. Marked «*», not
        # «-»: a blank line doesn't end a list in CommonMark, so the card's
        # «- …» rows after it joined it; another marker starts another list.
        lines = self.report.splitlines()
        # At its sibling cards' level, «###» on CPU, not one below them.
        title = next(i for i, line in enumerate(lines)
                     if line.startswith("### ") and "no se pueden leer" in line)
        rows = lines[title + 2:title + 7]
        self.assertTrue(all(row.startswith("* ") for row in rows), rows)
        self.assertEqual(lines[title + 7], "")
        self.assertTrue(rows[0].startswith(f"* {_('cpu.field.voltage')}: "), rows[0])

    def test_a_card_after_the_grey_line_is_not_in_its_list(self):
        # core2-e7400's GeForce 9500 GT on nouveau: its temperature, the row
        # after the grey line, read as one more why.
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "core2-e7400"),
                                   sections=["graficos"], anonymous=True)
        lines = report.splitlines()
        title = next(i for i, line in enumerate(lines) if line.endswith(_("gpu.unread")))
        # At the level of the card titles beside it.
        self.assertEqual(lines[title], f"#### {_('gpu.unread')}")
        rows = [line for line in lines[title + 1:] if line][:4]     # three whys and it
        whys = [row for row in rows if row.startswith("* ")]
        after = next(row for row in rows if not row.startswith("* "))
        self.assertTrue(whys)
        self.assertTrue(after.startswith("- "), after)

    def test_a_row_the_card_may_not_have_is_no_dash(self):
        # A GeForce 210 under nouveau has no AMD SoC clock nor its rails:
        # what no rule names can't be told from what exists, so it goes,
        # the driver's sentence on the card's title.
        graphics = self.report.split("## Gráficos", 1)[1]
        for row in ("SoC", "Regulador del SoC", "Voltaje del SoC"):
            with self.subTest(row=row):
                self.assertNotIn(f"- {row}: —", graphics)
        self.assertIn("nouveau no da más relojes", graphics)

    def test_an_apus_carve_out_has_no_vram_rows(self):
        # An integrated GPU's memory is borrowed: no chips, no rail of its own.
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "ryzen7-8700g"),
                                   sections=["graficos"], anonymous=True)
        for key in ("gpu.vram.chips", "gpu.sensor.vmemphy"):
            with self.subTest(key=key):
                self.assertNotIn(f"- {_(key)}: —", report)

    def test_no_bare_dash_where_the_window_gives_a_why(self):
        # Every «—» line of Graphics says why, or its why is already written
        # above it in its own card. What each row gives on hover is read from
        # the same report with no why taken off.
        from silux.ui import full_report

        with mock.patch.object(full_report, "_why_once", lambda lines: lines):
            whole = full_report.build(self.snapshot, sections=["graficos"], anonymous=True)
        whole = whole.split("## Gráficos", 1)[1].splitlines()
        written = self.report.split("## Gráficos", 1)[1].splitlines()
        self.assertEqual(len(written), len(whole))
        self.assertEqual([line for line in whole if line.endswith(": —")], [])
        card: list[str] = []
        bare = []
        for line, with_its_why in zip(written, whole):
            if line.startswith("#"):
                card = []
            elif line.endswith(": —"):
                bare.append(line)
                why = with_its_why.removeprefix(line).strip()
                self.assertTrue(any(above.endswith(why) for above in card), with_its_why)
            card.append(line)
        self.assertEqual(bare, [f"- {_('gpu.clock.memory')}: —"])


class TestOnlyAValuesOwnWhy(unittest.TestCase):
    """A table's row tooltip is on each of its cells, and says nothing of
    the cell's «—»: neither underlined nor written after it."""

    def test_a_rows_tooltip_is_not_an_explanation(self):
        from silux.ui.widgets import Table
        from tests import qt

        qt.app()
        table = Table(["Name", "Driver"])
        self.addCleanup(lambda: qt.close_and_delete(table))
        table.set_rows([("USB", "—")], tooltips=["PCI 0000:02:00.0"])
        cell = table._cells[0][1]
        self.assertEqual(cell.toolTip(), "PCI 0000:02:00.0")
        self.assertFalse(cell.explained())
        # The same table, its cells kept: a row tooltip again.
        table.set_rows([("USB", "—")], tooltips=["PCI 0000:02:00.0"])
        self.assertFalse(table._cells[0][1].explained())
        # A cell's own why still is one.
        table.set_cell_tooltip(0, 1, "no driver")
        self.assertTrue(table._cells[0][1].explained())

    def test_the_report_has_no_row_tooltip_after_a_dash(self):
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "fx-8150"), anonymous=True)
        self.assertNotIn("— (Dirección PCI", report)

    def test_a_flash_drive_has_no_sata_why(self):
        # A USB flash drive has neither SMART nor drivetemp: a bare «—».
        from silux.ui import full_report

        report = full_report.build(shared_snapshot(EQUIPOS / "7800x3d"),
                                   sections=["almacenamiento"], anonymous=True)
        flash = next(line for line in report.splitlines()
                     if line.startswith("| sdb | DataTraveler"))
        self.assertNotIn(_("storage.tip.notemp"), flash)


if __name__ == "__main__":
    unittest.main()
