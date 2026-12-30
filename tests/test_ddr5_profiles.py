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

from silux import cli, db, render, report, spd
from silux.i18n import _
from silux.model import MemoryModule
from tests import qt
from tests.test_equipos import shared_snapshot

try:
    from PySide6.QtCore import Qt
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
                                    ("a CL of 90", 13, 90 * 333), ("tRAS under tRCD", 19, 9000)):
            with self.subTest(what=what):
                data = _with(self.data, {XMP1 + offset: value.to_bytes(2, "little")}, (XMP1, 64))
                self.assertNotIn("XMP 1", _names(data))
        for volts in (0, 0x2D):                    # 0 V and 1.65 V
            data = _with(self.data, {XMP1 + 1: bytes([volts])}, (XMP1, 64))
            self.assertNotIn("XMP 1", _names(data))

    def test_whole_picoseconds_dont_change_the_figures(self):
        """The cycle is written cut or rounded, and the times from the whole
        one or the exact one: each speed and CL comes out as sold."""
        for speed, cl in ((4800, 40), (5200, 40), (5600, 28), (6000, 26), (6400, 32), (6600, 34),
                          (6800, 34), (7200, 34), (7600, 36), (7800, 38), (8000, 38), (8200, 38),
                          (8200, 40), (8266, 40), (8400, 40), (8800, 42), (9400, 44), (9600, 46)):
            exact = 2_000_000 / speed
            # tRAS and tRC, 32 and 48 ns: more cycles the faster it is.
            active, whole = round(32_000 / exact), round(48_000 / exact)
            for cycle in {int(exact), round(exact)}:
                for times in (cycle, exact):
                    changes = {XMP1 + 5: cycle.to_bytes(2, "little")}
                    for offset, count in ((13, cl), (15, 48), (17, 48), (19, active), (21, whole)):
                        changes[XMP1 + offset] = round(count * times).to_bytes(2, "little")
                    with self.subTest(speed=speed, cl=cl, cycle=cycle, times=times):
                        first = spd.decode(_with(self.data, changes, (XMP1, 64))).profiles[0]
                        self.assertEqual((first.name, first.speed_mts, first.summary, first.trc),
                                         ("XMP 1", speed, f"{cl}-48-48-{active}", whole))

    def test_a_time_between_two_latencies_takes_the_next(self):
        """JEDEC's 16 ns at 5600 MT/s are 44.8 cycles: CL 46, the next even."""
        for cycle, cl in ((357, 46), (416, 40), (312, 52)):
            data = _with(self.data, {XMP1 + 5: cycle.to_bytes(2, "little"),
                                     XMP1 + 13: (16000).to_bytes(2, "little")}, (XMP1, 64))
            self.assertEqual(spd.decode(data).profiles[0].cl, cl)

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

    def test_jedecs_are_never_joined_with_a_profile(self):
        """A DDR4's XMP that repeats them: said in the terminal too."""
        info = shared_snapshot(DUMPS / "i7-6700k").spd[0]
        self.assertEqual([names for names, _timing in render.spd_timings(info)],
                         [["JEDEC"], ["XMP 1"]])
        self.assertEqual([name for name, _figures in render.spd_profile_lines(info)], ["XMP 1"])

    @staticmethod
    def _names(*infos) -> list[str]:
        return [row.cells[0] for row in render.timing_rows(
            [MemoryModule(populated=True, spd=info) for info in infos])]

    def test_modules_alike_share_their_rows(self):
        kit, other = spd.decode(_eeprom("ryzen9-7900")), spd.decode(_eeprom("ryzen7-9850x3d"))
        to = _("memory.modules.run")
        both = f'XMP 1 {_("list.and")} EXPO 1'
        for infos, whose in (
                ([kit], [[1]]), ([kit] * 2, [[1, 2]]), ([kit] * 4, [[1, 2, 3, 4]]),
                ([kit, other, kit, kit], [[1, 3, 4], [2]]),
                # One not read: 1 to 4 would say its profiles too.
                ([kit, None, kit, kit], [[1, 3, 4]]), ([None], [])):
            with self.subTest(whose=whose):
                self.assertEqual(self._names(*infos), [
                    f"{render.modules_named(numbers)} · {name}"
                    for numbers in whose for name in ("JEDEC", both)])
        many = _("memory.modules.n").format
        self.assertEqual(render.modules_named([1, 2, 3, 4]), many(n=to.format(first=1, last=4)))
        self.assertEqual(render.modules_named([1, 2]), many(n=f'1 {_("list.and")} 2'))
        self.assertEqual(render.modules_named([1, 2, 3, 7]),
                         many(n=f'{to.format(first=1, last=3)} {_("list.and")} 7'))

    def test_one_that_differs_in_a_single_profile_goes_apart(self):
        """Its JEDEC too, though it's the same: a module's rows go together."""
        data = _eeprom("ryzen9-9950x3d")
        kit = spd.decode(data)
        other = spd.decode(_with(data, {XMP2 + 1: b"\x26"}, (XMP2, 64)))     # 1.30 V
        self.assertEqual([len(render.spd_timings(i)) for i in (kit, other)], [3, 4])
        names = self._names(kit, kit, kit, other)
        self.assertEqual([n.split(" · ")[0] for n in names],
                         [render.modules_named([1, 2, 3])] * 3 + [render.modules_named([4])] * 4)

    def test_the_tooltip_says_each_modules_chip(self):
        info = spd.decode(_eeprom("ryzen9-7900"))
        first, second = (dataclasses.replace(info, address=a) for a in ("0-0050", "0-0052"))
        modules = [MemoryModule(populated=True, spd=i) for i in (first, second)]
        row, *_rest = render.timing_rows(modules)
        one, two = (render.modules_named([n]) for n in (1, 2))
        self.assertEqual(row.tooltip, f"{row.cells[0]}\n{one}: CMK64GX5M2B5200Z40 · 0-0050\n"
                                      f"{two}: CMK64GX5M2B5200Z40 · 0-0052")

    def test_the_short_name_where_the_whole_doesnt_fit(self):
        kit, other = spd.decode(_eeprom("ryzen9-7900")), spd.decode(_eeprom("ryzen7-9850x3d"))
        both = f'XMP 1 {_("list.and")} EXPO 1'

        def shorter(*infos):
            return [row.shorter for row in render.timing_rows(
                [MemoryModule(populated=True, spd=info) for info in infos])]

        self.assertEqual(shorter(kit, kit), ["JEDEC", both])
        self.assertEqual(shorter(kit, kit, kit, other),
                         ["1–3: JEDEC", f"1–3: {both}", "4: JEDEC", f"4: {both}"])
        # One not read: they aren't everyone's.
        self.assertEqual(shorter(kit, None, kit), ["1, 3: JEDEC", f"1, 3: {both}"])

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
        for count, key in ((1, "mem.profile.advice.one"), (2, "mem.profile.advice"),
                           (4, "mem.profile.advice")):
            modules = self._modules(*[self.fast] * count)
            with self.subTest(count=count):
                self.assertEqual(render.memory_profile_advice(modules)[0],
                                 _(key).format(rated=6000, kinds=kinds, current=4800))
                # And it's nothing wrong, not in the JSON either.
                self.assertIsNone(render.memory_speed_warning(modules))
                self.assertEqual({render.memory_module_verdict(m) for m in modules}, {"profile"})
                self.assertFalse(any(m.underclocked for m in modules))

    def _says_nothing(self, modules):
        self.assertIsNone(render.memory_profile_advice(modules))
        self.assertIsNone(render.memory_speed_warning(modules))

    def test_nothing_past_the_stock_speed(self):
        """On its profile however it's rounded, on the second one, or by hand."""
        for running in (6000, 5999, 5988, 6400, 5600, 5200):
            with self.subTest(running=running):
                modules = self._modules(self.fast, self.fast, running=running)
                self._says_nothing(modules)
                self.assertIsNone(render.memory_module_verdict(modules[0]))

    def test_nothing_without_the_real_speed(self):
        self._says_nothing(self._modules(self.fast, self.fast, running=None))
        self._says_nothing(self._modules(self.fast) + self._modules(self.fast, running=None))

    def test_nothing_unless_every_module_has_one_at_that_speed(self):
        self._says_nothing(self._modules(self.fast, None))
        # One does 5600 without a profile and the other needs its own: at
        # 4800 it said «slower than they can, your modules do 5600».
        for running in (4800, 5600):
            self._says_nothing(self._modules(self.fast, self.plain, running=running))
        # 6000 and 5600 the one, 5200 the other: no speed both have.
        slower = spd.decode(_eeprom("ryzen9-7900"))
        self._says_nothing(self._modules(self.fast, slower))

    def test_one_that_does_more_without_a_profile_is_no_warning(self):
        """All on one clock: it's the set's stock speed that counts, not each
        module's. A 5600 one beside a kit that does 4800 without its profile
        had «below its speed», with nothing that said why."""
        higher = dataclasses.replace(self.fast, jedec=dataclasses.replace(
            self.fast.jedec, speed_mts=5600))
        # The firmware's figure for one not read may be the profile's.
        listed = self._modules(self.fast, None)
        listed = [dataclasses.replace(m, speed_mts=6000) for m in listed]
        for what, modules, advised in (
                ("no profile", self._modules(self.fast, self.plain), False),
                ("another JEDEC speed", self._modules(self.fast, higher), True),
                ("not read", listed, False)):
            with self.subTest(what=what):
                self.assertIsNone(render.memory_speed_warning(modules))
                self.assertEqual(bool(render.memory_profile_advice(modules)), advised)
                self.assertLessEqual({render.memory_module_verdict(m, None, modules)
                                      for m in modules}, {"profile", None})

    def test_without_jedecs_figures_the_firmwares_count(self):
        unread = dataclasses.replace(self.fast, jedec=None)
        modules = self._modules(unread, unread, running=4000)
        self.assertEqual(render.memory_speed_warning(modules),
                         _("mem.slow.stock").format(rated=4800, actual=4000))
        self.assertEqual(render.memory_module_verdict(modules[0], None, modules), "slow")
        # Nor is the profile's speed taken for the one without it.
        modules = [dataclasses.replace(m, speed_mts=6000) for m in modules]
        self.assertIsNone(modules[0].stock_mts)
        self._says_nothing(modules)

    def test_under_the_stock_speed_is_still_a_warning(self):
        """No profile explains it: a setting, or the processor's limit."""
        for infos in ((self.fast, self.fast), (self.fast, None)):
            modules = self._modules(*infos, running=4000)
            with self.subTest(unread=infos[1] is None):
                self.assertIsNone(render.memory_profile_advice(modules))
                self.assertEqual(render.memory_speed_warning(modules),
                                 _("mem.slow.stock").format(rated=4800, actual=4000))
                self.assertEqual(render.memory_module_verdict(modules[0]), "slow")
        four = self._modules(*[self.fast] * 4, running=3600)
        limit = db.memory_limit("AMD Ryzen 9 9950X3D 16-Core Processor", "DDR5", (1, 1, 1, 1))
        self.assertEqual(limit.mts, 3600)
        self.assertEqual(render.memory_module_verdict(four[0], limit), "cpu_max")
        # Not «there's no profile to turn on»: the card says there is one.
        self.assertEqual(render.memory_speed_warning(four, limit), _("mem.cpumax.stock").format(
            actual=3600, rated=4800, modelo=render.memory_limit_label(limit)))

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

    @unittest.skipIf(QApplication is None, "without PySide6")
    def test_the_window_never_contradicts_itself(self):
        """The badge, each module's ⚠ and the warning: all three or none."""
        fast = spd.decode(_eeprom("ryzen9-9950x3d"))
        plain = spd.decode(_eeprom("ryzen7-8745hs"))
        slower = spd.decode(_eeprom("ryzen9-7900"))
        for infos in ((fast,), (fast, fast), (fast,) * 4, (fast, plain), (plain, fast),
                      (fast, slower), (fast, None), (plain, plain)):
            for listed in (4800, 6000):
                for running in (3600, 4000, 4800, 5200, 5600, 6000, 6400):
                    modules = tuple(MemoryModule(
                        populated=True, locator=f"DIMM {n}", type="DDR5", size_bytes=16 << 30,
                        speed_mts=listed, configured_mts=running, spd=info)
                        for n, info in enumerate(infos))
                    page = self._page(dataclasses.replace(self.snapshot, modules=modules))
                    marked = any("⚠" in label.text() for label in page.findChildren(QLabel))
                    badge = _("memory.chip.underclocked") in [
                        label.text() for label in page.badges.findChildren(QLabel)]
                    warned = bool(render.memory_speed_warning(modules, page._limite))
                    at_maximum = "cpu_max" in {
                        render.memory_module_verdict(m, page._limite, modules) for m in modules}
                    with self.subTest(parts=[i and i.part_number for i in infos], listed=listed,
                                      running=running):
                        self.assertEqual(marked, badge)
                        self.assertEqual(warned, marked or at_maximum)

    @unittest.skipIf(QApplication is None, "without PySide6")
    def test_a_narrow_window_still_tells_the_profiles_apart(self):
        """At 640 px the three rows read «Módulos 1…». And with room for the
        shortest name alone, all go short or none does: also with eight
        modules of two kinds, whose name is wider than a column may ask."""
        kit, other = self.snapshot.spd[0], spd.decode(_eeprom("ryzen9-7900"))
        eight = tuple(dataclasses.replace(other if n in (3, 6) else kit, address=f"0-005{n}")
                      for n in range(1, 9))
        for infos, rows, widths in ((self.snapshot.spd, 3, range(300, 1001, 20)),
                                    (eight, 5, range(600, 1401, 20))):
            page = self._page(dataclasses.replace(self.snapshot, spd=infos))
            page.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            page.show()
            seen = set()
            for width in widths:
                page.resize(width, 1500)
                qt.app().processEvents()
                names = [row[0] for row in page.timings._cells]
                shown = [name.text() for name in names]
                with self.subTest(rows=rows, width=width):
                    self.assertEqual(len(set(shown)), rows, shown)
                    whole = [name.text() == name.full_text() for name in names]
                    self.assertIn(sum(whole), (0, rows), shown)
                    seen.add(all(whole))
            self.assertEqual(seen, {True, False})

    def test_the_terminal(self):
        style = cli.Style(enabled=False)
        for snapshot in (self.with_table, self.snapshot):
            text = cli.dump(snapshot, style)
            self.assertIn("6000 MT/s · 30-36-36-80 · 1.40 V", text)
            self.assertIn(self.both, text)
        # The advice isn't in the colour of a warning, though each firmware's
        # table may give its modules' speeds apart.
        style = cli.Style(enabled=True)
        advice = _("mem.profile.advice").format(rated=6000, kinds=self.kinds, current=4800)
        text = cli.dump(self.with_table, style, ["memory"])
        self.assertIn(advice[:30], text)
        self.assertNotIn(style.warn(advice)[:30], text)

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
