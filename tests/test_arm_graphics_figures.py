"""How busy a chip's own graphics are, their clock and their heat: each where
its driver publishes it, and nothing of the rest.

The boards are MADE UP, from the kernel's drivers and device trees (Linux
7.4); nothing of this has been seen on a real one but a Raspberry Pi 3's vc4,
which gives none of it. The x86 machines are dumps of real ones.

The cases, each with its test:
- usage worked out between two readings (v3d: a Raspberry Pi 4), and the
  first, which has nothing to subtract;
- a clock and no usage (lima: a Le Potato);
- the clock under another device than the card's (msm: a Snapdragon), and the
  memory's clock beside it, which isn't the graphics';
- a temperature from the board's zones, and the heat holding it back
  (panthor: an RK3588);
- graphics their driver suspends between two frames: not asleep;
- none of it (vc4), and nothing new on an x86.
"""

import pathlib
import tempfile
import unittest

from silux import cli, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import DeviceKind, to_jsonable
from silux.providers import soc_gpu
from silux.settings import Preferences
from tests import made_up_arm as made_up
from tests.made_up_arm import SOC, devfreq
from tests.test_arm_thermal_zones import rk3588
from tests.test_equipos import EQUIPOS, shared_snapshot

TREE = "sys/firmware/devicetree/base"
V3D = f"{SOC}/fec00000.v3d"
OPENGL_V3D = {**made_up.OPENGL, "renderer": "V3D 4.2.14.0", "version": "3.1 Mesa 26.2.8"}
# The kernel's own example (v3d_sysfs.c), its figures cut short.
STATS = """queue\ttimestamp\tjobs\truntime
bin\t239043\t22620\t17438
render\t239043\t22619\t27284
tfu\t239043\t8763\t394
csd\t239043\t3168\t10787
cache_clean\t239043\t6127\t237
"""


def _stats(second: float, render_s: float, csd_s: float = 0.0) -> str:
    now = int(second * 1e9)
    return ("queue\ttimestamp\tjobs\truntime\n"
            f"render\t{now}\t10\t{int(render_s * 1e9)}\ncsd\t{now}\t3\t{int(csd_s * 1e9)}\n")


def _card(device: str, driver: str, number: int, node: str, draws: bool = True) -> dict:
    files = {f"{device}/drm/card{number}/dev": f"226:{number}\n",
             f"{device}/of_node": made_up.Link(f"{TREE}/soc/{node}"),
             f"{device}/driver": made_up.Link(f"sys/bus/platform/drivers/{driver}"),
             f"sys/bus/platform/drivers/{driver}/uevent": "",
             f"{TREE}/soc/{node}/compatible": "x\0"}
    if draws:
        files[f"{device}/drm/renderD{128 + number}/dev"] = "226:128\n"
    return files


def _board(*parts: dict) -> dict:
    files = {name: text for name, text in made_up.le_potato().items()
             if "/drm" not in name and "devfreq" not in name}
    for part in parts:
        files |= part
    return files


def raspberry_pi_4() -> dict:
    """vc4 puts the picture out and v3d draws (bcm2711.dtsi), suspended as it
    is 50 ms after each frame."""
    return _board(_card(V3D, "v3d", 0, "v3d@7ec00000"),
                  _card(f"{SOC}/soc:gpu4", "vc4-drm", 1, "gpu4", draws=False),
                  {f"{V3D}/gpu_stats": _stats(100, 20),
                   f"{V3D}/power/runtime_status": "suspended\n"})


def _figures(files: dict, *changes: dict, opengl: dict = made_up.OPENGL) -> list:
    """A reading of these files, and one more after each change."""
    with made_up.mounted(files, opengl=opengl) as root:
        collector = Collector()
        try:
            found = [collector.snapshot()]
            for change in changes:
                for name, text in change.items():
                    (root / name).write_text(text)
                found.append(collector.snapshot())
        finally:
            collector.close()
    return found


def _working(snapshot):
    return snapshot.gpus[snapshot.working_gpu]


class TestHowBusy(unittest.TestCase):

    def test_what_grew_between_two_readings(self):
        first, second, idle = _figures(
            raspberry_pi_4(), {f"{V3D}/gpu_stats": _stats(102, 20.5)},
            {f"{V3D}/gpu_stats": _stats(103, 20.5)}, opengl=OPENGL_V3D)
        self.assertEqual([_working(s).busy_percent for s in (first, second, idle)],
                         [None, 25.0, 0.0])
        self.assertTrue(_working(first).usage_published)
        self.assertEqual(_working(second).driver, "v3d")

    def test_the_busiest_queue_and_not_their_sum(self):
        before, now = (soc_gpu.queues(_stats(*at)) for at in ((10, 1, 1), (11, 1.8, 1.7)))
        self.assertEqual(soc_gpu.busiest(before, now), 80.0)

    def test_as_the_kernel_writes_it(self):
        found = soc_gpu.queues(STATS)
        self.assertEqual(list(found), ["bin", "render", "tfu", "csd", "cache_clean"])
        self.assertEqual(found["render"], (239043, 27284))
        self.assertIsNone(soc_gpu.busiest({}, found))
        self.assertIsNone(soc_gpu.busiest(found, found))        # no time between them
        self.assertEqual(soc_gpu.queues("something else\n"), {})

    def test_the_page_waits_for_the_second_reading(self):
        """And doesn't say in the meantime that it publishes nothing."""
        from silux.ui.pages.graphics import gives_no_figures

        first, _second = _figures(raspberry_pi_4(), {f"{V3D}/gpu_stats": _stats(101, 20)})
        self.assertFalse(gives_no_figures(_working(first)))


class TestItsClock(unittest.TestCase):

    def test_a_le_potatos_and_no_usage(self):
        snapshot = made_up.snapshot(made_up.le_potato(), opengl=made_up.OPENGL_LIMA)
        gpu = _working(snapshot)
        self.assertEqual((gpu.driver, gpu.name), ("lima", "Mali450"))
        self.assertEqual((gpu.clocks.core_hz, gpu.clocks.core_min_hz, gpu.clocks.core_max_hz),
                         (125_000_000, 125_000_000, 744_000_000))
        self.assertIsNone(gpu.busy_percent)
        self.assertFalse(gpu.usage_published)

    def test_on_a_snapdragon_under_the_gpus_own_device(self):
        """Its card is the display's; the memory's clock is another's."""
        adreno, memory = f"{SOC}/3d00000.gpu", f"{SOC}/dmc"
        files = _board(
            _card(f"{SOC}/ae00000.display-subsystem", "msm_dpu", 0, "display-subsystem@ae00000"),
            devfreq(adreno, 680_000_000, (220_000_000, 680_000_000, 1_250_000_000)),
            devfreq(memory, 1_555_000_000, (547_000_000, 1_555_000_000)),
            {f"{adreno}/of_node": made_up.Link(f"{TREE}/soc/gpu@3d00000"),
             f"{TREE}/soc/gpu@3d00000/compatible": "qcom,adreno\0",
             f"{memory}/of_node": made_up.Link(f"{TREE}/soc/memory-controller"),
             f"{TREE}/soc/memory-controller/compatible": "x\0"})
        gpu = _working(made_up.snapshot(files))
        self.assertEqual((gpu.clocks.core_hz, gpu.clocks.core_max_hz),
                         (680_000_000, 1_250_000_000))

    def test_the_memorys_alone_isnt_the_graphics(self):
        memory = f"{SOC}/dmc"
        files = _board(_card(V3D, "etnaviv", 0, "gpu@fec00000"), devfreq(memory, 800, (800,)),
                       {f"{memory}/of_node": made_up.Link(f"{TREE}/soc/dmc"),
                        f"{TREE}/soc/dmc/compatible": "x\0"})
        self.assertIsNone(_working(made_up.snapshot(files)).clocks.core_hz)


class TestItsHeat(unittest.TestCase):

    def _rk3588(self, state: int):
        mali = f"{SOC}/fb000000.gpu"
        files = {name: text for name, text in rk3588().items()
                 if "/drm" not in name and "d00c0000.gpu/devfreq" not in name
                 and "class/devfreq" not in name}
        files |= _card(mali, "panthor", 1, "gpu@fb000000")
        files |= devfreq(mali, 300_000_000, (300_000_000, 1_000_000_000))
        files[f"{made_up.THERMAL}/cooling_device3/cur_state"] = f"{state}\n"
        return made_up.snapshot(files)

    def test_its_zones_temperature_and_limits(self):
        snapshot = self._rk3588(0)
        gpu = _working(snapshot)
        self.assertEqual((gpu.temp_c, gpu.temp_high_c, gpu.temp_critical_c), (58.0, 85.0, 115.0))
        self.assertIs(gpu.throttled, False)
        mine = {s.label: s.value for s in snapshot.sensors if s.device_kind == DeviceKind.GPU}
        self.assertEqual(mine, {_("gpu.tile.temp"): 58.0, _("sensor.gpucore"): 300.0})

    def test_held_back_by_it(self):
        gpu = _working(self._rk3588(2))
        self.assertEqual((gpu.throttled, gpu.throttle_reasons), (True, (soc_gpu.HEAT,)))


class TestSuspendedBetweenTwoFrames(unittest.TestCase):

    def test_it_isnt_asleep(self):
        """It keeps its name and its figures, and no notice says it sleeps."""
        for files, opengl in ((made_up.le_potato(), made_up.OPENGL_LIMA),
                              (raspberry_pi_4(), OPENGL_V3D)):
            snapshot = made_up.snapshot(files, opengl=opengl)
            gpu = _working(snapshot)
            with self.subTest(gpu.driver):
                self.assertFalse(gpu.suspended)
                self.assertIsNotNone(gpu.name)
                self.assertFalse([n.path for n in snapshot.notes if "asleep" in n.key])


class TestWhereItIsSeen(unittest.TestCase):

    def test_on_its_page_and_on_home(self):
        from silux.ui import full_report
        from tests import qt

        qt.app()
        snapshot = _figures(raspberry_pi_4(), {f"{V3D}/gpu_stats": _stats(102, 20.5)},
                            opengl=OPENGL_V3D)[-1]
        text = full_report.build(snapshot)
        for page in ("nav.home", "nav.graphics"):
            section = text.split(f"\n## {_(page)}\n")[1].split("\n## ")[0]
            self.assertIn("25.0 %", section, page)
        self.assertIn("25.0 %", cli.dump(snapshot, cli.Style(False)))

    def test_only_the_figures_there_are(self):
        from silux.ui.pages.graphics import GpuSection
        from silux.ui.theme import DARK
        from tests import qt

        qt.app()
        gpu = _working(made_up.snapshot(made_up.le_potato(), opengl=made_up.OPENGL_LIMA))
        section = GpuSection(DARK, Preferences())
        section.apply(gpu)
        shown = {name: not getattr(section, name).isHidden() for name in
                 ("tile_usage", "tile_temp", "tile_power", "tile_clock", "no_figures")}
        self.assertEqual(shown, {"tile_usage": False, "tile_temp": False, "tile_power": False,
                                 "tile_clock": True, "no_figures": False})
        qt.close_and_delete(section)

    def test_a_dump_reads_them_again(self):
        with made_up.mounted(made_up.le_potato(), opengl=made_up.OPENGL_LIMA), \
                tempfile.TemporaryDirectory() as tmp:
            folder = volcado.dump("made-up", pathlib.Path(tmp), own={})
            with volcado.mounted(folder):
                collector = Collector()
                self.addCleanup(collector.close)
                gpu = _working(collector.snapshot())
        self.assertEqual((gpu.clocks.core_hz, gpu.clocks.core_max_hz), (125_000_000, 744_000_000))

    def test_nothing_new_on_the_rest(self):
        pi_3 = to_jsonable(made_up.snapshot(made_up.raspberry_pi()))["gpus"][0]
        self.assertIsNone(pi_3["busy_percent"])
        self.assertNotIn("usage_published", pi_3)
        for name in ("5800x3d", "i5-10400"):
            snapshot = shared_snapshot(EQUIPOS / name)
            self.assertNotIn(soc_gpu.SocGraphics.name, snapshot.capabilities)
            for gpu in to_jsonable(snapshot)["gpus"]:
                self.assertNotIn("usage_published", gpu)


if __name__ == "__main__":
    unittest.main()
