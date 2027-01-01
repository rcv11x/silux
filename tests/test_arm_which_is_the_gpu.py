"""A chip's own graphics told from what sits beside them in /sys/class/drm.

Rockchip's kernel gives an RK3588 three DRM cards, each with a render node:
what puts the picture out (`rockchip-drm`), its neural processor (RKNPU) and
its graphics (panthor). Home listed three graphics cards, and the libraries'
answers went to the first or to none.

The Orange Pi 5 Pro is REAL (`cortex-a76-orange-pi-5-pro`). The others are
MADE UP from it, and say so.

The cases:
- the three cards, in the order of the real one and in any other;
- what puts the picture out, where nothing else draws: still the graphics,
  with the chip's without a driver (made up) or on a Snapdragon (real);
- an NPU alone, which leaves no graphics;
- a second card of the chip that puts out no picture: not hidden;
- a graphics card in the slot of a board with an NPU.
x86 has no device tree, so nothing of this is asked of its cards: its dumps'
references don't change.
"""

import itertools
import unittest

from silux import render
from silux.i18n import _
from silux.model import DeviceKind, Need
from tests import made_up_arm as made_up
from tests import screens
from tests.made_up_arm import SOC
from tests.test_arm_graphics_figures import TREE, _board, _card
from tests.test_equipos import EQUIPOS, shared_snapshot

BOARD = "cortex-a76-orange-pi-5-pro"
OPENGL = {**made_up.OPENGL, "renderer": "Mali-G610 MC4 (Panfrost)", "vendor": "Mesa",
          "version": "3.1 Mesa 26.3.3"}
# Each card's node in the device tree, and its driver.
SCREEN = ("display-subsystem", "rockchip-drm")
NPU = ("npu@fdab0000", "RKNPU")
MALI = ("gpu-panthor@fb000000", "panthor")


def _cards(*which: tuple[str, str]) -> dict:
    """MADE UP: these cards, in this order, all with a render node, and a
    monitor on the one that puts the picture out."""
    parts = []
    for number, (node, driver) in enumerate(which):
        device = f"{SOC}/{node.replace('@', '.')}"
        parts.append(_card(device, driver, number, node))
        if (node, driver) == SCREEN:
            parts.append({f"{device}/drm/card{number}/card{number}-HDMI-A-1/status": "connected\n"})
    return _board(*parts)


def _found(snapshot) -> dict:
    return {gpu.driver: gpu.display_only for gpu in snapshot.gpus}


class TestTheRealOne(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.snapshot = shared_snapshot(EQUIPOS / BOARD)
        cls.gpu = cls.snapshot.gpus[cls.snapshot.working_gpu]

    def test_one_draws_one_puts_the_picture_out_and_the_npu_is_none(self):
        self.assertEqual(_found(self.snapshot), {"rockchip-drm": True, "panthor": False})
        self.assertEqual(self.gpu.driver, "panthor")

    def test_home_has_one(self):
        drawing = render.cards_that_draw(self.snapshot.gpus)
        self.assertEqual([render.gpu_name(gpu) for gpu in drawing], ["Mali-G610 MC4"])
        self.assertIn(f"{_('home.card.gpu')}: Mali-G610 MC4\n",
                      screens.section(BOARD, _("nav.home")))

    def test_what_the_libraries_say_is_the_gpus(self):
        """Vulkan had answered, and was nobody's: three cards «drew»."""
        self.assertEqual({api.name: api.version for api in self.gpu.apis},
                         {"Vulkan": "1.4.363", "OpenGL": "3.1"})
        self.assertEqual((self.gpu.vendor, self.gpu.driver_version), ("ARM Ltd.", "26.3.3"))

    def test_its_clock_and_its_heat_are_its_own(self):
        self.assertEqual((self.gpu.clocks.core_hz, self.gpu.clocks.core_max_hz),
                         (200_000_000, 1_000_000_000))
        self.assertIsNotNone(self.gpu.temp_c)
        theirs = {sensor.device for sensor in self.snapshot.sensors
                  if sensor.device_kind == DeviceKind.GPU}
        self.assertEqual(theirs, {"Mali-G610 MC4"})

    def test_the_monitor_stays_where_its_cable_is(self):
        screen, = (gpu for gpu in self.snapshot.gpus if gpu.display_only)
        self.assertEqual([out.connector for out in screen.displays if out.connected], ["HDMI-A-1"])

    def test_the_npu_keeps_its_temperature(self):
        self.assertIn("NPU", {sensor.label for sensor in self.snapshot.sensors})
        self.assertNotIn("RKNPU", screens.section(BOARD, _("nav.graphics")))


class TestMadeUp(unittest.TestCase):

    def test_in_any_order(self):
        for order in itertools.permutations((SCREEN, NPU, MALI)):
            snapshot = made_up.snapshot(_cards(*order), opengl=OPENGL)
            with self.subTest([driver for _node, driver in order]):
                self.assertEqual(_found(snapshot), {"rockchip-drm": True, "panthor": False})
                gpu = snapshot.gpus[snapshot.working_gpu]
                self.assertEqual((gpu.driver, [api.name for api in gpu.apis]),
                                 ("panthor", ["OpenGL"]))

    def test_the_screens_card_is_the_graphics_where_nothing_else_draws(self):
        """A chip whose GPU has no driver in the kernel."""
        for cards in ((SCREEN,), (SCREEN, NPU)):
            snapshot = made_up.snapshot(_cards(*cards), opengl=OPENGL)
            with self.subTest(len(cards)):
                self.assertEqual(_found(snapshot), {"rockchip-drm": False})

    def test_an_npu_alone_is_no_graphics(self):
        snapshot = made_up.snapshot(_cards(NPU), opengl=OPENGL)
        self.assertEqual(snapshot.gpus, ())
        self.assertIn(("gpus", Need.DRIVER), [(note.path, note.need) for note in snapshot.notes])

    def test_an_npu_by_what_it_is_compatible_with(self):
        """Whatever its node is called; and a word with those letters in it is
        none."""
        node = "accelerator@fdab0000"
        for compatible, left in (("rockchip,rk3588-rknpu\0", 0), ("maker,chip-npu\0", 0),
                                 ("maker,input-gpu\0", 1)):
            files = _cards((node, "someone")) | {f"{TREE}/soc/{node}/compatible": compatible}
            with self.subTest(compatible):
                self.assertEqual(len(made_up.snapshot(files, opengl=OPENGL).gpus), left)

    def test_another_card_of_the_chip_with_no_outputs_isnt_hidden(self):
        """Nothing says what it is: better listed than lost."""
        snapshot = made_up.snapshot(_cards(MALI, ("video@fd000000", "someone")), opengl=OPENGL)
        self.assertEqual(_found(snapshot), {"panthor": False, "someone": False})

    def test_a_graphics_card_in_the_slot_stays(self):
        """An RK3588 with a Radeon: on the bus, none of this is asked of it."""
        radeon = "sys/devices/pci0000:00/0000:01:00.0"
        files = _cards(SCREEN, NPU, MALI) | {
            f"{radeon}/drm/card3/dev": "226:3\n", f"{radeon}/drm/renderD131/dev": "226:131\n",
            f"{radeon}/vendor": "0x1002\n", f"{radeon}/device": "0x73ff\n",
            f"{radeon}/driver": made_up.Link("sys/bus/pci/drivers/amdgpu"),
            "sys/bus/pci/drivers/amdgpu/uevent": ""}
        self.assertEqual(_found(made_up.snapshot(files, opengl=OPENGL)),
                         {"rockchip-drm": True, "panthor": False, "amdgpu": False})


class TestOneCardForBoth(unittest.TestCase):

    def test_a_snapdragons_and_a_raspberry_pi_3s_still_draw(self):
        for dump, name in (("snapdragon-x1p-64-100", "Adreno X1-85"),
                           ("cortex-a53-raspberry-pi-3b-plus", "VideoCore IV (V3D 2.1)")):
            with self.subTest(dump):
                gpu, = shared_snapshot(EQUIPOS / dump).gpus
                self.assertEqual((gpu.name, gpu.display_only), (name, False))


if __name__ == "__main__":
    unittest.main()
