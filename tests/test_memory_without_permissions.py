"""What is said to be missing of the memory when no permissions are given.

The modules' own SPD chips read without them on most machines: maker, part
number, size, type and timings were on the page, and the notice still said
that «the memory modules are in the SMBIOS table». Home had the type too,
and showed only the size.
"""

import dataclasses
import unittest

from silux.i18n import _
from silux.model import Need
from silux.ui.pages import home
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados


def _asked(snapshot):
    return [n for n in snapshot.notes if n.path == "modules" and n.need is Need.ROOT]


class TestWithoutPermissions(unittest.TestCase):

    def test_only_what_the_table_adds_is_asked_for(self):
        [note] = _asked(shared_snapshot(EQUIPOS / "ryzen7-8745hs"))
        self.assertEqual((note.key, note.what, note.message),
                         ("prov.mem.slots", _("what.memory.slots"), _("prov.mem.slots")))
        self.assertIn("DDR5", screens.section("ryzen7-8745hs", "Inicio"))

    def test_every_dump_asks_for_what_it_lacks(self):
        """The slots only where every module's chip was read whole: one may
        have no part number written (`ryzen7-5700x`), and the firmware takes
        it from there."""
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            whole = (snapshot.spd_accounts_for_all_memory and bool(snapshot.spd)
                     and all(i.capacity_bytes and not i.partial for i in snapshot.spd))
            for note in _asked(snapshot):
                with self.subTest(dump=folder.name):
                    self.assertEqual(note.key, "prov.mem.slots" if whole else "prov.mem.smbios")

    def test_a_module_still_to_be_known_is_asked_for(self):
        """Half the memory soldered, another module whose chip wasn't read,
        and a DDR5 with only its first page: not only the slot is missing."""
        for dump in ("i5-1135g7", "ryzen9-7900", "core-ultra5-245k"):
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                self.assertTrue(any(info.decoded for info in snapshot.spd))
                [note] = _asked(snapshot)
                self.assertEqual((note.key, note.what),
                                 ("prov.mem.smbios", _("what.memory.modules")))

    def test_one_that_was_refused_or_failed_still_says_so(self):
        """Another notice, with a key of its own, isn't replaced."""
        from silux.providers.base import Draft
        from silux.providers.spd_modules import SpdModules

        draft = Draft()
        draft.note("modules", Need.ROOT, _("prov.mem.denied"), _("prov.mem.denied.hint"),
                   _("what.memory.modules"))
        readings = list(shared_snapshot(EQUIPOS / "ryzen7-8745hs").spd)
        SpdModules._only_the_slots_are_missing(draft, readings)
        self.assertEqual(draft.notes[0].message, _("prov.mem.denied"))


class TestTheTypeOnHome(unittest.TestCase):

    def setUp(self):
        self.snapshot = shared_snapshot(EQUIPOS / "ryzen7-8745hs")

    def test_from_the_chips_and_with_no_speed(self):
        # 5600 is what they are rated for; what they run at isn't known.
        self.assertEqual(home._tipo_de_memoria(self.snapshot), "DDR5")

    def test_nothing_where_the_chips_disagree_or_none_is_read(self):
        first, second = self.snapshot.spd
        other = dataclasses.replace(second, dram_type="DDR4")
        for spd in ((), (first, other)):
            with self.subTest(spd=len(spd)):
                self.assertIsNone(home._tipo_de_memoria(
                    dataclasses.replace(self.snapshot, spd=spd)))


if __name__ == "__main__":
    unittest.main()
