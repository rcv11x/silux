"""The SPD of soldered memory, which has none.

With LPDDR5 soldered on the board, the kernel registers `spd5118` at each
address the firmware's table gives (`i2c_register_spd`) where something
answers a read, without checking it's an SPD chip. Silux said «the memory's
SPD chip is there», offered «Load now» and promised «XMP profiles of the 8
modules» on a Framework Desktop, a Steam Deck and a Ryzen AI 5 430. Decided
by the author on 11 December 2026: say what is known, offer the driver only
where the memory is in modules, and say a loaded driver didn't take it; on
the 18th, memory soldered beside a SODIMM offers it for the slot's.

The cases, as AGENTS.md asks:
- desktop or laptop with modules, with permissions (the firmware's table) or
  without (systemd's): offered — tested;
- soldered by the table's form factor: not offered, said why — tested;
- soldered declared a SODIMM with a place that names no slot: not offered
  (unknown), as the Memory page reads it — tested;
- soldered beside a SODIMM: offered for the slot's, said — tested;
- no table and no udev (eudev, NixOS without the rule): not offered, says
  permissions will tell — tested on the four LPDDR5 dumps;
- the driver loaded and the chip unbound (the Steam Deck's dump): not
  offered, said; of the three generations tried in turn, a loaded one only
  says it isn't that one — tested;
- servers: `i2c_register_spd` gives up past 8 slots, no chip is registered
  (CAUSE_NO_CHIP), nothing here applies;
- virtual machines: their memory types aren't registered by the kernel, the
  qemu dumps don't change;
- old hardware (DDR3, at24) goes through the same path with its driver.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import spd
from silux.i18n import _
from silux.model import MemoryModule, Need
from silux.providers.base import Draft
from silux.providers.privileged_memory import PrivilegedMemory
from silux.providers.spd_modules import SpdModules
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot

SOLDERED = ("ryzen-ai-max-395", "custom-apu-0405", "custom-apu-0405-steamos", "ryzen-ai5-430")
SODIMM = MemoryModule(populated=True, form_factor=0x0D, locator="Controller0-ChannelA-DIMM0")
DIMM = MemoryModule(populated=True, form_factor=0x09, locator="DIMM_A1")
ROW_OF_CHIPS = MemoryModule(populated=True, form_factor=0x0B, locator="Controller1-ChannelA")
SODIMM_SOLDERED = MemoryModule(populated=True, form_factor=0x0D, locator="Controller0-ChannelA")
CHIP = pathlib.Path("2-0050")


def _chips(driver="spd5118", loaded=False, udev=()):
    """The kernel registered one chip at 0x50, unbound."""
    return (mock.patch.object(spd, "spd_chips", return_value=[CHIP]),
            mock.patch.object(spd, "has_driver", return_value=False),
            mock.patch.object(spd, "driver_for", return_value=driver),
            mock.patch.object(spd, "loaded", side_effect=lambda m: loaded and m == driver),
            mock.patch.object(spd, "udev_modules", return_value=list(udev)))


class _Patched:
    def __init__(self, patches):
        self.patches = patches

    def __enter__(self):
        for patch in self.patches:
            patch.start()

    def __exit__(self, *exc):
        for patch in self.patches:
            patch.stop()


class TestTheForm(unittest.TestCase):

    def test_modules_or_soldered(self):
        self.assertEqual(spd.in_modules([DIMM, DIMM]), spd.IN_MODULES_ALL)
        self.assertEqual(spd.in_modules([ROW_OF_CHIPS]), spd.IN_MODULES_NONE)
        self.assertIsNone(spd.in_modules([]))

    def test_soldered_declared_a_sodimm(self):
        """Many laptops call their soldered memory a SODIMM: its place, which
        names no slot, says it isn't one, as the Memory page reads it."""
        self.assertIsNone(spd.in_modules([SODIMM_SOLDERED]))

    def test_soldered_beside_a_slot(self):
        self.assertEqual(spd.in_modules([ROW_OF_CHIPS, SODIMM]), spd.IN_MODULES_SOME)

    def test_what_systemd_publishes(self):
        """Its names, the present modules only, with their place."""
        text = ("E:MEMORY_DEVICE_0_FORM_FACTOR=Row Of Chips\n"
                "E:MEMORY_DEVICE_0_LOCATOR=Controller1-ChannelA\n"
                "E:MEMORY_DEVICE_1_FORM_FACTOR=SODIMM\nE:MEMORY_DEVICE_1_PRESENT=0\n"
                "E:MEMORY_DEVICE_2_FORM_FACTOR=<OUT OF SPEC>\n")
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "dmi"
            path.write_text(text, encoding="utf-8")
            with mock.patch.object(spd, "UDEV_DMI", str(path)):
                modules = spd.udev_modules()
        self.assertEqual([(m.form_factor, m.locator) for m in modules],
                         [(0x0B, "Controller1-ChannelA"), (None, None)])


class TestWhatIsSaid(unittest.TestCase):

    def test_soldered_by_systemd(self):
        with _Patched(_chips(udev=[ROW_OF_CHIPS])):
            message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER)
            offered = spd.driver_offered(spd.CAUSE_NO_DRIVER)
        self.assertEqual((message, hint), (_("spd.nodriver"), _("spd.nodriver.soldered")))
        self.assertFalse(offered)

    def test_in_modules_the_order_stays(self):
        with _Patched(_chips(udev=[DIMM, DIMM])):
            _message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER)
        self.assertIn("sudo modprobe spd5118", hint)
        self.assertNotIn(_("spd.nodriver.mixed"), hint)

    def test_beside_a_slot_the_order_stays_for_the_slot_s(self):
        with _Patched(_chips(udev=[ROW_OF_CHIPS, SODIMM])):
            _message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER)
        self.assertIn("sudo modprobe spd5118", hint)
        self.assertIn(_("spd.nodriver.mixed"), hint)

    def test_a_loaded_driver_that_didn_t_take_it(self):
        with _Patched(_chips(loaded=True, udev=[DIMM])):
            message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER)
        self.assertEqual((message, hint),
                         (_("spd.notrecognized").format(module="spd5118"), ""))

    def test_with_permissions_the_firmware_s_table_says_it(self):
        """No udev, the modules read with permissions: the note offers the
        driver, as «Load now» does, and doesn't say permissions will tell."""
        draft = Draft()
        draft.modules = [DIMM, DIMM]
        with _Patched(_chips()), \
                mock.patch.object(spd, "available", return_value=False), \
                mock.patch.object(spd, "unreadable_cause", return_value=spd.CAUSE_NO_DRIVER):
            path, need, _message, hint = SpdModules().unavailable_reason_for(draft)[:4]
            unknown = SpdModules().unavailable_reason_for(Draft())
        self.assertEqual((path, need), ("spd", Need.DRIVER))
        self.assertIn("sudo modprobe spd5118", hint)
        # Without the table nor udev, permissions will tell.
        self.assertEqual(unknown[1], Need.ROOT)
        self.assertEqual(unknown[3], _("spd.nodriver.unknownform"))


class TestLoadNow(unittest.TestCase):

    def _hints(self, modules=(), udev=(), loaded=False, driver="spd5118", exists=("spd5118",)):
        with _Patched(_chips(driver=driver, loaded=loaded, udev=udev)), \
                mock.patch("silux.system_deps.module_exists", side_effect=lambda m: m in exists):
            return list(PrivilegedMemory._spd_hint(list(modules)))

    def test_beside_a_slot(self):
        hints = self._hints([ROW_OF_CHIPS, SODIMM])
        self.assertEqual([h.module for h in hints], ["spd5118"])
        self.assertEqual(hints[0].provides, _("prov.hint.spd.slots"))

    def test_soldered_none(self):
        self.assertEqual(self._hints([ROW_OF_CHIPS]), [])
        self.assertEqual(self._hints([SODIMM_SOLDERED]), [])

    def test_without_permissions_by_systemd(self):
        self.assertEqual([h.module for h in self._hints(udev=[DIMM])], ["spd5118"])

    def test_its_driver_loaded(self):
        self.assertEqual(self._hints([DIMM], loaded=True), [])

    def test_with_no_driver_named_a_loaded_one_isn_t_the_end(self):
        """Of the three tried in turn, a loaded one only says it isn't that
        one: the next is offered."""
        hints = self._hints([DIMM], driver=None, exists=("spd5118", "ee1004"),
                            loaded=False)
        self.assertEqual([h.module for h in hints], ["spd5118"])
        with _Patched(_chips(driver=None, udev=())), \
                mock.patch.object(spd, "loaded", side_effect=lambda m: m == "spd5118"), \
                mock.patch("silux.system_deps.module_exists",
                           side_effect=lambda m: m in ("spd5118", "ee1004")):
            hints = list(PrivilegedMemory._spd_hint([DIMM]))
        self.assertEqual([h.module for h in hints], ["ee1004"])


class TestTheDumps(unittest.TestCase):

    def test_no_driver_offered(self):
        for dump in SOLDERED:
            with self.subTest(dump=dump):
                hints = shared_snapshot(EQUIPOS / dump).driver_hints
                self.assertFalse([h for h in hints if "spd5118" in h.module])
                page = screens.screen(dump)
                self.assertNotIn("sudo modprobe spd5118", page)
                self.assertNotIn("perfiles XMP", page)

    def test_what_is_known_is_said(self):
        page = screens.section("ryzen-ai-max-395", "Memoria")
        self.assertIn(_("spd.nodriver"), page)
        self.assertIn(_("spd.nodriver.unknownform"), page)

    def test_a_driver_loaded_is_the_machine_s(self):
        """The Steam Deck's dump has spd5118 loaded and the chip unbound:
        nothing permissions would change."""
        notes = {n.path: n for n in shared_snapshot(EQUIPOS / "custom-apu-0405").notes}
        self.assertEqual(notes["spd"].need, Need.HARDWARE)
        self.assertEqual(notes["spd"].message, _("spd.notrecognized").format(module="spd5118"))


if __name__ == "__main__":
    unittest.main()
