"""The SPD of soldered memory, which has none.

With LPDDR5 soldered on the board, the kernel registers `spd5118` at each
address the firmware's table gives (`i2c_register_spd`) where something
answers a read, without checking it's an SPD chip. Silux said «the memory's
SPD chip is there», offered «Load now» and promised «XMP profiles of the 8
modules» on a Framework Desktop, a Steam Deck and a Ryzen AI 5 430. Decided
by the author on 11 December 2026: say what is known, offer the driver only
where the memory is in modules, and say a loaded driver didn't take it; on
the 18th, memory soldered beside a SODIMM offers it for the slot's; LPDDR's
type settles it before its place; CAMM, CUDIMM and CSODIMM are modules; a
container says it can't be read; and where nothing says the memory is
soldered, the driver is offered, as before.

Who says how the memory is fitted, the first that can (`spd.how_fitted`):
the firmware's table read with permissions, what systemd publishes of it
without them (`+dmi:id`), and an AMD integrated GPU's memory type, the
system's own.

The cases, as AGENTS.md asks:
- desktop or laptop with modules, with permissions (the table) or without
  (systemd's): offered — tested;
- a desktop whose places don't say «DIMM» («A1»): offered, as before — tested;
- soldered by the table's form factor: not offered, said why — tested;
- LPDDR declared «Other» in «DIMM 0» (the Steam Deck's real table), with the
  table and through systemd: soldered, not offered — tested;
- LPDDR with no table nor systemd's record, an AMD integrated GPU saying
  LPDDR5 (the four LPDDR5 dumps): soldered, said so by the GPU — tested;
- a CAMM (LPCAMM2, LPDDR5 in a module), CUDIMM or CSODIMM: in a module,
  offered — tested;
- soldered declared a SODIMM with a place that names no slot: nothing says
  it's soldered for sure, offered — tested;
- soldered beside a SODIMM: offered for the slot's, said, with the chip's own
  driver or the three generations' — tested;
- no table, no systemd's record and no GPU that says (eudev, NixOS without
  the rule, an Intel laptop): offered, as before — tested;
- in a container: not offered, it says it can't be read there — tested;
- the driver loaded and the chip unbound (the Steam Deck's dump): not
  offered, said; of the three generations tried in turn, a loaded one only
  says it isn't that one — tested;
- systemd writing «<OUT OF SPEC>» (CAMM and newer forms it doesn't know):
  no form and no type, nothing claimed, the driver offered — tested;
- LPDDR whose own SPD was read (a CAMM an older firmware calls «Other»): in
  a module — tested;
- the dump and the report's annex keep only each device's type, form, place,
  size and presence from systemd's record — tested;
- servers: `i2c_register_spd` gives up past 8 slots, no chip is registered
  (CAUSE_NO_CHIP), nothing here applies;
- virtual machines: their memory types aren't registered by the kernel, the
  qemu dumps don't change, and the «spd» note is dropped there (NOT_IN_A_VM);
- old hardware (DDR3, at24) goes through the same path with its driver.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux import spd
from silux.i18n import _
from silux.model import GpuMemory, MemoryModule, Need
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
CHIP = pathlib.Path("/nonexistent/2-0050")
# The Steam Deck's table (`dmidecode -t 17`): soldered LPDDR5 declared
# «Other» (01h), its place «DIMM 0».
DECK = MemoryModule(populated=True, form_factor=0x01, locator="DIMM 0", type="LPDDR5")
LPCAMM2 = MemoryModule(populated=True, form_factor=0x11, locator="Controller0-ChannelA",
                       type="LPDDR5")
A1 = MemoryModule(populated=True, form_factor=0x09, locator="A1", type="DDR5")


def _gpu(kind, integrated=True):
    """A card as `DrmGpus` leaves it in the draft."""
    return {"index": 0, "integrated": integrated, "memory": GpuMemory(kind=kind)}


def _chips(driver="spd5118", loaded=False, udev=(), container=False):
    """The kernel registered one chip at 0x50, unbound."""
    return (mock.patch.object(spd, "spd_chips", return_value=[CHIP]),
            mock.patch.object(spd, "has_driver", return_value=False),
            mock.patch.object(spd, "driver_for", return_value=driver),
            mock.patch.object(spd, "loaded", side_effect=lambda m: loaded and m == driver),
            mock.patch.object(spd, "udev_modules", return_value=list(udev)),
            mock.patch.object(spd, "in_a_container", return_value=container))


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

    def test_beside_a_slot_with_no_driver_named(self):
        """The three generations' order says it too."""
        with _Patched(_chips(driver=None, udev=[ROW_OF_CHIPS, SODIMM])):
            _message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER)
        self.assertIn(_("spd.nodriver.hint"), hint)
        self.assertIn(_("spd.nodriver.mixed"), hint)

    def test_soldered_declared_a_sodimm_isn_t_known_for_sure(self):
        """Its place names no slot, which alone doesn't settle it: offered."""
        with _Patched(_chips(udev=[SODIMM_SOLDERED])):
            self.assertTrue(spd.driver_offered(spd.CAUSE_NO_DRIVER))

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
        # Without the table, udev nor a GPU that says: offered, as before.
        self.assertEqual(unknown[1], Need.DRIVER)
        self.assertIn("sudo modprobe spd5118", unknown[3])

    def test_with_permissions_soldered_isn_t_a_permissions_matter(self):
        """The table read and saying soldered: the machine's, never «with
        permissions it will be known»."""
        draft = Draft()
        draft.modules = [DECK] * 4
        with _Patched(_chips()), \
                mock.patch.object(spd, "available", return_value=False), \
                mock.patch.object(spd, "unreadable_cause", return_value=spd.CAUSE_NO_DRIVER):
            reason = SpdModules().unavailable_reason_for(draft)
        self.assertEqual(reason[1], Need.HARDWARE)
        # LPDDR's type makes it nearly certain, and the hint says it so.
        self.assertEqual(reason[3], _("spd.nodriver.soldered.type").format(type="LPDDR5"))


class TestWhoSaysIt(unittest.TestCase):
    """LPDDR's type before its place; a CAMM is a module; the table, then
    systemd, then an integrated GPU."""

    def test_the_steam_deck_s_table(self):
        self.assertFalse(DECK.in_a_slot)
        self.assertEqual(DECK.soldered_by, "type")
        self.assertEqual(spd.in_modules([DECK] * 4), spd.IN_MODULES_NONE)

    def test_lpddr_with_its_spd_read_is_in_a_module(self):
        """A CAMM an older firmware calls «Other»: its own SPD, read, says
        it's in a module, whatever its type."""
        import dataclasses

        read = dataclasses.replace(DECK, spd=spd.SpdInfo(address="2-0050", slot=0,
                                                         dram_type="LPDDR5"))
        self.assertTrue(read.in_a_slot)
        self.assertIsNone(read.soldered_by)

    def test_the_steam_deck_through_systemd(self):
        text = "".join(f"E:MEMORY_DEVICE_{n}_FORM_FACTOR=Other\n"
                       f"E:MEMORY_DEVICE_{n}_LOCATOR=DIMM 0\n"
                       f"E:MEMORY_DEVICE_{n}_TYPE=LPDDR5\n"
                       f"E:MEMORY_DEVICE_{n}_SIZE=4294967296\n" for n in range(4))
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "dmi"
            path.write_text(text, encoding="utf-8")
            with mock.patch.object(spd, "UDEV_DMI", str(path)):
                modules = spd.udev_modules()
                fitted = spd.how_fitted()
        self.assertEqual([(m.type, m.size_bytes) for m in modules], [("LPDDR5", 4 << 30)] * 4)
        self.assertEqual(fitted, (spd.IN_MODULES_NONE, spd.FROM_UDEV))

    def test_systemd_out_of_spec(self):
        """systemd 262 knows no CAMM and writes «<OUT OF SPEC>»: no form, and
        no type taken from that either."""
        text = ("E:MEMORY_DEVICE_0_FORM_FACTOR=<OUT OF SPEC>\n"
                "E:MEMORY_DEVICE_0_TYPE=<OUT OF SPEC>\nE:MEMORY_DEVICE_0_LOCATOR=X\n")
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "dmi"
            path.write_text(text, encoding="utf-8")
            with mock.patch.object(spd, "UDEV_DMI", str(path)):
                (module,) = spd.udev_modules()
        self.assertEqual((module.form_factor, module.type), (None, None))

    def test_an_lpcamm2_through_systemd(self):
        """Its form «<OUT OF SPEC>», its type LPDDR5: nothing is claimed,
        and the driver is offered."""
        text = ("E:MEMORY_DEVICE_0_FORM_FACTOR=<OUT OF SPEC>\n"
                "E:MEMORY_DEVICE_0_TYPE=LPDDR5\nE:MEMORY_DEVICE_0_LOCATOR=Controller0\n")
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "dmi"
            path.write_text(text, encoding="utf-8")
            with mock.patch.object(spd, "UDEV_DMI", str(path)), \
                    mock.patch.object(spd, "spd_chips", return_value=[CHIP]), \
                    mock.patch.object(spd, "has_driver", return_value=False), \
                    mock.patch.object(spd, "driver_for", return_value="spd5118"), \
                    mock.patch.object(spd, "loaded", return_value=False), \
                    mock.patch.object(spd, "in_a_container", return_value=False):
                (module,) = spd.udev_modules()
                offered = spd.driver_offered(spd.CAUSE_NO_DRIVER)
        self.assertIsNone(module.type)
        self.assertTrue(offered)

    def test_camm_cudimm_csodimm_are_modules(self):
        for form in (0x11, 0x12, 0x13):
            with self.subTest(form=form):
                module = MemoryModule(populated=True, form_factor=form, locator="Controller0")
                self.assertTrue(module.in_a_slot)
        self.assertTrue(LPCAMM2.in_a_slot)
        self.assertEqual(spd.in_modules([LPCAMM2]), spd.IN_MODULES_ALL)

    def test_a_desktop_whose_places_say_no_dimm(self):
        """No regression: nothing says it is soldered, so it is offered."""
        self.assertIsNone(spd.in_modules([A1, A1]))
        with _Patched(_chips(udev=[A1, A1])):
            self.assertTrue(spd.driver_offered(spd.CAUSE_NO_DRIVER))
            self.assertIn("sudo modprobe spd5118", spd.diagnosis(spd.CAUSE_NO_DRIVER)[1])

    def test_the_integrated_gpu_says_lpddr(self):
        igpu = spd.integrated_memory([_gpu("LPDDR5"), _gpu("GDDR6", integrated=False)])
        self.assertEqual(igpu, ["LPDDR5"])
        with _Patched(_chips()):
            fitted = spd.how_fitted(igpu_memory=igpu)
            _message, hint = spd.diagnosis(spd.CAUSE_NO_DRIVER, igpu_memory=igpu)
            offered = spd.driver_offered(spd.CAUSE_NO_DRIVER, igpu_memory=igpu)
        self.assertEqual(fitted, (spd.IN_MODULES_NONE, spd.FROM_GPU))
        self.assertEqual(hint, _("spd.nodriver.soldered.gpu").format(type="LPDDR5"))
        self.assertFalse(offered)

    def test_a_gpu_that_says_nothing_of_it(self):
        """DDR5 behind an APU, a dedicated card's GDDR, or no type: offered."""
        for gpus in ([_gpu("DDR5")], [_gpu("GDDR6", integrated=False)], [_gpu(None)],
                     [{"index": 0}]):
            igpu = spd.integrated_memory(gpus)
            with self.subTest(gpus=gpus), _Patched(_chips()):
                self.assertEqual(spd.how_fitted(igpu_memory=igpu), (None, None))
                self.assertTrue(spd.driver_offered(spd.CAUSE_NO_DRIVER, igpu_memory=igpu))

    def test_the_table_comes_first(self):
        with _Patched(_chips(udev=[DECK])):
            self.assertEqual(spd.how_fitted([DIMM], ["LPDDR5"]),
                             (spd.IN_MODULES_ALL, spd.FROM_TABLE))
            self.assertEqual(spd.how_fitted((), ["DDR5"]),
                             (spd.IN_MODULES_NONE, spd.FROM_UDEV))

    def test_the_memory_page_says_why(self):
        """The Memory page reads the same rule: LPDDR outside a CAMM is
        soldered, and its tooltip says the type is why."""
        from silux.ui.pages import memory

        self.assertEqual(DECK.soldered_by, "type")
        source = pathlib.Path(memory.__file__).read_text(encoding="utf-8")
        self.assertIn('"memory.tip.soldered.type"', source)
        self.assertIn("LPDDR5", _("memory.tip.soldered.type").format(type="LPDDR5"))


class TestInAContainer(unittest.TestCase):
    """A container's kernel is the host's: neither a driver nor permissions."""

    def test_it_says_it_can_t_be_read_there(self):
        draft = Draft()
        with _Patched(_chips(udev=[DIMM], container=True)), \
                mock.patch.object(spd, "available", return_value=False), \
                mock.patch.object(spd, "unreadable_cause", return_value=spd.CAUSE_NO_DRIVER), \
                mock.patch("silux.system_deps.module_exists", return_value=True):
            reason = SpdModules().unavailable_reason_for(draft)
            hints = list(PrivilegedMemory._spd_hint([DIMM]))
        self.assertEqual(reason[1], Need.PLATFORM)
        self.assertEqual(reason[3], _("spd.container"))
        self.assertEqual(hints, [])

    def test_a_dump_from_inside_one(self):
        """What it looks at is the dump's marks, not the runner's."""
        from silux import sysroot

        with tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / "run").mkdir()
            (pathlib.Path(folder) / "run/.containerenv").write_text("")
            with mock.patch.dict("os.environ", {sysroot.VARIABLE: folder}):
                sysroot.forget()
                inside = spd.in_a_container()
            sysroot.forget()
        self.assertTrue(inside)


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
        self.assertEqual(self._hints([DECK] * 4), [])

    def test_where_nothing_says_soldered_as_before(self):
        self.assertEqual([h.module for h in self._hints([SODIMM_SOLDERED])], ["spd5118"])
        self.assertEqual([h.module for h in self._hints([A1, A1])], ["spd5118"])
        self.assertEqual([h.module for h in self._hints([LPCAMM2])], ["spd5118"])

    def test_the_integrated_gpu_says_lpddr(self):
        with _Patched(_chips()), \
                mock.patch("silux.system_deps.module_exists", return_value=True):
            hints = list(PrivilegedMemory._spd_hint((), ["LPDDR5"]))
        self.assertEqual(hints, [])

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
        """No table nor systemd's record in the dump: its integrated GPU says
        LPDDR5, and the page says that's who."""
        page = screens.section("ryzen-ai-max-395", "Memoria")
        self.assertIn(_("spd.nodriver"), page)
        self.assertIn(_("spd.nodriver.soldered.gpu").format(type="LPDDR5"), page)

    def test_a_driver_loaded_is_the_machine_s(self):
        """The Steam Deck's dump has spd5118 loaded and the chip unbound:
        nothing permissions would change."""
        notes = {n.path: n for n in shared_snapshot(EQUIPOS / "custom-apu-0405").notes}
        self.assertEqual(notes["spd"].need, Need.HARDWARE)
        self.assertEqual(notes["spd"].message, _("spd.notrecognized").format(module="spd5118"))


class TestTheAnnex(unittest.TestCase):
    """systemd's record of the firmware goes in a dump and the report's annex
    with only each memory device's type, form, place, size and presence."""

    RECORD = ("E:MEMORY_DEVICE_0_FORM_FACTOR=SODIMM\nE:MEMORY_DEVICE_0_LOCATOR=DIMM 0\n"
              "E:MEMORY_DEVICE_0_TYPE=DDR5\nE:MEMORY_DEVICE_0_SIZE=17179869184\n"
              "E:MEMORY_DEVICE_0_SERIAL_NUMBER=1234ABCD\nE:MEMORY_DEVICE_0_ASSET_TAG=9876\n"
              "E:MEMORY_DEVICE_0_PART_NUMBER=M425R2GA3BB0\nE:MEMORY_DEVICE_0_MANUFACTURER=Samsung\n"
              "E:MEMORY_DEVICE_1_PRESENT=0\nE:MEMORY_DEVICE_1_BANK_LOCATOR=BANK 1\n"
              "E:ID_PRODUCT_UUID=4c4c4544-0000-0000-0000-000000000000\nE:ID_PRODUCT_SERIAL=XYZ\n"
              "E:ID_BOARD_SERIAL=QWE\nE:ID_SYSFS_ATTRIBUTE_MODEL=product_name\n")

    def test_only_the_memory_s_form(self):
        from silux import volcado

        kept, _secrets = volcado._udev_record_kept(self.RECORD)
        self.assertEqual(sorted(line.partition("=")[0] for line in kept.splitlines()),
                         ["E:MEMORY_DEVICE_0_FORM_FACTOR", "E:MEMORY_DEVICE_0_LOCATOR",
                          "E:MEMORY_DEVICE_0_SIZE", "E:MEMORY_DEVICE_0_TYPE",
                          "E:MEMORY_DEVICE_1_PRESENT"])

    def test_the_privacy_checker_stops_anything_else(self):
        from tests.test_comprobar_privacidad import _comprobador

        checker = _comprobador()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "+dmi:id"
            relative = "tests/fixtures/equipos/a/run/udev/data/+dmi:id"
            path.write_text(self.RECORD, encoding="utf-8")
            found = checker._en_un_volcado(path, relative)
            path.write_text("E:MEMORY_DEVICE_0_TYPE=DDR5\nE:MEMORY_DEVICE_1_PRESENT=0\n",
                            encoding="utf-8")
            clean = checker._en_un_volcado(path, relative)
        self.assertTrue(found)
        self.assertIn("MEMORY_DEVICE_0_SERIAL_NUMBER", found[0])
        self.assertEqual(clean, [])


class TestThePlaceAlone(unittest.TestCase):
    """A desktop whose firmware calls its slots «A1» and «B1»: the place
    names no slot, and that alone doesn't make the page say «Soldada». With
    a second proof, another module's SPD read and none for this one, it does
    (the T14's, `test_t14_prueba7`)."""

    def test_the_form_the_bios_gives_and_no_soldered(self):
        import dataclasses

        from tests import pantalla, qt
        from tests.test_nada_en_bruto import _con_permisos
        from tests.test_smbios import _end, _memory_array, _memory_device

        tabla = (_memory_array()
                 + _memory_device(locator="A1", bank="BANK 0")
                 + _memory_device(locator="B1", bank="BANK 1")
                 + _end())
        f = _con_permisos(shared_snapshot(EQUIPOS / "i5-10400"), tabla)
        f = dataclasses.replace(f, spd=())
        self.assertEqual({m.soldered_by for m in f.modules if m.populated}, {"place"})
        qt.app()
        with pantalla.Ventana(f) as ventana:
            ventana.select_section("Memoria")
            formas = [g._values[_("memory.field.form")].full_text()
                      for g in ventana.stack.currentWidget()._slot_grids]
        self.assertEqual(formas, ["DIMM", "DIMM"])


class TestSolderedByItsType(unittest.TestCase):
    """The Steam Deck's table: LPDDR5 declared «Other» in «DIMM 0». The page
    says «Soldada», and its tooltip that the type makes it nearly certain."""

    def test_on_the_page(self):
        import dataclasses

        from tests import pantalla, qt
        from tests.test_nada_en_bruto import _con_permisos
        from tests.test_smbios import _end, _memory_array, _memory_device

        device = bytearray(_memory_device(locator="DIMM 0", bank="BANK 0"))
        device[0x0E] = 0x01          # form factor: Other
        device[0x12] = 0x23          # type: LPDDR5
        f = _con_permisos(shared_snapshot(EQUIPOS / "i5-10400"),
                          _memory_array() + bytes(device) + _end())
        f = dataclasses.replace(f, spd=())
        self.assertEqual([m.soldered_by for m in f.modules if m.populated], ["type"])
        qt.app()
        with pantalla.Ventana(f) as ventana:
            ventana.select_section("Memoria")
            grid = ventana.stack.currentWidget()._slot_grids[0]
            forma = grid._values[_("memory.field.form")]
            self.assertEqual(forma.full_text(), _("memory.form.soldered"))
            self.assertIn(_("memory.tip.soldered.type").format(type="LPDDR5"), forma.toolTip())


if __name__ == "__main__":
    unittest.main()
