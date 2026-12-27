"""A board that a device tree describes has nothing that only the administrator
reads: no page offers to read it with permissions, nor says it would help.

A Raspberry Pi 3 B+'s memory test did (December 2026): it asked for the
password, installed the helper, and went on saying the same. The machines are
made up (`tests/made_up_arm.py`).
"""

import dataclasses
import unittest

from silux import memtest
from silux.i18n import _
from tests import made_up_arm as made_up
from tests import pantalla
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_memtest import recorded

OFFERS = ("perm.read.button", "perm.replace.button", "perm.notice.explain")


def _with_a_helper_to_ask(snapshot):
    """Wherever the suite runs, with pkexec and nobody root."""
    return dataclasses.replace(snapshot, privileged=dataclasses.replace(
        snapshot.privileged, supported=True, already_root=False))


def _offers(page) -> list[str]:
    """The ways to give permissions a page shows, and its padlocks."""
    from PySide6.QtWidgets import QAbstractButton

    from silux.ui.widgets import LockMark

    words = {_(key) for key in OFFERS}
    return ([b.text() for b in page.findChildren(QAbstractButton)
             if b.text() in words and b.isVisibleTo(page)]
            + ["a padlock" for lock in page.findChildren(LockMark) if lock.isVisibleTo(page)])


class TestNothingIsOffered(unittest.TestCase):

    def setUp(self):
        memtest.clear_history()
        self.addCleanup(memtest.clear_history)

    def _offered(self, snapshot) -> tuple[dict[str, list[str]], str]:
        """What each page offers, with a memory test done; and that test's."""
        with pantalla.Ventana(_with_a_helper_to_ask(snapshot)) as window:
            tab = window.benchmarks_page.memory_tab
            tab.show_result(recorded())
            offered = {key: _offers(page) for key, page in pantalla.recorrer(window)}
            offered["the memory test"] = _offers(tab)
            return offered, tab.share.text()

    def test_on_no_page_of_a_board(self):
        for name, files in (("Raspberry Pi 3 B+", made_up.raspberry_pi()),
                            ("Le Potato", made_up.le_potato())):
            with self.subTest(name):
                offered, share = self._offered(made_up.snapshot(files))
                self.assertGreater(len(offered), 10)
                self.assertEqual({key: found for key, found in offered.items() if found}, {})
                self.assertEqual(share, _("memtest.share.nochannels"))

    def test_a_pc_s_memory_test_offers_what_it_offered(self):
        for dump in ("5800x3d", "i5-10400"):
            with self.subTest(dump):
                offered, share = self._offered(shared_snapshot(EQUIPOS / dump))
                self.assertEqual(offered["the memory test"], [_("perm.read.button"), "a padlock"])
                self.assertEqual(share, _("memtest.share.locked"))


if __name__ == "__main__":
    unittest.main()
