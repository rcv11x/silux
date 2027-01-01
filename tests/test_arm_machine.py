"""What Silux says of a machine without CPUID, without DMI or without either.

Every ARM machine here is MADE UP (`tests/made_up_arm.py`): these show that
what the kernel's code says it publishes is read and told well, not what a
real board publishes. The x86 ones are the dumps of real machines.

What decides is what there is, not the architecture:

| Machine | MIDR | DMI | Device tree | Here |
|---|---|---|---|---|
| Raspberry Pi | yes | no | yes | `TestARaspberryPi` |
| An ARM laptop with UEFI | yes | yes | yes | `TestBothTellOfTheMachine` |
| An ARM server started by ACPI | yes | yes | no | `TestAServer` |
| A board the tables don't have | yes | no | yes | `TestABoardNobodyKnows` |
| A RISC-V board | no | no | yes | `TestAnotherArchitecture` |
| big.LITTLE, two and three types | yes | | | `TestCoreTypes` |
| x86 | no | yes | no | `TestX86StaysAsItWas` |
"""

import unittest
from unittest import mock

from silux import cli, features, privacidad, render, report
from silux.i18n import _
from silux.model import Board, Need, to_jsonable
from tests import made_up_arm as made_up
from tests.test_equipos import EQUIPOS, shared_snapshot

DMI = {"sys/class/dmi/id/sys_vendor": "LENOVO\n", "sys/class/dmi/id/product_name": "21N1\n",
       "sys/class/dmi/id/product_version": "ThinkPad T14s Gen 6\n",
       "sys/class/dmi/id/board_vendor": "LENOVO\n", "sys/class/dmi/id/board_name": "21N1CTO1WW\n",
       "sys/class/dmi/id/chassis_type": "10\n"}
# Only here: what a processor without CPUID, or a machine without DMI, adds.
NEW_KEYS = {"midr", "device_tree", "soc", "soc_vendor", "named_by_device_tree", "on_soc"}


def _without_tree(files: dict) -> dict:
    return {name: text for name, text in files.items() if "devicetree" not in name}


def _notes(snapshot) -> dict:
    return {note.path: note for note in snapshot.notes}


def _terminal(snapshot) -> str:
    return cli.dump(snapshot, cli.Style(False))


def _pages(snapshot) -> str:
    from silux.ui import full_report
    from tests import qt

    qt.app()
    return full_report.build(snapshot)


class TestARaspberryPi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = made_up.snapshot(made_up.raspberry_pi())
        cls.pages = _pages(cls.snapshot)
        cls.terminal = _terminal(cls.snapshot)
        cls.report = report.build(privacidad.anonymize(cls.snapshot))
        cls.data = to_jsonable(cls.snapshot)

    def test_the_machine_and_its_soc_in_the_four_places(self):
        self.assertEqual(self.data["board"]["name"], made_up.PI_MODEL)
        self.assertEqual(self.data["board"]["vendor"], "Raspberry Pi Foundation")
        self.assertEqual(self.data["board"]["soc"], "brcm,bcm2837")
        self.assertEqual(self.data["board"]["device_tree"],
                         ["raspberrypi,3-model-b-plus", "brcm,bcm2837"])
        for place, text in (("window", self.pages), ("terminal", self.terminal),
                            ("report", self.report)):
            with self.subTest(place):
                self.assertIn(made_up.PI_MODEL, text)
                self.assertNotIn("Raspberry Pi Raspberry Pi", text)
                self.assertIn("Broadcom BCM2837", text)
                self.assertIn("raspberrypi,3-model-b-plus · brcm,bcm2837", text)

    def test_the_core_by_its_midr_in_the_four_places(self):
        self.assertEqual(self.data["cpu"]["types"][0]["midr"], 0x410FD034)
        self.assertIsNone(self.data["cpu"]["types"][0]["signature"])
        for place, text in (("window", self.pages), ("terminal", self.terminal),
                            ("report", self.report)):
            with self.subTest(place):
                self.assertIn("ARM Cortex-A53 r0p4", text)
                self.assertIn("0x410FD034", text)

    def test_nothing_is_said_that_isnt_true_of_it(self):
        """What it said before: an ARM core can virtualize, there is no BIOS,
        and no permission brings a table there isn't."""
        for place, text in (("window", self.pages), ("terminal", self.terminal),
                            ("report", self.report)):
            for key in ("plat.virt.none", "board.na.secureboot.legacy", "board.firmware.legacy",
                        "board.na.chipset.unknown", "plat.iommu.off", "memory.detail.needsroot"):
                with self.subTest(place, key=key):
                    self.assertNotIn(_(key), text)
        self.assertNotIn("BIOS heredada", self.report)
        self.assertNotIn("DMI de la placa", self.report)
        self.assertNotIn("None", self.pages)

    def test_what_it_doesnt_have_doesnt_apply(self):
        notes = _notes(self.snapshot)
        for path in ("cpu.cpuid", "cpu.power", "cpu.voltage_v", "board", "modules", "spd"):
            with self.subTest(path):
                self.assertIs(notes[path].need, Need.PLATFORM)
                self.assertTrue(render.note_name(notes[path]))
        self.assertEqual(self.snapshot.permission_notes, ())
        self.assertEqual(self.snapshot.driver_hints, ())

    def test_x86s_rows_go(self):
        for key in ("cpu.field.family", "cpu.field.stepping", "cpu.field.signature",
                    "cpu.field.microcode", "cpu.field.package", "cpu.clock.bus"):
            with self.subTest(key):
                self.assertNotIn(f"- {_(key)}: ", self.pages)
                self.assertNotIn(f"  {_(key)} ", self.terminal)

    def test_the_node_of_the_chip_isnt_known_and_isnt_said(self):
        self.assertIsNone(self.snapshot.cpu.types[0].technology)
        for text in (self.pages, self.terminal, self.report):
            self.assertNotIn(" nm", text)

    def test_its_card_is_an_sd_card(self):
        self.assertEqual(self.snapshot.disks[0].kind, "SD")
        for text in (self.pages, self.terminal, self.report):
            self.assertIn(_("storage.kind.sd"), text)
            self.assertNotIn("SSD", text)

    def test_its_graphics_by_their_name_and_off_pci(self):
        gpu = self.snapshot.gpus[0]
        self.assertTrue(gpu.on_soc)
        self.assertEqual((gpu.name, gpu.vendor, gpu.driver, gpu.pci_slot),
                         ("VideoCore IV (V3D 2.1)", "Broadcom", "vc4-drm", None))
        for text in (self.pages, self.terminal, self.report):
            self.assertIn("VideoCore IV (V3D 2.1)", text)
            self.assertNotIn("soc:gpu", text)

    def test_the_short_report_has_no_line_of_dashes(self):
        for line in self.report.split("## Red")[0].splitlines():
            self.assertNotRegex(line, r"(: —|· —)", line)

    def test_nothing_more_is_offered_with_permissions(self):
        """With the helper connected, a Raspberry Pi was offered `modprobe
        msr`, a module only x86 has."""
        from silux.collector import Collector
        from silux.privileged.client import PrivilegedClient

        with made_up.mounted(made_up.raspberry_pi()), \
                mock.patch.object(PrivilegedClient, "connected", return_value=True):
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        self.assertEqual(snapshot.driver_hints, ())
        self.assertIs(_notes(snapshot)["cpu.voltage_v"].need, Need.PLATFORM)
        self.assertIs(_notes(snapshot)["cpu.power"].need, Need.PLATFORM)
        self.assertIs(_notes(snapshot)["modules"].need, Need.PLATFORM)

    def test_caches_without_their_size_are_said(self):
        # A firmware that doesn't give it: the kernel has the levels alone.
        files = made_up.raspberry_pi()
        files = {name: text for name, text in files.items() if not name.endswith("/size")}
        snapshot = made_up.snapshot(files)
        self.assertEqual(snapshot.cpu.types[0].caches, ())
        self.assertIs(_notes(snapshot)["cpu.caches"].need, Need.HARDWARE)
        self.assertIn(_("prov.caches.nosize"), _terminal(snapshot))


class TestBothTellOfTheMachine(unittest.TestCase):
    """An ARM laptop with UEFI: SMBIOS and a device tree."""

    def test_the_dmi_names_it_and_the_tree_adds_the_soc(self):
        files = {**made_up.raspberry_pi(), **DMI, **made_up.device_tree(
            "Lenovo ThinkPad T14s Gen 6", ("lenovo,thinkpad-t14s", "qcom,x1e78100",
                                           "qcom,x1e80100"))}
        board = made_up.snapshot(files).board
        self.assertEqual((board.system_vendor, board.name), ("LENOVO", "21N1CTO1WW"))
        self.assertEqual(board.chassis, "chassis.notebook")
        self.assertFalse(board.named_by_device_tree)
        # The chip's own, and not the family's it comes from, which is next.
        self.assertEqual(board.soc, "qcom,x1e78100")

    def test_its_modules_are_the_tables_to_say(self):
        files = {**made_up.raspberry_pi(), **DMI}
        self.assertIsNot(_notes(made_up.snapshot(files))["modules"].need, Need.PLATFORM)

    def test_the_chassis_from_the_tree_when_no_dmi_says_it(self):
        files = made_up.raspberry_pi()
        files["sys/firmware/devicetree/base/chassis-type"] = "laptop\0"
        self.assertEqual(made_up.snapshot(files).board.chassis, "chassis.laptop")
        files["sys/firmware/devicetree/base/chassis-type"] = "embedded\0"
        self.assertIsNone(made_up.snapshot(files).board.chassis)


class TestAServer(unittest.TestCase):
    """Started by ACPI: DMI, and no device tree."""

    def test_as_any_machine_with_dmi_and_no_super_io_to_look_for(self):
        snapshot = made_up.snapshot({**_without_tree(made_up.raspberry_pi()), **DMI})
        self.assertEqual(snapshot.board.device_tree, ())
        self.assertEqual(snapshot.board.name, "21N1CTO1WW")
        self.assertNotIn("(Super I/O)", [hint.module for hint in snapshot.driver_hints])


class TestABoardNobodyKnows(unittest.TestCase):

    def test_its_own_words_and_no_guess(self):
        files = {**made_up.raspberry_pi(), **made_up.device_tree(
            "Some Board", ("nobody,board", "nobody,chip"))}
        snapshot = made_up.snapshot(files)
        self.assertEqual(snapshot.board.name, "Some Board")
        self.assertIsNone(snapshot.board.vendor)
        self.assertIsNone(snapshot.board.soc)
        self.assertIn("nobody,board · nobody,chip", _terminal(snapshot))
        self.assertNotIn("SoC", _terminal(snapshot).split("Device tree")[0].split("├─")[-1])


class TestWhoMakesTheBoard(unittest.TestCase):
    """The prefix of a device tree's first entry is the board's maker's, but
    where a chip's maker wrote its own for everybody's. The Orange Pi is REAL;
    the other names are MADE UP from Linux 7.4's device trees."""

    def test_an_orange_pi_isnt_rockchips(self):
        board = shared_snapshot(EQUIPOS / "cortex-a76-orange-pi-5-pro").board
        self.assertEqual((board.name, board.vendor), ("Orange Pi 5 Pro", None))
        self.assertEqual((board.soc, board.soc_vendor),
                         ("rockchip,rk3588", "Rockchip Electronics Co., Ltd."))

    def test_the_chips_maker_where_the_name_says_it_too(self):
        for name, entries, maker in (
                ("NVIDIA Jetson AGX Orin Developer Kit",
                 ("nvidia,p3737-0000+p3701-0000", "nvidia,tegra234"), "NVIDIA"),
                ("Rockchip RK3588 EVB1 V10 Board", ("rockchip,rk3588-evb1-v10", "rockchip,rk3588"),
                 "Rockchip Electronics Co., Ltd."),
                # Somebody else's prefix says who it is, whatever the name.
                ("Orange Pi 5", ("xunlong,orangepi-5", "rockchip,rk3588s"),
                 "Shenzhen Xunlong Software CO.,Limited")):
            files = {**made_up.raspberry_pi(), **made_up.device_tree(name, entries)}
            with self.subTest(name):
                self.assertEqual(made_up.snapshot(files).board.vendor, maker)


class TestAnotherArchitecture(unittest.TestCase):

    def test_a_device_tree_isnt_only_arms(self):
        files = {**_without_tree(made_up.raspberry_pi()), **made_up.device_tree(
            "StarFive VisionFive 2 v1.3B",
            ("starfive,visionfive-2-v1.3b", "starfive,jh7110"))}
        files["proc/cpuinfo"] = "processor\t: 0\nhart\t\t: 1\nisa\t\t: rv64imafdc\n"
        snapshot = made_up.snapshot(files, machine="riscv64")
        self.assertEqual(snapshot.board.soc, "starfive,jh7110")
        self.assertIsNone(snapshot.cpu.types[0].midr)
        self.assertIs(_notes(snapshot)["cpu.power"].need, Need.PLATFORM)


class TestCoreTypes(unittest.TestCase):

    def _snapshot(self, cores, capacities):
        files = {**made_up.raspberry_pi(), "proc/cpuinfo": made_up.cpuinfo(cores)}
        files = {name: text for name, text in files.items() if "devices/system/cpu" not in name}
        return made_up.snapshot({**files, **made_up.cpus(cores, capacities)})

    def _types(self, cores, capacities):
        return {t.key: (t.brand.split()[1], t.cpus) for t in
                self._snapshot(cores, capacities).cpu.types}

    def test_the_kernels_capacity_says_which_are_big(self):
        # A Pi-like order and the opposite: by capacity, not by position.
        a55, a76 = made_up.CORTEX_A55, made_up.CORTEX_A76
        self.assertEqual(self._types([a55, a55, a76, a76], [414, 414, 1024, 1024]),
                         {"performance": ("Cortex-A76", (2, 3)),
                          "efficiency": ("Cortex-A55", (0, 1))})

    def test_a_snapdragons_numbers_go_the_other_way(self):
        """Gold is 0x802 and Silver 0x803 (cputype.h, 7.4): by part number the
        small ones came out as the big ones."""
        silver, gold = (0x51, 0x803), (0x51, 0x802)
        self.assertEqual(self._types([silver, silver, gold, gold], [400, 400, 1024, 1024]),
                         {"performance": ("Kryo-3XX-Gold", (2, 3)),
                          "efficiency": ("Kryo-3XX-Silver", (0, 1))})

    def test_without_the_capacity_neither_is_called_big(self):
        cores = [made_up.CORTEX_A55] * 2 + [made_up.CORTEX_A76] * 2
        for capacities in (None, [1024] * 4):
            with self.subTest(capacities):
                snapshot = self._snapshot(cores, capacities)
                self.assertTrue(snapshot.cpu.hybrid)
                self.assertEqual([render.core_type_label(t, True) for t in snapshot.cpu.types],
                                 [_("core.type.named").format(nombre=name)
                                  for name in ("Cortex-A55", "Cortex-A76")])

    def test_three_types_go_by_their_cores_name(self):
        cores = [(0x41, 0xD80)] * 2 + [(0x41, 0xD81)] * 5 + [(0x41, 0xD82)]
        snapshot = self._snapshot(cores, [250] * 2 + [800] * 5 + [1024])
        self.assertEqual(render.cores_by_type(snapshot.cpu),
                         _("home.cores.split").format(
                             nucleos=render.cores(8),
                             tipos="1 Cortex-X4 + 5 Cortex-A720 + 2 Cortex-A520"))


class TestX86StaysAsItWas(unittest.TestCase):

    def test_the_json_has_no_new_key(self):
        for name in ("i5-10400", "5800x3d", "qemu-kvm"):
            data = to_jsonable(shared_snapshot(EQUIPOS / name))
            with self.subTest(name):
                self.assertFalse(NEW_KEYS & set(data["board"]))
                self.assertFalse(any(NEW_KEYS & set(gpu) for gpu in data["gpus"]))
                for cpu_type in data["cpu"]["types"]:
                    self.assertFalse(NEW_KEYS & set(cpu_type))

    def test_no_row_goes(self):
        for name in ("i5-10400", "5800x3d"):
            for cpu_type in shared_snapshot(EQUIPOS / name).cpu.types:
                self.assertEqual(render.rows_it_lacks(cpu_type), frozenset())

    def test_a_legacy_bios_is_still_said(self):
        self.assertTrue(Board(firmware_uefi=False).legacy_bios)
        self.assertTrue(Board().legacy_bios)
        self.assertFalse(Board(firmware_uefi=True).legacy_bios)
        self.assertFalse(Board(device_tree=("a,b",)).legacy_bios)

    def test_an_x86_without_dmi_or_device_tree_keeps_its_note(self):
        # A simple virtual machine or a container's.
        files = {**_without_tree(made_up.raspberry_pi()),
                 "proc/cpuinfo": "processor\t: 0\nvendor_id\t: GenuineIntel\n"}
        notes = _notes(made_up.snapshot(files, machine="x86_64"))
        self.assertEqual(notes["board"].message, _("prov.dmi.none"))
        self.assertIsNot(notes["modules"].need, Need.PLATFORM)
        self.assertNotIn("cpu.cpuid", notes)

    def test_the_architecture_by_its_name(self):
        for name in ("x86_64", "AMD64", "i686"):
            self.assertTrue(features.is_x86(name) and not features.is_arm(name), name)
        for name in ("aarch64", "armv7l"):
            self.assertTrue(features.is_arm(name) and not features.is_x86(name), name)
        self.assertFalse(features.is_x86("riscv64") or features.is_arm("riscv64"))


if __name__ == "__main__":
    unittest.main()
