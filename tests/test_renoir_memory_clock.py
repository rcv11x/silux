"""A Ryzen 4000 or 5000's graphics don't give the Infinity Fabric as memory.

amdgpu's code for them (renoir_ppt.c) answers the memory's clock with the
fabric's. A 5700U with its RAM at 3200 MT/s said 1333 MHz at most, 2.7 Gb/s
and 43 GB/s, beside a Memory page that said 3200.
"""

import dataclasses
import unittest
from unittest import mock

from silux import amdgpu, cli, render, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import MemoryModule, to_jsonable
from silux.providers.base import Draft, frozen_gpu
from silux.providers.derived import DerivedSensors
from silux.ui.pages import graphics
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

RENOIR = {"ryzen5-4600h", "ryzen5-5600g-rx5500xt", "ryzen7-5700u", "ryzen7-5825u"}


def _renoir(dump):
    return next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.is_renoir)


def _module(mts, **fields):
    return MemoryModule(populated=True, type="DDR4", configured_mts=mts, **fields)


def _with_modules(*modules):
    """The 5700U's graphics after the firmware's table was read."""
    draft = Draft()
    gpu = _renoir("ryzen7-5700u")
    draft.gpus = [{f.name: getattr(gpu, f.name) for f in dataclasses.fields(gpu)}]
    draft.modules = list(modules)
    DerivedSensors._renoir_as_it_is(draft)
    return frozen_gpu(draft.gpus[0])


class TestWhichOnesAreThey(unittest.TestCase):

    def test_by_family_and_revision(self):
        # Raven, Picasso and Raven 2 are the same family, and Navi another.
        for revision, renoir in ((0x01, False), (0x21, False), (0x41, False), (0x81, False),
                                 (0x91, True), (0xa1, True), (None, False)):
            with self.subTest(revision=revision):
                self.assertEqual(amdgpu.is_renoir(142, revision), renoir)
        self.assertFalse(amdgpu.is_renoir(143, 0x91))
        self.assertFalse(amdgpu.is_renoir(None, 0x91))

    def test_without_asking_the_driver(self):
        """Its render node may not open: a user out of its group, a container."""
        for device_id, renoir in ((0x15E7, True), (0x1636, True), (0x1638, True), (0x164C, True),
                                  (0x15DD, False), (0x1681, False), (None, False)):
            with self.subTest(device_id=device_id):
                self.assertEqual(amdgpu.is_renoir(None, None, device_id), renoir)
        # What the driver answers goes first.
        self.assertFalse(amdgpu.is_renoir(142, 0x41, 0x1636))
        for dump in sorted(RENOIR):
            with self.subTest(dump=dump), volcado.mounted(EQUIPOS / dump), \
                    mock.patch.object(amdgpu, "render_node", return_value=None):
                gpu = next(g for g in Collector().sample().gpus
                           if g.device_id in amdgpu.RENOIR_DEVICES)
                self.assertIsNone(gpu.amd_family)
                self.assertTrue(gpu.is_renoir)
                self.assertEqual((gpu.clocks.memory_max_hz, gpu.voltage_v), (None, None))

    def test_another_maker_s_with_that_number(self):
        gpu = dataclasses.replace(shared_snapshot(EQUIPOS / "i7-10700f").gpus[0], device_id=0x1636)
        self.assertFalse(gpu.is_renoir)

    def test_in_the_dumps(self):
        self.assertEqual({folder.name for folder in volcados()
                          if any(g.is_renoir for g in shared_snapshot(folder).gpus)}, RENOIR)


class TestTheClock(unittest.TestCase):

    def test_the_fabric_s_isnt_given_as_the_memory_s(self):
        for dump in RENOIR:
            with self.subTest(dump=dump):
                gpu = _renoir(dump)
                self.assertEqual((gpu.clocks.memory_hz, gpu.clocks.memory_max_hz,
                                  gpu.clocks.memory_levels), (None, None, ()))
                self.assertEqual((gpu.memory.data_rate_hz, gpu.memory.bandwidth_bytes),
                                 (None, None))
                # It stays, under its own name.
                self.assertIn("fclk", dict(gpu.clocks.other_levels))

    def test_another_apu_keeps_its_own(self):
        for dump in ("athlon-3000g", "ryzen5-2500u", "ryzen7-8745hs"):
            with self.subTest(dump=dump):
                gpu = next(g for g in shared_snapshot(EQUIPOS / dump).gpus if g.integrated)
                self.assertIsNotNone(gpu.clocks.memory_max_hz)
                self.assertIsNotNone(gpu.memory.bandwidth_bytes)

    def test_on_the_page_and_in_the_terminal(self):
        page = section("ryzen7-5700u", _("nav.graphics"))
        # The two rows of each card share their why: on the first, the second
        # right under it.
        for first, second, why in (
                ("gpu.clock.memory", "gpu.clock.memmax", "gpu.na.renoir.clocks"),
                ("gpu.vram.bandwidth", "gpu.vram.datarate", "gpu.na.renoir.memory")):
            with self.subTest(field=first):
                self.assertIn(f"- {_(first)}: {render.DASH} ({_(why)})\n"
                              f"- {_(second)}: {render.DASH}\n", page)
        self.assertNotIn(_("gpu.expert.mclk"), page)
        self.assertIn(_("gpu.expert.fclk"), page)
        lines = cli.dump(shared_snapshot(EQUIPOS / "ryzen7-5700u"), cli.Style(False)).splitlines()
        clock = next(line for line in lines if _("cli.dump.memclock") in line)
        self.assertTrue(clock.rstrip().endswith(render.DASH), clock)
        self.assertEqual(clock.count(render.DASH), 1, clock)


class TestTheFoldedLine(unittest.TestCase):
    """«Why some data is missing» listed only the libraries, under five «—»
    whose datum was a click away."""

    def test_it_says_where_each_one_is(self):
        said = [f"{_('gpu.clock.memory')} {_('list.and')} {_('gpu.clock.memmax')}: "
                f"{_('gpu.na.renoir.clocks')}",
                f"{_('gpu.sensor.voltage')}: {_('gpu.na.renoir.voltage')}",
                f"{_('gpu.vram.bandwidth')} {_('list.and')} {_('gpu.vram.datarate')}: "
                f"{_('gpu.na.renoir.memory')}"]
        for dump in sorted(RENOIR):
            with self.subTest(dump=dump):
                self.assertEqual(graphics.found_elsewhere(_renoir(dump)), said)
                page = section(dump, _("nav.graphics"))
                self.assertIn(f"#### {_('gpu.unread')}", page)
                for line in said:
                    self.assertIn(f"* {line}", page)

    def test_with_the_modules_read_the_rate_goes(self):
        lines = graphics.found_elsewhere(_with_modules(_module(3200)))
        self.assertEqual(len(lines), 2)
        self.assertNotIn(_("gpu.na.renoir.memory"), " ".join(lines))

    def test_other_cards_say_nothing_there(self):
        for dump in ("athlon-3000g", "i7-10700f", "i5-10400", "ryzen5-2500u"):
            for gpu in shared_snapshot(EQUIPOS / dump).gpus:
                self.assertEqual(graphics.found_elsewhere(gpu), [], dump)


class TestTheRate(unittest.TestCase):

    def test_it_is_the_modules(self):
        gpu = _with_modules(_module(3200), _module(3200))
        self.assertEqual(render.data_rate(gpu.memory.data_rate_hz), "3.2 Gb/s")
        self.assertEqual(gpu.memory.bandwidth_bytes, 51_200_000_000)
        self.assertNotIn("memory", graphics.unpublished(gpu))

    def test_only_where_the_bios_says_one(self):
        # Not the speed a module is sold at, nor half of a pair.
        for case, modules in {
                "none": (), "not said": (_module(None, speed_mts=3200),),
                "two speeds": (_module(3200), _module(2666)),
                "one not said": (_module(3200), _module(None))}.items():
            with self.subTest(case=case):
                gpu = _with_modules(*modules)
                self.assertIsNone(gpu.memory.data_rate_hz)
                self.assertIsNone(gpu.memory.bandwidth_bytes)
                self.assertIn("gpu.vram.datarate", graphics.unpublished(gpu)["memory"])

    def test_an_empty_slot_doesnt_count(self):
        gpu = _with_modules(_module(3200), MemoryModule(populated=False))
        self.assertEqual(gpu.memory.data_rate_hz, 3_200_000_000)

    def test_the_json_says_which_chip_it_is(self):
        [gpu] = to_jsonable(shared_snapshot(EQUIPOS / "ryzen7-5700u"))["gpus"]
        self.assertEqual((gpu["amd_family"], gpu["amd_revision"]), (142, 0x91))


if __name__ == "__main__":
    unittest.main()
