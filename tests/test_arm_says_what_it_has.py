"""What a Raspberry Pi has is told, what it hasn't isn't, and an x86 says the
same as before.

The first window opened on a real one called its video decoder a camera, said
that a processor without turbo had it switched off, showed four empty charts
and offered a test that doesn't run there. The machine here is MADE UP
(`tests/made_up_arm.py` says which of its files a real one confirmed); the x86
ones are the dumps of real machines.
"""

import unittest
from unittest import mock

from silux import cli, features, privacidad, render, sysroot, updates, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import Need, to_jsonable
from silux.providers import devices
from silux.settings import Preferences
from tests import made_up_arm as made_up
from tests.test_equipos import EQUIPOS, shared_snapshot

ACPI_CPUFREQ = EQUIPOS / "ryzen3-4100-acpi-cpufreq"
RPI_VOLT = f"{made_up.SOC}/soc:firmware/raspberrypi-hwmon/hwmon/hwmon1"


def _snapshot(**files):
    return made_up.snapshot({**made_up.raspberry_pi(), **files})


def _notes(snapshot) -> dict:
    return {note.path: note for note in snapshot.notes}


def _without(files: dict, *words: str) -> dict:
    return {name: text for name, text in files.items() if not any(w in name for w in words)}


def _report(snapshot, native: bool = False) -> str:
    """Every page's text, on a machine where the native tests run or not."""
    from silux.ui import full_report
    from tests import qt

    qt.app()
    with mock.patch.object(features, "native_tests_run_here", return_value=native):
        return full_report.build(snapshot)


def _section(text: str, key: str) -> str:
    return text.split(f"\n## {_(key)}\n")[1].split("\n## ")[0]


def _applied(page, snapshot):
    from tests import qt

    page.resize(900, 700)
    page.show()
    page.apply(snapshot)
    qt.app().processEvents()
    return page


class _WithAPi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = _snapshot()
        cls.text = _report(cls.snapshot)
        cls.terminal = cli.dump(cls.snapshot, cli.Style(False))


class TestTheProcessor(_WithAPi):

    def test_a_switch_with_nothing_behind_is_no_turbo_off(self):
        self.assertIsNone(self.snapshot.cpu.types[0].clocks.turbo_enabled)
        self.assertNotIn(f"- {_('cpu.clock.turbo')}: ", _section(self.text, "nav.cpu"))
        self.assertNotIn(_("cpu.clock.turbo"), self.terminal)

    def test_one_with_frequencies_to_add_is_told(self):
        files = {name: "1500000 \n" if name.endswith("scaling_boost_frequencies") else text
                 for name, text in made_up.raspberry_pi().items()}
        self.assertIs(made_up.snapshot(files).cpu.types[0].clocks.turbo_enabled, False)
        files = {name: "1\n" if name.endswith("cpufreq/boost") else text
                 for name, text in files.items()}
        self.assertIs(made_up.snapshot(files).cpu.types[0].clocks.turbo_enabled, True)

    def test_an_x86s_empty_list_says_nothing(self):
        """acpi-cpufreq leaves it empty on a processor with turbo."""
        from silux.providers import turbo

        self.assertIsNotNone(shared_snapshot(ACPI_CPUFREQ).cpu.types[0].clocks.turbo_enabled)
        with mock.patch.object(turbo, "_switch_of_nothing", return_value=True):
            from silux import volcado
            from silux.collector import Collector
            with volcado.mounted(ACPI_CPUFREQ):
                collector = Collector()
                try:
                    clocks = collector.snapshot().cpu.types[0].clocks
                finally:
                    collector.close()
        self.assertEqual(clocks.turbo_enabled,
                         shared_snapshot(ACPI_CPUFREQ).cpu.types[0].clocks.turbo_enabled)

    def test_x86s_energy_preference_isnt_missed(self):
        sentence = _("cpu.clocks.noepp").format(driver="cpufreq-dt")
        self.assertNotIn(sentence, self.text)
        clocks = shared_snapshot(ACPI_CPUFREQ).cpu.types[0].clocks
        self.assertIn(_("cpu.clocks.noepp").format(driver="acpi-cpufreq"),
                      render.clocks_footnote(clocks))


class TestCameras(_WithAPi):

    def test_a_decoder_and_an_image_processor_are_none(self):
        self.assertEqual(self.snapshot.cameras, ())
        self.assertNotIn("bcm2835-codec", self.text)
        self.assertNotIn("bcm2835-isp", self.text)

    def test_a_real_one_on_the_boards_connector_is(self):
        """By each driver that takes one, beside the decoder and the image
        processor, whose «:capture:» nodes are none."""
        for driver, name, nodes in (("unicam", "unicam-image", 2), ("firmware", "camera0", 1),
                                    ("rp1", "rp1-cfe-csi2_ch0", 3)):
            with self.subTest(driver):
                snapshot = _snapshot(**made_up.video(made_up.CAMERA_NODES[driver]))
                self.assertEqual([(c.name, c.nodes, c.virtual) for c in snapshot.cameras],
                                 [(name, nodes, False)])
                self.assertIn(name, _section(_report(snapshot), "nav.devices"))

    def test_a_newer_udev_says_more_and_changes_nothing(self):
        # systemd 258 on names what a decoder does, too.
        nodes = {node: (device, bus, name, {":": ":video_m2m:mplane:streaming:"}.get(can, can))
                 for node, (device, bus, name, can) in made_up.VIDEO_NODES.items()}
        self.assertEqual(_snapshot(**made_up.video(nodes)).cameras, ())

    def test_without_udevs_word_none_is_said(self):
        self.assertEqual(made_up.snapshot(
            _without(made_up.raspberry_pi(), "run/udev")).cameras, ())

    def test_a_laptops_that_is_on_neither_stays_without_udev(self):
        """An IPU6's is on the `auxiliary` bus, and a container has no udev
        to say what it gives. MADE UP on an x86's dump: none has one."""
        with volcado.mounted(EQUIPOS / "i5-1340p") as root:
            device = root / "sys/devices/pci0000:00/0000:00:05.0/intel_ipu6.isys.40"
            node = device / "video4linux/video40"
            node.mkdir(parents=True)
            (root / "sys/bus/auxiliary").mkdir(parents=True, exist_ok=True)
            (device / "subsystem").symlink_to(root / "sys/bus/auxiliary")
            (node / "name").write_text("Intel IPU6 ISYS Capture 0\n")
            (node / "device").symlink_to(device)
            (root / "sys/class/video4linux").mkdir(parents=True, exist_ok=True)
            (root / "sys/class/video4linux/video40").symlink_to(node)
            cameras = devices.ConnectedDevices._cameras()
        self.assertIn("Intel IPU6 ISYS Capture 0", [c.name for c in cameras])

    def test_those_of_x86_stay(self):
        # On USB, and one made by a program.
        cameras = shared_snapshot(EQUIPOS / "5800x3d").cameras
        self.assertEqual([c.virtual for c in cameras].count(True), 1)
        self.assertTrue([c for c in cameras if not c.virtual])


class TestGraphics(_WithAPi):

    def test_by_the_name_it_is_known_by(self):
        self.assertEqual(self.snapshot.gpus[0].name, "VideoCore IV (V3D 2.1)")
        # Its driver's own stays with the library that says it.
        self.assertEqual(self.snapshot.gpus[0].apis[0].device, "VC4 V3D 2.1")

    def test_another_socs_keeps_its_drivers(self):
        from silux.providers.gpu_apis import _name_on_soc

        for renderer in ("V3D 4.2.14", "Mali-G610 (Panfrost)", "VC4 V3D 2.1 extra", None):
            self.assertEqual(_name_on_soc(renderer), renderer)

    def test_the_page_says_once_that_there_are_no_figures(self):
        section = _section(self.text, "nav.graphics")
        self.assertEqual(section.count(_("gpu.na.onsoc.figures").format(driver="vc4-drm")), 1)
        for key in ("gpu.tile.usage", "gpu.tile.clock", "gpu.tile.temp", "gpu.tile.power"):
            self.assertNotIn(f"{_(key)}: —", section)
        # Nor a second time, engine by engine.
        self.assertNotIn(_("gpu.now.gap").split("{")[0], section)

    def test_an_x86s_engines_are_still_told(self):
        from silux.ui.pages.graphics import gives_no_figures

        for name in ("5800x3d", "ryzen7-5800x-nouveau", "i5-10400"):
            for gpu in shared_snapshot(EQUIPOS / name).gpus:
                self.assertFalse(gives_no_figures(gpu), name)

    def test_home_has_no_empty_card(self):
        import dataclasses

        from silux.ui import theme
        from silux.ui.pages.home import HomePage
        from tests import qt

        app = qt.app()
        page = HomePage(theme.palette_for(app, "light"), Preferences())
        # Nor «calculating» in the first reading, to go with the second.
        for first in (True, False):
            _applied(page, dataclasses.replace(self.snapshot, first_reading=first))
            self.assertTrue(page.gpu.isHidden(), first)
        _applied(page, shared_snapshot(EQUIPOS / "5800x3d"))
        self.assertFalse(page.gpu.isHidden())
        qt.close_and_delete(page)
        self.assertIn("VideoCore IV (V3D 2.1)", _section(self.text, "nav.home"))

    def test_a_card_that_gives_figures_keeps_its_tiles(self):
        from silux.ui import theme
        from silux.ui.pages.graphics import GraphicsPage
        from tests import qt

        app = qt.app()
        page = GraphicsPage(theme.palette_for(app, "light"), Preferences())
        section = _applied(page, shared_snapshot(EQUIPOS / "5800x3d"))._sections[0]
        self.assertFalse(section.tiles_row.isHidden())
        self.assertTrue(section.no_figures.isHidden())
        section = _applied(page, self.snapshot)._sections[0]
        self.assertTrue(section.tiles_row.isHidden())
        self.assertFalse(section.no_figures.isHidden())
        # The same section, reused for a card that has them.
        section = _applied(page, shared_snapshot(EQUIPOS / "5800x3d"))._sections[0]
        self.assertFalse(section.tiles_row.isHidden())
        self.assertTrue(section.no_figures.isHidden())
        qt.close_and_delete(page)

    def test_without_vaapi_as_every_one_of_its_kind(self):
        notes = _notes(self.snapshot)
        self.assertNotIn("gpus.apis.failed", notes)
        self.assertEqual(notes["gpus.apis.vaapi"].key, "prov.apis.novaapi")
        self.assertIn(_("prov.apis.novaapi.onsoc"), notes["gpus.apis.vaapi"].message)
        self.assertNotIn(_("prov.apis.failed.title"), self.text)

    def test_without_vulkan_even_if_the_processor_draws_it(self):
        """A real one's answer: Mesa's software Vulkan, which isn't the
        card's. Nothing was said of Vulkan, while OpenCL and VA-API had
        their why."""
        software = {"kind": "CPU", "name": "llvmpipe (LLVM 19.1.7, 128 bits)", "device_id": 0,
                    "vendor_id": 65541, "driver_name": "llvmpipe", "api_version": "1.4.354",
                    "driver_version": 109060104, "device_memory_bytes": 948940800}
        for vulkan in ([software], []):
            with self.subTest(vulkan), made_up.mounted(made_up.raspberry_pi()):
                with mock.patch.dict(sysroot._recorded()["gpuapi"]["consultar"], vulkan=vulkan):
                    collector = Collector()
                    snapshot = collector.snapshot()
                    collector.close()
                note = _notes(snapshot)["gpus.apis.vulkan"]
                self.assertEqual(note.message, _("prov.apis.novulkan.onsoc"))
                self.assertNotIn("gpus.apis.failed", _notes(snapshot))
                section = _section(_report(snapshot), "nav.graphics")
                self.assertEqual(section.count(_("prov.apis.novulkan.onsoc")), 1)
                self.assertNotIn("llvmpipe", section)
                # With OpenCL's and VA-API's whys, folded: it asks for nothing.
                self.assertIn(f"\n* {_('prov.apis.novulkan.onsoc')}\n", section)
                self.assertNotIn(_("prov.apis.absent.title"), section)

    def test_a_card_with_vulkan_isnt_said_to_have_none(self):
        from silux.providers import gpu_apis

        with mock.patch.object(gpu_apis, "_renders", return_value=True):
            for drivers, nobody in ((["vc4-drm"], True), (["v3d"], False), (["panfrost"], False),
                                    (["i915"], False), (["vc4-drm", "amdgpu"], False), ([], False)):
                with self.subTest(drivers):
                    cards = [{"driver": driver} for driver in drivers]
                    self.assertEqual(gpu_apis._nobody_makes_vulkan(cards), nobody)

    def test_vaapi_failing_on_a_card_that_has_it_is_a_fault(self):
        from silux.providers.gpu_apis import _without_vaapi

        for driver, on_soc, without in (("amdgpu", False, False), ("i915", False, False),
                                        ("nouveau", False, False), ("nouveau", True, False),
                                        ("nvidia", False, True), ("panfrost", True, True)):
            with self.subTest(driver, on_soc=on_soc):
                self.assertEqual(_without_vaapi({"driver": driver, "on_soc": on_soc}), without)


class TestGraphicsInTwoParts(unittest.TestCase):
    """A SoC whose picture and whose drawing are two devices, as on Amlogic's,
    Rockchip's and a Raspberry Pi 4 or 5: a Le Potato, made up."""

    def _of(self, files: dict):
        return made_up.snapshot(files, opengl=made_up.OPENGL_LIMA)

    def _swapped(self) -> dict:
        """The same, with lima's device first: the order isn't fixed."""
        order = {f"{made_up.VPU}/drm/card0": f"{made_up.VPU}/drm/card1",
                 f"{made_up.MALI}/drm/card1": f"{made_up.MALI}/drm/card0"}
        return {next((name.replace(a, b) for a, b in order.items() if name.startswith(a)), name):
                text for name, text in made_up.le_potato().items()}

    def test_the_name_is_the_ones_that_draws(self):
        for order, files in (("picture first", made_up.le_potato()),
                             ("drawing first", self._swapped())):
            with self.subTest(order):
                snapshot = self._of(files)
                found = {gpu.driver: (gpu.name, gpu.display_only, bool(gpu.apis))
                         for gpu in snapshot.gpus}
                self.assertEqual(found, {"meson-drm": (None, True, False),
                                         "lima": ("Mali450", False, True)})
                self.assertEqual(snapshot.gpus[snapshot.working_gpu].driver, "lima")

    def test_each_part_says_what_it_is(self):
        text = _report(self._of(made_up.le_potato()))
        self.assertIn(f"{_('home.card.gpu')}: Mali450\n", _section(text, "nav.home"))
        section = _section(text, "nav.graphics")
        self.assertIn(f"### {_('gpu.unnamed.display')}", section)
        self.assertEqual(section.count(_("gpu.na.onsoc.display")), 1)
        self.assertNotIn(f"{_('gpu.field.driverver')}: {render.DASH}", section)
        # The one that draws gives its clock: it isn't said to give nothing.
        self.assertNotIn(_("gpu.na.onsoc.figures").format(driver="lima"), section)
        self.assertIn("125 MHz", section)

    def test_only_the_picture_with_the_other_driver_not_loaded(self):
        files = _without(made_up.le_potato(), "d00c0000.gpu/drm")
        snapshot = made_up.snapshot(files, opengl={"renderer": "llvmpipe (LLVM 19.1.7, 128 bits)",
                                                   "vendor": "Mesa", "version": "4.5 Mesa 26.2.8"})
        self.assertEqual([(g.driver, g.name, g.display_only) for g in snapshot.gpus],
                         [("meson-drm", None, True)])
        self.assertIn(_("gpu.unnamed.display"), _section(_report(snapshot), "nav.home"))

    def test_a_pi_3_is_one_part(self):
        self.assertFalse(_snapshot().gpus[0].display_only)

    def test_no_card_of_x86_is_one(self):
        for name in ("5800x3d", "i5-10400", "qemu-kvm", "ryzen7-5800x-nouveau"):
            for gpu in to_jsonable(shared_snapshot(EQUIPOS / name))["gpus"]:
                self.assertNotIn("display_only", gpu)


class TestALePotato(unittest.TestCase):
    """Made up from its device tree: that nothing false is said of it, not
    that a real one says this."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = made_up.snapshot(made_up.le_potato(), opengl=made_up.OPENGL_LIMA)
        cls.text = _report(cls.snapshot)

    def test_the_machine_and_its_chip(self):
        self.assertEqual(self.snapshot.board.name, "Libre Computer AML-S905X-CC")
        self.assertEqual(render.soc(self.snapshot.board), "Amlogic S905X")
        self.assertIn("Amlogic S905X · ARM Cortex-A53 r0p4", _section(self.text, "nav.home"))

    def test_nothing_of_a_raspberry_pis(self):
        self.assertIsNone(self.snapshot.supply)
        for word in ("Raspberry", "Broadcom", "VideoCore", _("supply.ok")):
            self.assertNotIn(word, self.text)
        self.assertEqual(self.snapshot.cameras, ())

    def test_no_dash_and_nothing_false_about_its_processor(self):
        section = _section(self.text, "nav.cpu")
        self.assertIn("scpi-cpufreq", section)
        for key in ("cpu.clock.base", "cpu.field.voltage", "cpu.clock.turbo"):
            self.assertNotIn(f"- {_(key)}: ", section)

    def test_started_by_uefi_with_smbios(self):
        """Libre Computer's own firmware is a U-Boot with UEFI, and U-Boot can
        make an SMBIOS table: named by it, and the chip by the tree."""
        files = {**made_up.le_potato(), "sys/class/dmi/id/sys_vendor": "libre-computer\n",
                 "sys/class/dmi/id/product_name": "aml-s905x-cc\n"}
        board = made_up.snapshot(files).board
        self.assertEqual((board.system_name, board.soc), ("aml-s905x-cc", "amlogic,s905x"))
        self.assertFalse(board.named_by_device_tree)


class TestMemoryAndBoard(_WithAPi):

    def test_what_there_is_comes_first(self):
        board = _section(self.text, "nav.board")
        self.assertLess(board.index("Device tree: "), board.index(_("prov.devicetree.nodmi")))
        self.assertNotIn(_("note.platform"), board)
        memory = _section(self.text, "nav.memory")
        self.assertNotIn(_("note.platform"), memory)
        for key in ("prov.devicetree.nomodules", "prov.devicetree.nospd"):
            self.assertIn(_(key), memory)

    def test_a_dump_of_x86_has_no_such_line(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        for note in snapshot.notes:
            self.assertFalse(render.is_absent_by_design(note, snapshot.board), note.path)

    def test_the_memory_test_is_offered_only_where_it_runs(self):
        self.assertNotIn(_("memory.lasttest.none"), _section(self.text, "nav.memory"))
        self.assertIn(_("memory.lasttest.none"),
                      _section(_report(self.snapshot, native=True), "nav.memory"))


class TestNoDashOfWhatIsToldApart(_WithAPi):

    def test_the_processors_base_and_voltage(self):
        section = _section(self.text, "nav.cpu")
        for key, note in (("cpu.clock.base", "cpu.clocks.base_hz"),
                          ("cpu.field.voltage", "cpu.voltage_v")):
            self.assertNotIn(f"- {_(key)}: —", section)
            # Their why stays, on the line of what can't be read.
            self.assertIn(f"{_(key)}: {_notes(self.snapshot)[note].message}", section)
            self.assertNotRegex(self.terminal, rf"(?m)^\W*{_(key)}\s+—")

    def test_a_voltage_there_is_is_shown(self):
        import dataclasses

        cpu_type = dataclasses.replace(self.snapshot.cpu.types[0], voltage_v=1.2)
        self.assertNotIn("cpu.field.voltage", render.rows_it_lacks(cpu_type))

    def test_an_x86_keeps_its_dashes(self):
        for name in ("5800x3d", "i5-10400"):
            for cpu_type in shared_snapshot(EQUIPOS / name).cpu.types:
                self.assertEqual(render.rows_it_lacks(cpu_type), frozenset())

    def _boot(self, snapshot):
        from silux.ui import theme
        from silux.ui.pages.system import SystemPage
        from tests import qt

        app = qt.app()
        page = _applied(SystemPage(theme.palette_for(app, "light"), Preferences()), snapshot)
        self.addCleanup(qt.close_and_delete, page)
        rows = [page.boot.value_label(_(key)) for key in ("sys.boot.phase.firmware",
                                                    "sys.boot.phase.loader")]
        return [row.text() for row in rows if not row.isHidden()], page.boot_foot.isHidden()

    def test_how_long_the_firmware_and_the_loader_take(self):
        self.assertEqual(self._boot(self.snapshot), ([], False))
        # An x86 whose loader doesn't say it: its two dashes, as before.
        self.assertEqual(self._boot(shared_snapshot(EQUIPOS / "core2-e7400")),
                         ([render.DASH] * 2, True))


class TestTheLastTwoDashes(_WithAPi):
    """What the processor draws, which nothing on an ARM counts, and the
    firmware of a card, which the kernel does give."""

    def _panel(self, snapshot):
        from silux.ui import theme
        from silux.ui.pages.cputest import CoresPanel
        from tests import qt

        panel = CoresPanel(theme.palette_for(qt.app(), "light"), Preferences())
        self.addCleanup(qt.close_and_delete, panel)
        panel.apply(snapshot)
        return panel

    def test_no_power_beside_the_clock_and_the_temperature(self):
        self.assertTrue(self._panel(self.snapshot).package_power.isHidden())

    def test_an_x86_without_it_keeps_its_dash(self):
        for name in ("5800x3d", "core2-e7400"):
            snapshot = shared_snapshot(EQUIPOS / name)
            with self.subTest(name):
                self.assertFalse(self._panel(snapshot).package_power.isHidden())

    def test_an_sd_cards_firmware(self):
        self.assertEqual(self.snapshot.disks[0].firmware, "6")
        self.assertIn(f"- {_('storage.field.firmware')}: 6", _section(self.text, "nav.storage"))

    def test_an_sd_card_isnt_said_to_be_maybe_an_emmc(self):
        self.assertEqual(self.snapshot.disks[0].kind, "SD")
        section = _section(self.text, "nav.storage")
        self.assertIn(_("disk.health.mmc.sd"), section)
        self.assertNotIn(_("disk.health.mmc.text"), section)

    def test_an_emmcs_eight_bytes_and_what_isnt_a_number(self):
        card = f"{made_up.SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa"
        for raw, said in (("0x0d00000000000000", "0x0d"), ("0x4131323334000000", "0x4131323334"),
                          ("0x0", "0"), ("0x0000000000000000", None), ("nothing", None)):
            with self.subTest(raw):
                disk = _snapshot(**{f"{card}/fwrev": raw + "\n"}).disks[0]
                self.assertEqual(disk.firmware, said)

    def test_a_reader_no_device_tree_describes_says_what_it_said(self):
        files = _without(made_up.raspberry_pi(), "mmc@7e202000")
        self.assertIsNone(made_up.snapshot(files).disks[0].firmware)


class TestTheProcessorsTest(unittest.TestCase):

    def test_its_picture_says_it_doesnt_run_here(self):
        import os

        uname = os.uname()
        for machine, native, said in (
                ("armv7l", False, _("cputest.teaser.notyet").format(architecture="ARM")),
                ("aarch64", True, _("cputest.teaser")),
                ("riscv64", False, _("cputest.teaser.notyet").format(architecture="riscv64")),
                ("x86_64", True, _("cputest.teaser"))):
            with self.subTest(machine), \
                    mock.patch.object(features, "native_tests_run_here", return_value=native), \
                    mock.patch("os.uname", return_value=os.uname_result(
                        (*uname[:4], machine))):
                self.assertEqual(render.cpu_test_teaser(), said)

    def test_the_page_paints_it(self):
        from silux.ui import theme
        from silux.ui.pages.cputest import CpuTestSection
        from tests import qt

        app = qt.app()
        with mock.patch.object(render, "cpu_test_teaser", return_value="not here"):
            page = CpuTestSection(theme.palette_for(app, "light"), Preferences())
        self.addCleanup(qt.close_and_delete, page)
        self.assertEqual(page.view._teaser_text, "not here")


class TestNames(_WithAPi):

    def test_home_says_the_chip_too(self):
        home = _section(self.text, "nav.home")
        self.assertIn(f"{_('home.card.cpu')}: Broadcom BCM2837 · ARM Cortex-A53 r0p4", home)
        self.assertNotIn("Broadcom", _section(_report(
            shared_snapshot(EQUIPOS / "i5-10400"), native=True), "nav.home"))

    def test_the_soc_as_its_maker_writes_it(self):
        for text in (self.text, self.terminal):
            self.assertIn("Broadcom BCM2837", text)

    def test_only_where_its_known(self):
        board = self.snapshot.board
        for soc, written in (("rockchip,rk3588", "RK3588"), ("rockchip,rk3588s", "RK3588S"),
                             ("amlogic,a311d2", "A311D2"), ("amlogic,meson-gxl", "meson-gxl"),
                             ("qcom,x1p64100", "X1P64100"), ("qcom,sm8550", "sm8550"),
                             ("brcm,bcm2712-d0", "bcm2712-d0")):
            import dataclasses
            self.assertTrue(render.soc(dataclasses.replace(board, soc=soc)).endswith(written), soc)

    def test_the_processors_temperature_is_called_so(self):
        sensor = next(s for s in self.snapshot.sensors if s.chip == "cpu_thermal")
        self.assertEqual((sensor.key, sensor.label), ("cpu_thermal/temp1", _("sensor.cpu")))

    def test_the_sd_cards_maker(self):
        self.assertEqual(self.snapshot.disks[0].vendor, "SanDisk")
        card = f"{made_up.SOC}/3f202000.mmc/mmc_host/mmc0/mmc0:aaaa"
        for name, files in (
                ("one the kernel doesn't name", {f"{card}/manfid": "0x000027\n"}),
                ("the number with another's letters", {f"{card}/oemid": "0x5048\n"})):
            with self.subTest(name):
                self.assertIsNone(_snapshot(**files).disks[0].vendor)

    def test_a_card_in_an_x86s_reader_is_as_it_was(self):
        files = _without(made_up.raspberry_pi(), "mmc@7e202000")
        self.assertIsNone(made_up.snapshot(files).disks[0].vendor)


class TestTheSupply(unittest.TestCase):
    """What `in0_lcrit_alarm` reads is as the kernel's code says, not seen on
    a real board."""

    def _readings(self, *alarms):
        from silux.collector import Collector

        with made_up.mounted(made_up.raspberry_pi()) as root:
            collector = Collector()
            try:
                for alarm in alarms:
                    (root / RPI_VOLT / "in0_lcrit_alarm").write_text(f"{alarm}\n")
                    snapshot = collector.snapshot()
            finally:
                collector.close()
        return snapshot

    def test_in_the_four_places(self):
        for alarms, key, short in (((0, 0), "supply.ok", False), ((0, 1), "supply.low", True),
                                   ((1, 0), "supply.seen", True)):
            snapshot = self._readings(*alarms)
            with self.subTest(key):
                self.assertEqual(to_jsonable(snapshot)["supply"],
                                 {"low": bool(alarms[-1]), "seen": short})
                for text in (cli.sensors_text(snapshot, cli.Style(False)),
                             _section(_report(snapshot), "nav.sensors")):
                    self.assertIn(_(key), text)
                    self.assertEqual(_("supply.hint") in text, short)

    def test_where_nothing_says_it_nothing_is_said(self):
        without = made_up.snapshot(_without(made_up.raspberry_pi(), "in0_lcrit_alarm"))
        for snapshot in (without, shared_snapshot(EQUIPOS / "5800x3d")):
            self.assertIsNone(snapshot.supply)
            self.assertNotIn("supply", to_jsonable(snapshot))
            self.assertNotIn(_("supply.ok"), cli.sensors_text(snapshot, cli.Style(False)))


class TestATrialBuild(unittest.TestCase):

    def _page(self, trial: bool, chosen: bool = True):
        from silux.ui.pages.settings import SettingsPage
        from tests import qt

        qt.app()
        with mock.patch.object(updates, "is_trial", return_value=trial):
            page = SettingsPage(Preferences(check_updates=chosen))
        self.addCleanup(qt.close_and_delete, page)
        return page

    def test_it_looks_for_no_updates_and_says_so(self):
        page = self._page(trial=True)
        self.assertFalse(page.check_updates.isChecked() or page.check_updates.isEnabled())
        self.assertFalse(page.update_now.isEnabled())
        self.assertEqual(page.update_status.text(), _("updates.trial"))
        page.set_update_status("")
        self.assertFalse(page.update_now.isEnabled())

    def test_what_was_chosen_is_kept(self):
        """The settings are shared with the Silux that does update itself."""
        for chosen in (True, False):
            self.assertIs(self._page(trial=True, chosen=chosen).current().check_updates, chosen)

    def test_any_other_is_as_it_was(self):
        page = self._page(trial=False)
        self.assertTrue(page.check_updates.isChecked() and page.check_updates.isEnabled())
        self.assertTrue(page.update_now.isEnabled())

    def test_its_report_says_the_same(self):
        import dataclasses

        from silux import report
        from silux.model import UpdateCheck

        snapshot = dataclasses.replace(shared_snapshot(EQUIPOS / "i5-10400"),
                                       update_check=UpdateCheck(at_start=False, runs="trial"))
        text = report.build(privacidad.anonymize(snapshot))
        self.assertIn(_("updates.trial"), text)
        self.assertNotIn(_("report.diag.updates.runs.source"), text)


class TestAVirtualMachine(unittest.TestCase):

    def _snapshot(self, maker: str, product: str, tree: bool = False):
        files = made_up.raspberry_pi()
        files = files if tree else {name: text for name, text in files.items()
                                    if "devicetree" not in name}
        return made_up.snapshot({**files, "sys/class/dmi/id/sys_vendor": maker + "\n",
                                 "sys/class/dmi/id/product_name": product + "\n"})

    def test_by_the_machine_it_makes_up(self):
        # The first, as GitHub's arm64 runner says it.
        for maker, product, name in (
                ("Microsoft Corporation", "Virtual Machine", "Hyper-V"),
                ("QEMU", "QEMU Virtual Machine", "QEMU"),
                ("Amazon EC2", "m7g.large", "Amazon EC2")):
            with self.subTest(maker):
                snapshot = self._snapshot(maker, product)
                self.assertTrue(snapshot.cpu.in_virtual_machine)
                self.assertEqual(snapshot.cpu.types[0].hypervisor, name)
                self.assertFalse({"modules", "spd", "cpu.voltage_v"} & set(_notes(snapshot)))

    def test_by_qemus_device_tree(self):
        files = {**made_up.raspberry_pi(), **made_up.device_tree(
            "linux,dummy-virt", ("linux,dummy-virt",))}
        self.assertEqual(made_up.snapshot(files).cpu.types[0].hypervisor, "QEMU")

    def test_a_real_machine_isnt_one(self):
        for maker, product in (("Microsoft Corporation", "Surface Pro, 11th Edition"),
                               ("Amazon EC2", "m7g.metal"), ("LENOVO", "21N1")):
            with self.subTest(product):
                self.assertFalse(self._snapshot(maker, product).cpu.in_virtual_machine)
        self.assertFalse(_snapshot().cpu.in_virtual_machine)


class TestTheNoteOfAnX86StaysANotice(unittest.TestCase):

    def test_what_doesnt_apply_there_isnt_folded(self):
        from silux.model import Board, Note

        note = Note(path="spd", need=Need.PLATFORM, message="", hint="")
        self.assertFalse(render.is_absent_by_design(note, Board(name="B650")))
        self.assertTrue(render.is_absent_by_design(note, Board(named_by_device_tree=True)))


if __name__ == "__main__":
    unittest.main()
