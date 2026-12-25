"""A network card asleep is said to be asleep, and isn't woken to ask it.

Its PCIe link and its maximum are the driver's to answer, and asking resumes
the card. Motherboard said «en la placa», as of what has no link, and Network
left out the maximum without a word.
"""

import dataclasses
import unittest
from unittest import mock

from PySide6.QtWidgets import QWidget

from silux import cli, ethtool, render, volcado
from silux.i18n import _
from silux.providers.base import Draft
from silux.providers.network import NetworkInterfaces
from silux.settings import Preferences
from silux.ui import full_report, theme
from silux.ui.pages.board import BoardPage
from silux.ui.pages.network import NetworkPage
from tests import qt, screens
from tests.pantalla import textos_de
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

# Behind a port, with a link of its own; and in the chipset, with none.
IN_A_SLOT = (("ryzen7-5800x", "enp5s0"), ("celeron-n4000", None))
IN_THE_CHIPSET = ("i5-8350u", "enp0s31f6")


def card(snapshot, name=None):
    return next(i for i in snapshot.network
                if (i.name == name if name else i.kind == "ethernet" and i.pci_slot))


def device(snapshot, slot):
    return next(d for d in snapshot.pci_devices if d.slot == slot)


class TestWhatIsRead(unittest.TestCase):
    def test_asleep_by_its_runtime_status(self):
        for dump, name in (*IN_A_SLOT, IN_THE_CHIPSET):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                found = card(snapshot, name)
                self.assertTrue(found.asleep)
                self.assertIsNone(found.card_max_mbps)
                # Only what has a link to ask for sleeps on Motherboard.
                self.assertEqual(device(snapshot, found.pci_slot).asleep,
                                 (dump, name) != IN_THE_CHIPSET)

    def test_awake_nothing_is_said(self):
        # An Ethernet with no cable and awake: its maximum is there.
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-2500u")
        found = card(snapshot)
        self.assertEqual((found.asleep, found.card_max_mbps), (False, 1000))
        self.assertFalse(device(snapshot, found.pci_slot).asleep)
        for snapshot in (snapshot, shared_snapshot(EQUIPOS / "ryzen7-5800x")):
            self.assertFalse([i.name for i in snapshot.network
                              if i.asleep and i.kind != "ethernet"])

    def test_it_is_never_asked(self):
        """Neither its maximum by ioctl nor its link by sysfs."""
        read = []
        real = volcado.sysroot.recorded

        def recorded(space, key, function, *args, **kwargs):
            if space == "ethtool":
                read.append(key)
            return real(space, key, function, *args, **kwargs)

        with mock.patch.object(volcado.sysroot, "recorded", recorded), \
                mock.patch.object(ethtool, "card_maximum",
                                  side_effect=AssertionError("asked")):
            foto(EQUIPOS / "ryzen7-5800x")
        self.assertNotIn("enp5s0", read)


    def test_one_that_was_asked_awake_and_didnt_say_isnt_put_down_to_sleep(self):
        """An SFP card, or a driver that doesn't answer: its maximum isn't
        known, asleep or awake, and sleeping isn't why."""
        with volcado.mounted(EQUIPOS / "ryzen7-5800x") as root:
            status = next(root.glob("sys/devices/pci0000:00/**/0000:05:00.0/power/runtime_status"))
            provider = NetworkInterfaces()
            with mock.patch.object(ethtool, "card_maximum", return_value=None):
                for state, asleep in (("suspended", True), ("active", False),
                                      ("suspended", False)):
                    with self.subTest(state=state, asleep=asleep):
                        status.write_text(state + "\n")
                        provider._tried.clear()
                        draft = Draft()
                        provider.collect(draft)
                        found = next(i for i in draft.network if i.name == "enp5s0")
                        self.assertIsNone(found.card_max_mbps)
                        self.assertEqual(found.asleep, asleep)


class TestWhereItIsSaid(unittest.TestCase):
    def page(self, kind, snapshot):
        page = kind(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        page.apply(snapshot)
        return page

    def test_on_motherboard(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        rows = [[cell.full_text() for cell in row]
                for row in self.page(BoardPage, snapshot).pci._cells]
        [ethernet] = [row for row in rows if row[0] == _("board.pci.kind.ethernet")]
        self.assertEqual(ethernet[2:4], [_("board.pci.asleep"), ""])
        # The one in the chipset has no link to wait for.
        chipset = self.page(BoardPage, shared_snapshot(EQUIPOS / IN_THE_CHIPSET[0]))
        [ethernet] = [[cell.full_text() for cell in row] for row in chipset.pci._cells
                      if row[0].full_text() == _("board.pci.kind.ethernet")]
        self.assertEqual(ethernet[2], _("board.pci.onboard"))

    def test_on_network_in_the_report_and_in_the_terminal(self):
        why = _("net.na.cardmax.asleep")
        for dump, _name in (*IN_A_SLOT, IN_THE_CHIPSET):
            with self.subTest(dump=dump):
                self.assertIn(f"- {_('net.field.cardmax')}: {_('board.pci.asleep')} ({why})",
                              screens.section(dump, _("nav.network")))
                shown = self.page(NetworkPage, shared_snapshot(EQUIPOS / dump))
                self.assertIn(_("board.pci.asleep"), textos_de(shown))
                self.assertIn(f"{_('board.pci.asleep')}\n\n{why}",
                              [w.toolTip() for w in shown.findChildren(QWidget)])
                text = " ".join(cli.dump(shared_snapshot(EQUIPOS / dump), cli.Style(False),
                                         only=["network"]).split())
                self.assertIn(f"{_('net.field.cardmax')} {_('board.pci.asleep')}", text)

    def test_awake_it_goes(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen7-5800x")
        page = self.page(NetworkPage, snapshot)
        awake = dataclasses.replace(snapshot, network=tuple(
            dataclasses.replace(i, asleep=False, card_max_mbps=1000)
            if i.name == "enp5s0" else i for i in snapshot.network))
        page.apply(awake)
        self.assertIn(render.network_speed(1000), textos_de(page))
        self.assertNotIn(_("board.pci.asleep"), textos_de(page))
        self.assertNotIn(_("board.pci.asleep"), full_report.page_text(page))


if __name__ == "__main__":
    unittest.main()
