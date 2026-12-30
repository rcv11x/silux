"""A DDR5 module's XMP and EXPO profiles, read from its SPD.

The figures of six kits, each against what its part number promises, and
what isn't shown: a block whose checksum is wrong, a profile not marked as
on, figures that can't be, the third XMP (its place is EXPO's) and the
user's own. And what is said with them: what the module is rated for, and
advice, never a warning, when the BIOS set less.
"""

import dataclasses
import json
import os
import pathlib
import unittest

from silux import cli, render, report, spd
from silux.i18n import _
from silux.model import MemoryModule
from tests import qt
from tests.test_equipos import shared_snapshot

try:
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:                                    # pragma: no cover
    QApplication = None

DUMPS = pathlib.Path(__file__).parent / "fixtures" / "equipos"

# (dump, part number): each profile's speed, timings with tRC, and voltage.
KITS = {
    ("ryzen5-9600x", "KF560C30-32"): [(6000, "30-36-36-80", 116, 1.40),
                                      (5600, "40-40-40-80", 120, 1.25)],
    ("ryzen7-9850x3d", "CMK64GX5M2B6000Z30"): [(6000, "30-36-36-76", 112, 1.40)],
    ("ryzen9-7900", "CMK64GX5M2B5200Z40"): [(5200, "40-40-40-77", 117, 1.25)],
    ("ryzen9-7950x", "KF560C36-16"): [(6000, "36-38-38-80", 118, 1.35),
                                      (5600, "36-38-38-80", 118, 1.25)],
    ("ryzen9-9950x3d", "KF560C30-16"): [(6000, "30-36-36-80", 116, 1.40),
                                        (5600, "40-40-40-80", 120, 1.25)],
    ("ryzen9-9950x3d-rtx5090", "F5-6000J3038F16G"): [(6000, "30-38-38-96", 134, 1.35)],
}
XMP1, XMP2, XMP3 = 704, 768, 832
EXPO, EXPO1 = 832, 842


def _eeprom(dump: str) -> bytes:
    """The first DDR5 SPD of a dump, whole."""
    # A dump keeps sysfs's links, which go round in circles.
    for root, _folders, files in os.walk(DUMPS / dump, followlinks=False):
        if "eeprom" in files:
            data = pathlib.Path(root, "eeprom").read_bytes()
            if len(data) == spd.DDR5_SIZE and data[2] == 0x12:
                return data
    raise AssertionError(f"no DDR5 SPD in {dump}")


def _with(data: bytes, changes: dict[int, bytes], block: tuple[int, int]) -> bytes:
    """The SPD with other bytes, and the checksum of their block redone."""
    new = bytearray(data)
    for offset, value in changes.items():
        new[offset:offset + len(value)] = value
    start, length = block
    end = start + length - 2
    new[end:end + 2] = spd.crc16(bytes(new[start:end])).to_bytes(2, "little")
    return bytes(new)


def _names(data: bytes) -> list[str]:
    return [p.name for p in spd.decode(data).profiles]


class TestTheFiguresOfRealKits(unittest.TestCase):

    def test_each_kit_gives_what_its_part_number_says(self):
        for (dump, part), expected in KITS.items():
            with self.subTest(dump=dump):
                info = spd.decode(_eeprom(dump))
                self.assertEqual(info.part_number, part)
                for kind in ("XMP", "EXPO"):
                    self.assertEqual(
                        [(p.speed_mts, p.summary, p.trc, p.voltage_v)
                         for p in info.profiles if p.name.startswith(kind)], expected)
                self.assertEqual(info.rated_mts, expected[0][0])
                self.assertEqual(info.jedec.speed_mts, 4800)

    def test_a_module_without_profiles_has_none(self):
        info = spd.decode(_eeprom("ryzen7-8745hs"))
        self.assertEqual((info.profiles, info.fast_profiles, info.rated_mts), ((), (), 5600))


class TestWhatIsNotShown(unittest.TestCase):

    def setUp(self):
        self.data = _eeprom("ryzen9-9950x3d")

    def test_a_block_with_a_wrong_checksum(self):
        for offset, left in ((XMP1 + 13, ["XMP 2", "EXPO 1", "EXPO 2"]),
                             (EXPO1 + 6, ["XMP 1", "XMP 2"]), (641, ["EXPO 1", "EXPO 2"])):
            with self.subTest(offset=offset):
                broken = bytearray(self.data)
                broken[offset] ^= 1
                self.assertEqual(_names(bytes(broken)), left)

    def test_that_they_are_there_is_still_said(self):
        broken = bytearray(self.data)
        for offset in (XMP1 + 13, XMP2 + 13, EXPO1 + 6):
            broken[offset] ^= 1
        info = spd.decode(bytes(broken))
        self.assertEqual((info.profiles, info.rated_mts), ((), 4800))
        self.assertEqual(info.overclock_profiles, ("XMP 3.0", "EXPO"))

    def test_a_profile_not_marked_as_on(self):
        xmp = _with(self.data, {643: bytes([self.data[643] & ~2])}, (640, 64))
        self.assertEqual(_names(xmp), ["XMP 1", "EXPO 1", "EXPO 2"])
        expo = _with(self.data, {EXPO + 5: bytes([self.data[EXPO + 5] & 0x0F])}, (EXPO, 128))
        self.assertEqual(_names(expo), ["XMP 1", "XMP 2", "EXPO 1"])

    def test_figures_that_cannot_be(self):
        for what, offset, value in (("no cycle", 5, 0), ("too fast", 5, 150),
                                    ("under JEDEC's speed", 5, 454), ("no tAA", 13, 0),
                                    ("an odd CL", 13, 31 * 333), ("tRAS under tRCD", 19, 9000)):
            with self.subTest(what=what):
                data = _with(self.data, {XMP1 + offset: value.to_bytes(2, "little")}, (XMP1, 64))
                self.assertNotIn("XMP 1", _names(data))
        for volts in (0, 0x2D):                    # 0 V and 1.65 V
            data = _with(self.data, {XMP1 + 1: bytes([volts])}, (XMP1, 64))
            self.assertNotIn("XMP 1", _names(data))

    def test_an_odd_trc_leaves_out_only_the_trc(self):
        """A maker may set a tRC that isn't tRAS and tRP together: it's
        shown, and one that can't be is a dash, never the whole profile."""
        for trc, expected in ((120 * 333, 120), (60 * 333, None), (0, None), (0xFFFF, None)):
            with self.subTest(trc=trc):
                data = _with(self.data, {XMP1 + 21: trc.to_bytes(2, "little")}, (XMP1, 64))
                first = spd.decode(data).profiles[0]
                self.assertEqual((first.name, first.summary, first.trc),
                                 ("XMP 1", "30-36-36-80", expected))

    def test_the_third_xmp_and_the_users(self):
        """Without EXPO, a third XMP and the user's two are left out."""
        third = self.data[XMP1:XMP1 + 64]
        data = bytearray(self.data)
        for start in (XMP3, 896, 960):
            data[start:start + 64] = third
        data = _with(bytes(data), {643: b"\x07"}, (640, 64))
        self.assertEqual(_names(data), ["XMP 1", "XMP 2"])

    def test_only_the_first_page(self):
        info = spd.decode(self.data[:256])
        self.assertEqual((info.profiles, info.overclock_profiles), ((), ()))


class TestHowTheyAreShown(unittest.TestCase):

    def test_the_same_figures_are_one_row(self):
        info = spd.decode(_eeprom("ryzen9-9950x3d"))
        self.assertEqual([names for names, _timing in render.spd_timings(info)],
                         [["JEDEC"], ["XMP 1", "EXPO 1"], ["XMP 2", "EXPO 2"]])

    def test_different_figures_are_two(self):
        """No kit seen has them so: this one is made by hand."""
        data = _eeprom("ryzen9-9950x3d")
        data = _with(data, {EXPO1 + 6: (36 * 333).to_bytes(2, "little")}, (EXPO, 128))
        info = spd.decode(data)
        self.assertEqual([(names, timing.summary) for names, timing in render.spd_timings(info)][1:],
                         [(["XMP 1"], "30-36-36-80"), (["XMP 2", "EXPO 2"], "40-40-40-80"),
                          (["EXPO 1"], "36-36-36-80")])
        self.assertEqual(render.fast_profile_kinds([info]), f'XMP {_("list.or")} EXPO')

    def test_what_it_is_rated_for(self):
        module = MemoryModule(populated=True, spd=spd.decode(_eeprom("ryzen9-7900")))
        kinds = _("memory.rated.with").format(kinds=f'XMP {_("list.or")} EXPO')
        self.assertEqual(render.memory_rated(module),
                         f'5200 MT/s {kinds} · {_("memory.rated.stock").format(mts=4800)}')


class TestTheAdvice(unittest.TestCase):

    def setUp(self):
        self.fast = spd.decode(_eeprom("ryzen9-9950x3d"))
        self.plain = spd.decode(_eeprom("ryzen7-8745hs"))

    @staticmethod
    def _modules(*infos, running=4800):
        return [MemoryModule(populated=True, type="DDR5", speed_mts=4800,
                             configured_mts=running, spd=info) for info in infos]

    def test_running_under_the_profile(self):
        modules = self._modules(self.fast, self.fast)
        kinds = f'XMP {_("list.or")} EXPO'
        self.assertEqual(render.memory_speed_warning(modules), _("mem.profile.advice").format(
            rated=6000, kinds=kinds, current=4800))
        self.assertEqual({render.memory_module_verdict(m) for m in modules}, {"profile"})

    def test_nothing_at_the_profiles_speed_however_it_is_rounded(self):
        for running in (6000, 5999, 5988, 6400):
            with self.subTest(running=running):
                modules = self._modules(self.fast, self.fast, running=running)
                self.assertIsNone(render.memory_speed_warning(modules))
                self.assertIsNone(render.memory_module_verdict(modules[0]))

    def test_nothing_without_the_real_speed(self):
        self.assertIsNone(render.memory_speed_warning(
            self._modules(self.fast, self.fast, running=None)))
        half = self._modules(self.fast) + self._modules(self.fast, running=None)
        self.assertIsNone(render.memory_speed_warning(half))

    def test_nothing_unless_every_module_has_one(self):
        unread = self._modules(self.fast, None)
        self.assertIsNone(render.memory_speed_warning(unread))
        mixed = self._modules(self.fast, self.plain, running=5600)
        self.assertNotIn("6000 MT/s con", render.memory_speed_warning(mixed) or "")
        self.assertIsNone(render.fast_profile_kinds([self.fast, self.plain]))

    def test_only_the_kinds_all_of_them_have(self):
        only_xmp = dataclasses.replace(self.fast, profiles=tuple(
            p for p in self.fast.profiles if p.name.startswith("XMP")))
        self.assertEqual(render.fast_profile_kinds([self.fast, only_xmp]), "XMP")


class TestWhereTheyAreSaid(unittest.TestCase):
    """In the window, the terminal, the JSON and the report."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = shared_snapshot(DUMPS / "ryzen9-9950x3d")
        # As with permissions: the firmware's table and each module's SPD.
        cls.with_table = dataclasses.replace(cls.snapshot, modules=tuple(
            MemoryModule(populated=True, locator=f"DIMM {n}", type="DDR5", size_bytes=16 << 30,
                         speed_mts=4800, configured_mts=4800, spd=info)
            for n, info in enumerate(cls.snapshot.spd)))
        cls.kinds = f'XMP {_("list.or")} EXPO'
        cls.both = f'XMP 1 {_("list.and")} EXPO 1'

    def _page(self, snapshot):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.memory import MemoryPage

        theme.set_density("normal", "normal")
        page = MemoryPage(theme.palette_for(qt.app(), "dark"), Preferences().normalized())
        self.addCleanup(qt.close_and_delete, page)
        page.apply(snapshot)
        page.apply(snapshot)
        return page

    @unittest.skipIf(QApplication is None, "without PySide6")
    def test_the_window(self):
        page = self._page(self.with_table)
        self.assertEqual(page.avisos.text(), _("mem.profile.advice").format(
            rated=6000, kinds=self.kinds, current=4800))
        said = [label.text() for label in page.findChildren(QLabel)]
        self.assertFalse([text for text in said if "⚠" in text])
        self.assertNotIn(_("memory.chip.underclocked"), said)

    def test_the_terminal(self):
        style = cli.Style(enabled=False)
        for snapshot in (self.with_table, self.snapshot):
            text = cli.dump(snapshot, style)
            self.assertIn("6000 MT/s · 30-36-36-80 · 1.40 V", text)
            self.assertIn(self.both, text)

    def test_the_json(self):
        data = json.loads(cli.json_line(self.snapshot))
        self.assertEqual([(p["name"], p["speed_mts"], p["cl"], p["voltage_v"])
                          for p in data["spd"][0]["profiles"]],
                         [("XMP 1", 6000, 30, 1.4), ("XMP 2", 5600, 40, 1.25),
                          ("EXPO 1", 6000, 30, 1.4), ("EXPO 2", 5600, 40, 1.25)])

    def test_the_report(self):
        self.assertIn("XMP 1/EXPO 1: 6000 MT/s 30-36-36-80 1.40 V", report.build(self.snapshot))


if __name__ == "__main__":
    unittest.main()
