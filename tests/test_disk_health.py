"""A drive's health at a glance: fine, watch, or back it up now, from what
the NVMe specification or the drive itself declares, never a threshold of
ours; and «no data» or «with permissions» when there is nothing to judge.

The NVMe Critical Warning byte is set bit by bit as the specification
defines it (NVM Express Base, SMART / Health Information log, byte 0):
bit 0 spare below its threshold, bit 1 temperature, bit 2 reliability
degraded, bit 3 read-only, bit 4 volatile memory backup failed, bit 5
persistent memory region read-only.
"""

import unittest

from silux import disk_health
from silux.i18n import _
from silux.model import DiskHealth


def nvme(**fields) -> DiskHealth:
    base = dict(power_on_hours=9237, critical_warning=0, percentage_used=3,
                spare_percent=100, media_errors=0)
    base.update(fields)
    return DiskHealth(**base)


class TestNvme(unittest.TestCase):
    def test_nothing_to_say_is_fine(self):
        self.assertEqual(disk_health.verdict(nvme()).level, disk_health.FINE)

    def test_spare_reliability_and_read_only_mean_back_it_up_now(self):
        for bit in (0, 2, 3):
            with self.subTest(bit=bit):
                verdict = disk_health.verdict(nvme(critical_warning=1 << bit))
                self.assertEqual(verdict.level, disk_health.BACKUP)

    def test_temperature_and_the_backup_device_mean_watch(self):
        for bit in (1, 4, 5):
            with self.subTest(bit=bit):
                self.assertEqual(disk_health.verdict(nvme(critical_warning=1 << bit)).level,
                                 disk_health.WATCH)

    def test_its_life_used_up_means_back_it_up_now(self):
        self.assertEqual(disk_health.verdict(nvme(percentage_used=100)).level, disk_health.BACKUP)
        self.assertEqual(disk_health.verdict(nvme(percentage_used=120)).level, disk_health.BACKUP)

    def test_data_it_could_not_give_back_means_watch(self):
        verdict = disk_health.verdict(nvme(media_errors=2))
        self.assertEqual(verdict.level, disk_health.WATCH)
        self.assertEqual([(r.code, r.count) for r in verdict.reasons], [("media_errors", 2)])


class TestSata(unittest.TestCase):
    def sata(self, **fields):
        base = dict(power_on_hours=3148, reallocated_sectors=0, pending_sectors=0,
                    uncorrectable_sectors=0, attributes=((5, 100, 0), (199, 200, 0)))
        base.update(fields)
        return DiskHealth(**base)

    def test_errors_it_couldnt_correct_are_said_and_it_is_still_fine(self):
        """A Kingston A400 said «no errors and no warnings from the drive
        itself» over «187 · Uncorrected errors: 1» in its diagnosis."""
        from silux import render

        for count, key in ((1, "disk.health.fine.uncorrected.one"),
                           (1200, "disk.health.fine.uncorrected")):
            with self.subTest(count=count):
                verdict = disk_health.verdict(self.sata(attributes=((5, 100, 0), (187, 100, count))))
                self.assertEqual((verdict.level, verdict.reasons), (disk_health.FINE, ()))
                self.assertEqual(render.disk_health_text(verdict),
                                 _(key).format(n=render.thousands(count)))
        # None counted, or a drive without that attribute: as before.
        for attributes in (((187, 100, 0),), ((5, 100, 0),)):
            with self.subTest(attributes=attributes):
                self.assertEqual(render.disk_health_text(
                    disk_health.verdict(self.sata(attributes=attributes))),
                    _("disk.health.fine.text"))

    def test_with_a_reason_to_watch_the_reason_is_said(self):
        from silux import render

        both = disk_health.verdict(self.sata(attributes=((187, 100, 1), (199, 100, 395))))
        self.assertEqual(both.level, disk_health.WATCH)
        self.assertIn("395", render.disk_health_text(both))

    def test_where_187_is_something_else_nothing_is_said_of_it(self):
        from silux import drivedb, render

        # The one family smartmontools has it as «Unknown_JMF_Attribute» in.
        self.assertIn("Unknown_JMF_Attribute", drivedb.NO_FAULT_NAMES)
        verdict = disk_health.verdict(self.sata(attributes=((187, 100, 7),),
                                                no_fault_attributes=(187,)))
        self.assertEqual(render.disk_health_text(verdict), _("disk.health.fine.text"))

    def test_sectors_replaced_mean_watch_never_back_it_up(self):
        verdict = disk_health.verdict(self.sata(reallocated_sectors=3))
        self.assertEqual(verdict.level, disk_health.WATCH)

    def test_a_cable_error_says_it_is_the_cable(self):
        verdict = disk_health.verdict(self.sata(attributes=((5, 100, 0), (199, 200, 12))))
        self.assertEqual(verdict.level, disk_health.WATCH)
        self.assertEqual([(r.code, r.count) for r in verdict.reasons], [("cable", 12)])

    def test_a_cable_error_says_between_what_and_what(self):
        """395 of them on an SSD in a USB enclosure were «between the drive
        and the board», and «back up what matters» if they went up."""
        from silux import render

        for count, one in ((1, ".one"), (1008, "")):
            verdict = disk_health.verdict(self.sata(attributes=((199, 100, count),)))
            for usb, key in ((False, "disk.warn.cable"), (True, "disk.warn.cable.usb")):
                with self.subTest(count=count, usb=usb):
                    self.assertEqual(render.disk_health_text(verdict, usb=usb),
                                     _(key + one).format(n=render.thousands(count)))

    def test_with_another_reason_each_says_what_to_do_about_its_own(self):
        from silux import render

        verdict = disk_health.verdict(self.sata(
            reallocated_sectors=3, attributes=((5, 100, 3), (199, 100, 12))))
        text = render.disk_health_text(verdict)
        hint = _("disk.health.watch.hint")
        cable = _("disk.warn.cable").format(n=render.thousands(12))
        self.assertTrue(text.endswith(f"{hint} {cable}"), text)

    def test_the_page_tells_a_usb_drive_from_a_sata_one(self):
        """A 5700U has two SSDs in USB enclosures; an i7-6700K's are SATA."""
        import dataclasses

        from silux import render
        from tests import geometry, pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        health = self.sata(attributes=((199, 100, 395),))
        for dump, transport, key in (("ryzen7-5700u", "usb", "disk.warn.cable.usb"),
                                     ("i7-6700k", "sata", "disk.warn.cable")):
            snapshot = shared_snapshot(EQUIPOS / dump)
            names = [d.name for d in snapshot.disks if d.transport == transport]
            self.assertTrue(names)
            read = dataclasses.replace(snapshot, disks=tuple(
                dataclasses.replace(d, health=health) if d.name in names else d
                for d in snapshot.disks))
            app = qt.app()
            with pantalla.Ventana(read) as window:
                window.select_section("Almacenamiento")
                geometry.settle(app)
                for name in names:
                    with self.subTest(dump=dump, disk=name):
                        self.assertEqual(window.storage_page._cards[name].why.text(),
                                         _(key).format(n=render.thousands(395)))


class TestWhatToWatch(unittest.TestCase):
    """«If the figure goes up» is for a count: an NVMe at 2 % of its life
    said it, a figure that only goes down (a Ryzen 9 3900X's report,
    December 2026)."""

    def _text(self, *reasons):
        from silux import render
        return render.disk_health_text(disk_health.Verdict(disk_health.WATCH, reasons))

    def test_a_count_says_if_it_goes_up(self):
        from silux.i18n import _
        text = self._text(disk_health.Reason("media_errors", 3))
        self.assertIn(_("disk.health.watch.hint"), text)

    def test_life_left_says_it_goes_down(self):
        from silux.i18n import _
        text = self._text(disk_health.Reason("life_low", 2))
        self.assertNotIn(_("disk.health.watch.hint"), text)
        self.assertIn(_("disk.health.watch.life"), text)

    def test_a_count_among_others_still_says_it(self):
        from silux.i18n import _
        text = self._text(disk_health.Reason("life_low", 2), disk_health.Reason("sectors", 0, (4, 0, 0)))
        self.assertIn(_("disk.health.watch.hint"), text)


class TestNothingToJudge(unittest.TestCase):
    def test_without_the_log_it_is_locked_or_no_data(self):
        self.assertEqual(disk_health.verdict(DiskHealth(), locked=True).level, disk_health.LOCKED)
        self.assertEqual(disk_health.verdict(DiskHealth()).level, disk_health.NO_DATA)
        self.assertEqual(disk_health.verdict(None).level, disk_health.NO_DATA)


class TestTheWarningsAgree(unittest.TestCase):
    def test_render_s_warnings_come_from_the_verdict(self):
        from silux import render

        for health in (nvme(critical_warning=1), nvme(critical_warning=2), nvme(media_errors=1)):
            verdict = disk_health.verdict(health)
            levels = [level for level, _text in render.disk_warnings(health)]
            expected = ["crítico" if verdict.level == disk_health.BACKUP else "alto"]
            with self.subTest(health=health.critical_warning):
                self.assertEqual(levels, expected)


if __name__ == "__main__":
    unittest.main()


class TestOnScreen(unittest.TestCase):
    """Each drive's card shows its level and why, in its colour: here the
    health of three drives as the helper reads it."""

    def test_each_card_says_its_level(self):
        import dataclasses

        from silux import render
        from silux.i18n import _
        from tests import geometry, pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-9600x")
        # Bit 0 with the spare below its threshold, as a drive sets it.
        healths = {"nvme0n1": nvme(critical_warning=1, spare_percent=5),
                   "nvme1n1": nvme(media_errors=2),
                   "sda": DiskHealth(power_on_hours=3148, reallocated_sectors=0,
                                     attributes=((5, 100, 0),))}
        read = dataclasses.replace(snapshot, disks=tuple(
            dataclasses.replace(d, health=healths[d.name]) for d in snapshot.disks))
        with pantalla.Ventana(read) as window:
            window.select_section("Almacenamiento")
            geometry.settle(app)
            page = window.storage_page
            palette = page._p
            for name, level, colour in (("nvme0n1", disk_health.BACKUP, palette.crit),
                                        ("nvme1n1", disk_health.WATCH, palette.warn),
                                        ("sda", disk_health.FINE, palette.ok)):
                label, why = page._cards[name].level, page._cards[name].why
                with self.subTest(disk=name):
                    self.assertTrue(label.isVisibleTo(page))
                    self.assertEqual(label.text(), f"● {render.disk_health_level(level)}")
                    self.assertIn(colour, label.styleSheet())
                    self.assertTrue(why.text())
            self.assertEqual(page._cards["sda"].why.text(), _("disk.health.fine.text"))
            self.assertIn(_("disk.health.watch.hint"), page._cards["nvme1n1"].why.text())


class TestSaidOnce(unittest.TestCase):
    """Why a drive needs attention is said once, in its card. Above the
    tables, one line that names each drive by its device too: the two
    KINGSTON SNV3S500G of this dump read alike by their model alone. It took
    two lines, its title and a line per drive; now one, and the drives'
    whole names under «More information»."""

    def _notice(self, healths):
        """The summary's line, whether it fits in one line, and what it
        unfolds; with the page's text and the dump's drives."""
        import dataclasses

        from tests import geometry, pantalla, qt
        from tests.test_equipos import EQUIPOS, shared_snapshot

        app = qt.app()
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-9600x")
        read = dataclasses.replace(snapshot, disks=tuple(
            dataclasses.replace(d, health=healths.get(d.name, d.health)) for d in snapshot.disks))
        with pantalla.Ventana(read) as window:
            window.select_section("Almacenamiento")
            geometry.settle(app)
            page = window.storage_page
            host = page._avisos_host
            self.assertEqual(host.count(), 1)
            notice = host.itemAt(0).widget()
            line = notice.line
            one_line = line.height() < 2 * line.fontMetrics().lineSpacing()
            unfolded = [w.text() for w in notice._folded]
            return (line.text(), one_line, unfolded, " ".join(pantalla.textos_de(page)),
                    {d.name: d for d in read.disks})

    def test_two_drives_in_one_line_and_the_reasons_in_the_cards(self):
        from silux import render

        healths = {"nvme0n1": nvme(critical_warning=1, spare_percent=5),
                   "nvme1n1": nvme(media_errors=2)}
        line, one_line, unfolded, page, disks = self._notice(healths)
        level = {name: disk_health.verdict(healths[name]).level for name in healths}
        self.assertEqual(line, _("storage.health.attention").format(
            n=2, disks=" · ".join(f"{name} ({render.disk_health_level(level[name]).lower()})"
                                  for name in ("nvme0n1", "nvme1n1"))))
        self.assertTrue(one_line)
        # Unfolded: each drive by its whole name, and where the why is.
        self.assertEqual(unfolded, ["\n".join(
            [f"{render.disk_label(disks[name])}: {render.disk_health_level(level[name])}"
             for name in ("nvme0n1", "nvme1n1")] + [_("storage.health.attention.more")])])
        for name in healths:
            with self.subTest(disk=name):
                reason = render.disk_health_text(disk_health.verdict(healths[name]))
                self.assertNotIn(reason.split(".")[0], line + " ".join(unfolded))
                self.assertIn(render.disk_label(disks[name]), page)

    def test_one_drive_by_its_whole_name(self):
        from silux import render

        healths = {"nvme1n1": nvme(media_errors=2)}
        line, one_line, unfolded, _page, disks = self._notice(healths)
        self.assertEqual(line, _("storage.health.attention.one").format(
            disks=f"{render.disk_label(disks['nvme1n1'])} "
                  f"({render.disk_health_level(disk_health.WATCH).lower()})"))
        self.assertTrue(one_line)
        self.assertEqual(unfolded, [_("storage.health.attention.more")])
