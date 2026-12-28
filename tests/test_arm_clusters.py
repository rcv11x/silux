"""An ARM's cores, clusters and caches, by what its kernel publishes.

With a device tree the kernel counts the cores of each cluster from 0
(`parse_cluster`, drivers/base/arch_topology.c, Linux 7.4), and a Snapdragon
of 4 + 3 + 3 cores had «4 cores · 10 threads · SMT».

ONE machine here is real: the Snapdragon X Plus of
`tests/fixtures/equipos/snapdragon-x1p-64-100`. The others are MADE UP
(`tests/made_up_arm.py`) from their device tree in Linux 7.4
(arch/arm64/boot/dts): how many clusters `cpu-map` has, of what cores and with
what `capacity-dmips-mhz`. They prove that Silux reads what that kernel would
write, not that it has been seen on them.
"""

import dataclasses
import unittest
from unittest import mock

from silux import cputest, render
from silux.i18n import _
from silux.ui.pages.caches import CachesPage
from silux.ui.pages.cpu import TypeSection
from tests import made_up_arm as made_up
from tests.test_equipos import EQUIPOS, shared_snapshot

SNAPDRAGON = EQUIPOS / "snapdragon-x1p-64-100"
CPU_MAP = "sys/firmware/devicetree/base/cpus/cpu-map"
ARM, APPLE, AMPERE = 0x41, 0x61, 0xC0
A53, A55, A72, A76 = 0xD03, 0xD05, 0xD08, 0xD0B
# Each machine's clusters, in its kernel's order of CPUs: how many cores, of
# which maker and part, and their capacity. Of `cpu-map` and `cpu@N` in:
MACHINES = {
    # broadcom/bcm2711.dtsi and bcm2712.dtsi: four alike.
    "a Raspberry Pi 4": ((4, ARM, A72, 1024),),
    "a Raspberry Pi 5": ((4, ARM, A76, 1024),),
    # rockchip/rk3588-base.dtsi, rk3576.dtsi and rk3399.dtsi.
    "an RK3588": ((4, ARM, A55, 530), (2, ARM, A76, 1024), (2, ARM, A76, 1024)),
    "an RK3576": ((4, ARM, A53, 485), (4, ARM, A72, 1024)),
    "an RK3399": ((4, ARM, A53, 485), (2, ARM, A72, 1024)),
    # amlogic/meson-gxl.dtsi and meson-g12b.dtsi (S922X), allwinner/
    # sun50i-h6.dtsi: an S905X's and an H6's four have no `cpu-map`.
    "an Amlogic S922X": ((2, ARM, A53, 592), (4, ARM, 0xD09, 1024)),
    "an Allwinner H6": ((4, ARM, A53, 1024),),
    # apple/t8103.dtsi: an M1, Icestorm and Firestorm.
    "an Apple M1": ((4, APPLE, 0x022, 714), (4, APPLE, 0x023, 1024)),
}


def machine(clusters, siblings: bool = True) -> dict:
    """The files of one of `MACHINES`, its cores numbered from 0 in each
    cluster; without `siblings`, as a dump from before they were read."""
    cores = [(maker, part) for count, maker, part, _capacity in clusters for _n in range(count)]
    capacities = [capacity for count, _maker, _part, capacity in clusters for _n in range(count)]
    files = made_up.raspberry_pi() | {
        "proc/cpuinfo": "\n".join(
            f"processor\t: {cpu}\nBogoMIPS\t: 48.00\nFeatures\t: fp asimd\n"
            f"CPU implementer\t: 0x{maker:02x}\nCPU architecture: 8\nCPU variant\t: 0x0\n"
            f"CPU part\t: 0x{part:03x}\nCPU revision\t: 4\n"
            for cpu, (maker, part) in enumerate(cores))}
    files = {name: text for name, text in files.items() if not name.startswith("sys/devices/system/cpu/")}
    files |= made_up.cpus(cores, capacities)
    cpu = 0
    for count, *_rest in clusters:
        for core in range(count):
            files[f"sys/devices/system/cpu/cpu{cpu}/topology/core_id"] = f"{core}\n"
            cpu += 1
    if not siblings:
        files = {name: text for name, text in files.items() if not name.endswith(
            ("/core_cpus_list", "/thread_siblings_list"))}
    return files


class TestEachMachinesCores(unittest.TestCase):
    """Made up, from their device trees."""

    def assert_a_thread_each(self, cpu, total: int) -> None:
        self.assertEqual([sum(kind.cores for kind in cpu.types), sum(kind.threads for kind in cpu.types)],
                         [total, total])
        self.assertFalse(any(kind.smt for kind in cpu.types))
        # Each its own number, where there are clusters too.
        self.assertEqual(len({(one.package_id, one.core_id) for one in cpu.logical}), total)

    def test_as_many_as_there_are(self):
        for name, clusters in MACHINES.items():
            total = sum(count for count, *_rest in clusters)
            for siblings in (True, False):
                with self.subTest(name, siblings=siblings):
                    cpu = made_up.snapshot(machine(clusters, siblings)).cpu
                    self.assert_a_thread_each(cpu, total)

    def test_the_big_ones_apart_from_the_little_ones(self):
        for name, big, little in (("an RK3588", 4, 4), ("an RK3576", 4, 4), ("an RK3399", 2, 4),
                                  ("an Amlogic S922X", 4, 2), ("an Apple M1", 4, 4)):
            with self.subTest(name):
                types = made_up.snapshot(machine(MACHINES[name])).cpu.types
                self.assertEqual([(kind.key, kind.cores) for kind in types],
                                 [("performance", big), ("efficiency", little)])

    def test_two_threads_of_one_core_are_one(self):
        """The ARM with SMT there is (a ThunderX2): the kernel lists them."""
        files = machine(((8, 0x43, 0x0AF, 1024),))
        for cpu in range(8):
            here = f"sys/devices/system/cpu/cpu{cpu}/topology"
            files[f"{here}/core_id"] = f"{cpu % 4}\n"
            files[f"{here}/core_cpus_list"] = files[f"{here}/thread_siblings_list"] = \
                f"{cpu % 4},{cpu % 4 + 4}\n"
        kind = made_up.snapshot(files).cpu.types[0]
        self.assertEqual((kind.cores, kind.threads, kind.smt), (4, 8, True))
        # A kernel before 5.3 has only the older name.
        files = {name: text for name, text in files.items() if not name.endswith("/core_cpus_list")}
        kind = made_up.snapshot(files).cpu.types[0]
        self.assertEqual((kind.cores, kind.threads), (4, 8))

    def test_a_servers_two_sockets(self):
        """An Ampere's, by ACPI's PPTT: `core_id` is the firmware's number."""
        files = machine(((8, AMPERE, 0xAC3, 1024),))
        for cpu in range(8):
            here = f"sys/devices/system/cpu/cpu{cpu}/topology"
            files[f"{here}/physical_package_id"] = f"{36 if cpu < 4 else 3180}\n"
            files[f"{here}/core_id"] = f"{5376 + cpu % 4}\n"
        cpu = made_up.snapshot(files).cpu
        self.assert_a_thread_each(cpu, 8)
        self.assertEqual(cpu.sockets, 2)


    def test_an_older_kernels_clusters_are_not_sockets(self):
        """Before Linux 6.0 `physical_package_id` counted the clusters: an
        RK3588 on its maker's 5.10 had «3 sockets»."""
        for name, clusters in MACHINES.items():
            files, cpu = machine(clusters), 0
            for cluster, (count, *_rest) in enumerate(clusters):
                for core in range(count):
                    files[f"sys/devices/system/cpu/cpu{cpu}/topology/physical_package_id"] = f"{cluster}\n"
                    files[f"{CPU_MAP}/cluster{cluster}/core{core}/cpu"] = b"\0\0\0\1"
                    cpu += 1
            with self.subTest(name):
                found = made_up.snapshot(files).cpu
                self.assertEqual(found.sockets, 1)
                self.assert_a_thread_each(found, cpu)

    def test_the_cores_a_kernel_lists_and_never_starts(self):
        """MADE UP: a Snapdragon X Plus of ten cores with the device tree of
        the one of twelve (qcom/hamoa.dtsi, Linux 7.4). The two it hasn't are
        possible and present, never start (`__cpu_up`, arch/arm64/kernel/smp.c)
        and have no `topology`. Which two they are isn't known: one of each of
        two clusters here. And the same with a device tree of its own."""
        oryon = ((4, 0x51, 0x001, 1024),)
        listed = machine(oryon * 3)
        cpu_dir = "sys/devices/system/cpu"
        for missing in (7, 11):
            listed = {name: text for name, text in listed.items()
                      if not name.startswith(f"{cpu_dir}/cpu{missing}/")}
            listed[f"{cpu_dir}/cpu{missing}/online"] = "0\n"
            listed["proc/cpuinfo"] = "\n\n".join(
                block for block in listed["proc/cpuinfo"].split("\n\n")
                if not block.startswith(f"processor\t: {missing}\n"))
        listed |= {f"{cpu_dir}/possible": "0-11\n", f"{cpu_dir}/present": "0-11\n",
                   f"{cpu_dir}/online": "0-6,8-10\n", f"{cpu_dir}/offline": "7,11\n"}
        its_own = machine(((4, 0x51, 0x001, 1024), *((3, 0x51, 0x001, 1024),) * 2))
        for name, files in (("a tree of twelve", listed), ("its own", its_own)):
            with self.subTest(name):
                cpu = made_up.snapshot(files).cpu
                self.assert_a_thread_each(cpu, 10)
                self.assertEqual(render.cores(cpu.total_cores), render.cores(10))

    def test_a_device_trees_two_sockets(self):
        files = machine(((8, ARM, A72, 1024),))
        for cpu in range(8):
            files[f"sys/devices/system/cpu/cpu{cpu}/topology/physical_package_id"] = f"{cpu // 4}\n"
            files[f"{CPU_MAP}/socket{cpu // 4}/cluster0/core{cpu % 4}/cpu"] = b"\0\0\0\1"
        self.assertEqual(made_up.snapshot(files).cpu.sockets, 2)


# Each cluster's caches in KiB, by the same files: L1 of data and of
# instructions, L2 and whether each core has its own, and the L3 of them all.
# An RK3576's, a Raspberry Pi 4's and a Snapdragon X's give no size.
CACHES = {
    "an RK3588": (((32, 32, 128, True), (64, 64, 512, True), (64, 64, 512, True)), 3072),
    "an RK3399": (((32, 32, 512, False), (32, 48, 1024, False)), None),
    "a Raspberry Pi 5": (((64, 64, 512, True),), 2048),
    "an Amlogic S922X": (((32, 32, 256, False), (64, 64, 1024, False)), None),
    "an Allwinner H6": (((32, 32, 512, False),), None),
    "an Apple M1": (((64, 128, 4096, False), (128, 192, 12288, False)), None),
}


class TestEachMachinesCaches(unittest.TestCase):
    """Made up, from their device trees."""

    def test_each_once_and_shared_by_who_shares_it(self):
        for name, (clusters, l3) in CACHES.items():
            files, first, wanted = machine(MACHINES[name]), 0, {}
            files = {path: text for path, text in files.items() if "/cache/" not in path}
            everyone = f"0-{sum(count for count, *_rest in MACHINES[name]) - 1}"
            for (count, *_rest), (data, code, l2, own) in zip(MACHINES[name], clusters, strict=True):
                cluster = f"{first}-{first + count - 1}"
                for cpu in range(first, first + count):
                    levels = [(1, "Data", data, cpu), (1, "Instruction", code, cpu),
                              (2, "Unified", l2, cpu if own else cluster)]
                    levels += [(3, "Unified", l3, everyone)] if l3 else []
                    for index, (level, kind, size, shared) in enumerate(levels):
                        here = f"sys/devices/system/cpu/cpu{cpu}/cache/index{index}"
                        files |= {f"{here}/level": f"{level}\n", f"{here}/type": f"{kind}\n",
                                  f"{here}/size": f"{size}K\n", f"{here}/shared_cpu_list": f"{shared}\n"}
                        wanted[level, kind, str(shared)] = size << 10
                first += count
            with self.subTest(name):
                types = made_up.snapshot(files).cpu.types
                # The L3 is in each type that shares it, and is one.
                found = {}
                for cache in (cache for kind in types for cache in kind.caches):
                    for cpus in cache.instance_cpus:
                        found[cache.level, cache.kind, cpus] = cache.size_bytes
                self.assertEqual(sum(found.values()), sum(wanted.values()))
                self.assertEqual(len(found), len(wanted))


class TestARealSnapdragon(unittest.TestCase):
    """A Surface Pro 11's Snapdragon X Plus: 4 + 3 + 3 cores."""

    @classmethod
    def setUpClass(cls):
        cls.snapshot = shared_snapshot(SNAPDRAGON)
        cls.cpu = cls.snapshot.cpu

    def test_ten_cores_and_ten_threads(self):
        kind = self.cpu.types[0]
        self.assertEqual((kind.cores, kind.threads, kind.smt), (10, 10, False))
        self.assertEqual([one.core_id for one in self.cpu.logical], list(range(10)))

    def test_wherever_they_are_counted(self):
        """The processor test, its image to share, the machine's card and Home:
        they said «4 cores / 10 threads»."""
        ten = (render.cores(10), render.threads(10))
        said = render.cpu_test_machine(self.cpu)
        self.assertEqual(said, f"Qualcomm Oryon · {' / '.join(ten)}")
        result = cputest.Result(timestamp=1.0, rate=1.0, rays_per_s=2.8e7)
        self.assertEqual(render.cpu_test_share_lines(result, said)[0], said)
        self.assertEqual((self.cpu.total_cores, self.cpu.total_threads), (10, 10))
        self.assertEqual(render.cores_by_type(self.cpu), ten[0])
        # And what is kept with a test, which a report carries.
        self.assertEqual({key: value for key, value in cputest.Watch(self.snapshot).conditions().items()
                          if key in ("cores", "logical")}, {"cores": 10, "logical": 10})

    def test_no_revision_is_said_of_all_its_cores(self):
        """Four are r2p1 and six r1p1: it was «Qualcomm Oryon r2p1»."""
        kind = self.cpu.types[0]
        self.assertEqual(kind.brand, "Qualcomm Oryon")
        self.assertEqual(render.midr(kind), "0x512F0011 (0-3) · 0x511F0011 (4-9)")
        # With one revision, as ever.
        one = dataclasses.replace(kind, midrs=())
        self.assertEqual(render.midr(one), "0x512F0011")

    def test_its_chip_is_its_own_and_not_its_familys(self):
        board = self.snapshot.board
        self.assertEqual(board.device_tree[-2:], ("qcom,x1p64100", "qcom,x1e80100"))
        self.assertEqual(render.soc(board), "Qualcomm Technologies X1P64100")

    def test_its_name_is_the_one_people_know_it_by(self):
        """It was a row of codes the firmware has for its version."""
        board = self.snapshot.board
        self.assertEqual(board.display_name, "Microsoft Surface Pro, 11th Edition")
        self.assertNotIn(board.system_version, render.board_name(board))

    def test_nobody_says_the_heat_didnt_slow_it_down(self):
        """The kernel's three brakes hang from no thermal zone: at 0 they say
        nothing, and in a test its clock went down to 0.85 GHz."""
        self.assertIsNone(self.cpu.heat_brake)

    def test_its_graphics(self):
        gpu, = self.snapshot.gpus
        self.assertEqual((gpu.name, gpu.vendor), ("Adreno X1-85", "Qualcomm"))
        self.assertEqual([(api.name, api.version) for api in gpu.apis],
                         [("Vulkan", "1.4.363"), ("OpenGL", "4.6")])
        # It works in the system's memory: none is its own.
        self.assertIsNone(gpu.memory.total_bytes)
        self.assertEqual(gpu.memory.gtt_total_bytes, 12129927168)

    def test_its_graphics_memory_in_the_terminal(self):
        """The system's, and not a dash for a VRAM it hasn't."""
        from silux import cli

        said = cli.dump(self.snapshot, cli.Style(enabled=False), only=["graphics"])
        self.assertIn(_("gpu.vram.shared.upto").format(total="11.3 GiB"), said)
        self.assertNotIn(_("cli.dump.vram") + " ", said)

    def test_its_graphics_without_their_driver(self):
        """MADE UP from it: an install that brings Mesa's Vulkan by the
        processor and not the Adreno's. Nothing was said of Vulkan."""
        from silux import sysroot, volcado
        from silux.collector import Collector

        with volcado.mounted(SNAPDRAGON):
            answers = sysroot._recorded()["gpuapi"]["consultar"]
            by_the_processor = [{**answers["vulkan"][0], "kind": "CPU", "name": "llvmpipe"}]
            with mock.patch.dict(answers, vulkan=by_the_processor):
                collector = Collector()
                try:
                    snapshot = collector.snapshot()
                finally:
                    collector.close()
        self.assertNotIn("Vulkan", [api.name for api in snapshot.gpus[0].apis])
        note, = (note for note in snapshot.notes if note.path == "gpus.apis.failed")
        self.assertIn("Vulkan", note.message)
        self.assertIn(_("prov.apis.novulkan"), f"{note.hint} {note.detail}")

    def test_its_caches_whose_size_nobody_says(self):
        """Neither a card with nothing in it nor «0 B»; nor where the kernel
        has no `cache` folder, which is the same without a note."""
        from tests import pantalla

        unknown = dataclasses.replace(self.snapshot, notes=tuple(
            note for note in self.snapshot.notes if note.path != "cpu.caches"))
        for snapshot, why in ((self.snapshot, _("prov.caches.nosize")), (unknown, "")):
            with self.subTest(why), pantalla.Ventana(snapshot) as window:
                window.select_section("CPU")
                kind = window.cpu_page.findChildren(TypeSection)[0]
                self.assertTrue(kind._cache_card.isHidden())
                window.select_section("Cachés")
                page = window.findChildren(CachesPage)[0]
                self.assertEqual(page.total.text(), _("caches.total").format(tam=render.DASH))
                self.assertTrue(page.subtitle.text().startswith(why))
                self.assertEqual(bool(page.subtitle.text()), bool(why))
                self.assertTrue(page._map_card.isHidden())

    def test_a_usb_c_port_with_nothing_plugged_in_has_no_current(self):
        self.assertEqual([sensor.key for sensor in self.snapshot.sensors
                          if "ucsi" in sensor.key], [])

    def test_a_probe_it_hasnt_reads_nothing_in_the_terminal(self):
        from silux import cli

        said = cli.sensors_text(self.snapshot, cli.Style(enabled=False))
        self.assertIn("I_RTS1", said)
        self.assertNotIn("273", said)
        self.assertIn(_("cat.temperature"), said)


if __name__ == "__main__":
    unittest.main()
