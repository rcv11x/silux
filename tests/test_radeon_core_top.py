"""What the highest clock a driver gives for the core is, on a Radeon.

On a dedicated RDNA 3 or 4 card amdgpu gives the game clock, and the card
goes past it: an RX 9070 XT read «Core (max) 2.52 GHz» with 3.3 GHz in its
own history. On the rest it is the top the firmware gives.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import amdgpu, cli, render
from silux.model import GpuClocks, to_jsonable
from silux.providers import drm
from tests.test_equipos import EQUIPOS, shared_snapshot

MHZ = 1_000_000
# Dump, whether it is its integrated graphics, and its last step in MHz.
GAME = (("5800x3d", False, 2520),               # RX 9070 XT, RDNA 4
        ("ryzen5-9600x", False, 2790),          # RX 9060 XT, on Linux 6.12
        ("ryzen9-9950x3d", False, 2400),        # RX 9070 XT beside a 610M
        ("7800x3d", False, 2482),               # RX 7900 XTX, RDNA 3, OverDrive on
        ("ryzen7-5700x", False, 2124),          # RX 7800 XT
        ("i7-6700k", False, 2356))              # RX 7600 beside a GeForce
MAXIMUM = (("ryzen9-3900x", False, 2660),       # RX 6900 XT, RDNA 2
           ("ryzen5-5600g-rx5500xt", False, 1900),  # RX 5500 XT, RDNA 1
           ("ryzen5-5600g-rx5500xt", True, 1900),   # its Vega
           ("xeon-e3-1270v2", False, 1284),     # RX 580, Polaris
           ("athlon-3000g", True, 1100),        # Vega 3
           ("custom-apu-0405", True, 1600),     # a Steam Deck
           ("ryzen9-9950x3d", True, 2200),      # Radeon 610M, RDNA 2
           ("ryzen7-8700g", True, 2900),        # 780M, RDNA 3 and integrated
           ("ryzen-ai9-hx370", True, 2900))     # 890M, RDNA 3.5
# amdgpu's families: Navi 2x, Navi 3x, Navi 4x, and one nobody knows.
NAVI2, NAVI3, NAVI4, UNKNOWN = 143, 145, 152, 160


def radeon(dump: str, integrated: bool = False):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus
                if g.driver == "amdgpu" and bool(g.integrated) is integrated)


class TestByGeneration(unittest.TestCase):

    def test_the_game_clock_keeps_its_figure_and_is_no_ceiling(self):
        for dump, integrated, mhz in GAME:
            clocks = radeon(dump, integrated).clocks
            with self.subTest(dump=dump):
                self.assertEqual((clocks.core_max_hz, clocks.core_max_kind),
                                 (mhz * MHZ, "game"))
                self.assertIsNone(clocks.core_ceiling_hz)

    def test_the_rest_top_at_it(self):
        for dump, integrated, mhz in MAXIMUM:
            clocks = radeon(dump, integrated).clocks
            with self.subTest(dump=dump, integrated=integrated):
                self.assertEqual((clocks.core_max_hz, clocks.core_max_kind),
                                 (mhz * MHZ, "maximum"))
                self.assertEqual(clocks.core_ceiling_hz, mhz * MHZ)

    def test_nvidia_and_intel_give_a_maximum(self):
        for dump, driver in (("i7-10700f", "nvidia"), ("i5-10400", "i915")):
            gpu = next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.driver == driver)
            with self.subTest(dump=dump):
                self.assertTrue(gpu.clocks.core_max_hz)
                self.assertEqual(gpu.clocks.core_max_kind, "maximum")

    def test_the_memory_tops_at_its_own_step(self):
        """2516 MHz as GPU-Z writes it: twice the 1258 of `pp_dpm_mclk`,
        20 Gb/s, which is the card's own figure."""
        gpu = radeon("5800x3d")
        self.assertEqual(gpu.clocks.memory_max_hz, 1258 * MHZ)
        self.assertTrue(render.gpu_memory_clock(gpu, gpu.clocks.memory_max_hz)
                        .startswith("2516 MHz"))


class TestWhereItCannotBeTold(unittest.TestCase):

    def kind(self, family, running, sclk="0: 500Mhz *\n1: 2250Mhz \n"):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(drm.kernel, "running", return_value=running):
            device = pathlib.Path(folder)
            (device / "pp_dpm_sclk").write_text(sclk)
            clocks = drm._clocks(device, family=family)
        self.assertEqual(clocks.core_max_hz, 2250 * MHZ if sclk else None)
        return clocks.core_max_kind

    def test_rdna_3_before_every_card_got_its_game_clock(self):
        for running in ((6, 1), (6, 2), (5, 14), None):
            with self.subTest(kernel=running):
                self.assertEqual(self.kind(NAVI3, running), "top_step")
        self.assertEqual(self.kind(NAVI3, (6, 3)), "game")

    def test_rdna_4_was_born_with_it(self):
        for running in ((5, 14), (6, 12), None):
            with self.subTest(kernel=running):
                self.assertEqual(self.kind(NAVI4, running), "game")

    def test_rdna_2_is_a_maximum_on_any_kernel(self):
        for running in ((5, 15), (7, 3), None):
            with self.subTest(kernel=running):
                self.assertEqual(self.kind(NAVI2, running), "maximum")

    def test_a_family_nobody_knows_and_one_not_read(self):
        """A card newer than the table, and one whose render node can't be
        opened: its ioctl is where the family comes from."""
        for family in (UNKNOWN, None):
            with self.subTest(family=family):
                self.assertEqual(self.kind(family, (7, 3)), "top_step")

    def test_the_clock_of_now_past_it_is_not_it(self):
        """As amdgpu writes the table with the card past its last step: the
        clock of now, between the two steps."""
        past = "0: 500Mhz\n1: 3315Mhz *\n2: 2250Mhz\n"
        self.assertEqual(self.kind(NAVI4, (7, 3), sclk=past), "game")
        self.assertEqual(self.kind(NAVI2, (7, 3), sclk=past), "maximum")

    def test_no_table_no_kind(self):
        self.assertIsNone(self.kind(NAVI4, (7, 3), sclk=""))

    def test_every_known_family_is_one_or_the_other(self):
        for family in amdgpu.GFX_GENERATION:
            with self.subTest(family=family):
                self.assertEqual(amdgpu.core_top_kind(family, (7, 3)),
                                 "game" if family in (NAVI3, NAVI4) else "maximum")

    def test_only_a_maximum_is_a_ceiling(self):
        for kind, ceiling in (("maximum", MHZ), (None, MHZ), ("game", None), ("top_step", None)):
            with self.subTest(kind=kind):
                self.assertEqual(GpuClocks(core_max_hz=MHZ, core_max_kind=kind).core_ceiling_hz,
                                 ceiling)


class TestTheScripts(unittest.TestCase):
    """What a script reads keeps its key and its figure."""

    def test_the_json(self):
        clocks = to_jsonable(shared_snapshot(EQUIPOS / "5800x3d"))["gpus"][0]["clocks"]
        self.assertEqual((clocks["core_max_hz"], clocks["core_max_kind"]), (2520 * MHZ, "game"))

    def test_get(self):
        paths = ["gpus.0.clocks.core_max_hz", "gpus.0.clocks.core_max_kind"]
        self.assertEqual(cli.got(shared_snapshot(EQUIPOS / "5800x3d"), paths, False),
                         ([str(2520 * MHZ), "game"], ""))


if __name__ == "__main__":
    unittest.main()
