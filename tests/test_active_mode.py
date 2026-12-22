"""A screen's resolution is the mode it runs at, not the one it prefers.

A Sony TV preferred 1360 × 768 and ran at 1920 × 1080, and the monitors
table said 1360 × 768: that was the EDID's preferred mode. The running mode
comes from the kernel's modesetting (`drmmode`), recorded in the dumps; the
preferred one goes apart, and says so where it's all there is.
"""

import ctypes
import dataclasses
import json
import re
import unittest
from unittest import mock

from silux import drmmode, render, sysroot, volcado
from silux.collector import Collector
from silux.edid import Edid
from silux.i18n import _
from silux.model import Display
from silux.providers import drm
from tests import pantalla, qt
from tests.interval import fake_clock, next_snapshot
from tests.test_equipos import EQUIPOS, foto, shared_snapshot, volcados
from tests.test_interface_language import visible_texts


class TestTheIoctls(unittest.TestCase):
    """The structures and numbers of include/uapi/drm/drm.h and drm_mode.h."""

    def test_as_the_kernel_has_them(self):
        self.assertEqual([ctypes.sizeof(s) for s in (drmmode._CardResources, drmmode._ModeInfo,
                                                      drmmode._Crtc, drmmode._Encoder,
                                                      drmmode._Connector)],
                         [64, 68, 104, 20, 80])
        self.assertEqual([drmmode.GETRESOURCES, drmmode.GETCRTC, drmmode.GETENCODER,
                          drmmode.GETCONNECTOR],
                         [0xC04064A0, 0xC06864A1, 0xC01464A6, 0xC05064A7])
        self.assertEqual(drmmode.CONNECTOR_TYPES[11], "HDMI-A")
        self.assertEqual(drmmode.CONNECTOR_TYPES[14], "eDP")

    def test_the_monitor_is_not_probed_again(self):
        # count_modes 0 is the kernel's «probe it now» (drm_mode_getconnector):
        # the monitor's EDID read again, by the display's master or by
        # anyone before Linux 5.14. Room for one mode is a plain question.
        asked = []

        def ioctl(_descriptor, request, structure):
            if request == drmmode.GETRESOURCES:
                structure.count_connectors = 2
            elif request == drmmode.GETCONNECTOR:
                asked.append((structure.count_modes, structure.modes_ptr))
            return 0

        with mock.patch.object(drmmode.fcntl, "ioctl", side_effect=ioctl):
            drmmode._modes(3)
        self.assertEqual(len(asked), 2)
        for count_modes, modes_ptr in asked:
            self.assertEqual(count_modes, 1)
            self.assertNotEqual(modes_ptr, 0)

    def test_the_refresh_from_the_pixel_clock(self):
        mode = drmmode._ModeInfo(clock=148500, htotal=2200, vtotal=1125, vrefresh=60)
        self.assertEqual(drmmode._refresh(mode), 60.0)
        ntsc = drmmode._ModeInfo(clock=148352, htotal=2200, vtotal=1125, vrefresh=60)
        self.assertEqual(drmmode._refresh(ntsc), 59.94)


class TestTheText(unittest.TestCase):

    TV = Display(connector="HDMI-A-1", connected=True, width=1360, height=768,
                 active_width=1920, active_height=1080, active_refresh_hz=60.0)
    SAME = Display(connector="DP-1", connected=True, width=2560, height=1440,
                   active_width=2560, active_height=1440)
    UNKNOWN = Display(connector="DP-2", connected=True, width=2560, height=1440)

    def test_the_cell_is_the_running_mode(self):
        self.assertEqual(render.display_resolution(self.TV), "1920 × 1080")
        # Unknown, the preferred one, named so.
        self.assertEqual(render.display_resolution(self.UNKNOWN),
                         _("gpu.display.preferred.only").format(res="2560 × 1440"))

    def test_the_foot_says_what_the_cell_is(self):
        self.assertEqual(render.displays_resolution_note([self.TV, self.SAME]),
                         _("gpu.displays.prefers").format(salida="HDMI-A-1", res="1360 × 768"))
        self.assertEqual(render.displays_resolution_note([self.SAME, self.UNKNOWN]),
                         _("gpu.displays.preferred.only").format(salidas="DP-2"))
        self.assertIsNone(render.displays_resolution_note([self.SAME]))

    def test_a_dark_output_is_said_as_such(self):
        """An RX 7900 XTX's TV: connected and disabled, so with no mode to
        ask. On a kernel-modesetting driver that is an output with no picture."""
        gpu = next(g for g in foto(EQUIPOS / "7800x3d")[0].gpus if g.driver == "amdgpu")
        note = render.displays_resolution_note(gpu.displays, gpu.driver)
        self.assertEqual(note, _("gpu.displays.dark").format(outputs="HDMI-A-1"))

    def test_not_on_nvidias_own_driver(self):
        """Which can drive a monitor the kernel lists as disabled."""
        dark = Display(connector="DP-1", connected=True, width=2560, height=1440, enabled=False)
        self.assertEqual(render.displays_resolution_note([dark], "nvidia"),
                         _("gpu.displays.preferred.only").format(salidas="DP-1"))

    def test_one_line_says_both(self):
        self.assertIn(_("gpu.display.preferred").format(res="1360 × 768"),
                      render.display_mode(self.TV))
        self.assertEqual(render.display_mode(self.UNKNOWN).split(" · ")[0],
                         _("gpu.display.preferred.only").format(res="2560 × 1440"))


class TestTheRefreshInTheTerminal(unittest.TestCase):
    """The terminal and the short report gave the refresh the monitor
    prefers, or its range, as if it were the one it runs at: 60 Hz on a
    laptop at 300, with the window saying 300."""

    def test_the_one_in_use_as_in_the_window(self):
        from silux import cli, report

        for dump, connector, said in (
                # Its EDID prefers 60 Hz and gives no range.
                ("ryzen-ai9-hx370", "eDP-1", "300 Hz"),
                ("ryzen7-9850x3d", "DP-3", "120 Hz (admite 48–360 Hz)"),
                # Its EDID's range stops at 255 Hz.
                ("ryzen7-9850x3d", "HDMI-A-1", "500 Hz"),
                # Monitors that give no EDID.
                ("core2-e7400", "DVI-I-1", "60 Hz"),
                ("i5-10400-b560m", "DP-1", "59.94 Hz")):
            with self.subTest(dump=dump, connector=connector):
                snapshot = shared_snapshot(EQUIPOS / dump)
                display = next(d for g in snapshot.gpus for d in g.connected_displays
                               if d.connector == connector)
                self.assertEqual(render.display_mode(display).split(" · ")[1:], [said])
                self.assertTrue(said.startswith(render.display_refresh(display)[0]))
                whole = re.escape(render.display_mode(display))
                self.assertRegex(cli.dump(snapshot, cli.Style(False), ["graphics"]),
                                 rf"(?m) {whole}( · |$)")
                self.assertRegex(report.build(snapshot), rf"(?m)^- {connector}: .*{whole}$")

    def test_nothing_known_but_that_it_is_there(self):
        bare = Display(connector="DVI-I-1", connected=True)
        self.assertEqual(render.display_summary(bare), _("display.connected"))
        # The preferred mode, named so, and no refresh made up for it.
        self.assertEqual(render.display_summary(self._preferring(bare)),
                         _("gpu.display.preferred.only").format(res="1024 × 768"))

    @staticmethod
    def _preferring(display):
        return dataclasses.replace(display, width=1024, height=768)

    def test_not_known_it_says_what_the_figure_is(self):
        """As the window's table: on no machine a range or a preferred
        refresh passes for the one in use."""
        seen = set()
        for folder in volcados():
            for gpu in shared_snapshot(folder).gpus:
                for display in gpu.connected_displays:
                    text = render.display_mode(display)
                    refresh = render.display_refresh(display)[0]
                    with self.subTest(dump=folder.name, connector=display.connector):
                        if refresh != render.DASH:
                            self.assertIn(refresh, text)
                        elif "Hz" in text:
                            self.fail(text)
                        if not display.active_refresh_hz and "Hz" in text:
                            self.assertRegex(text, r"Hz \((admite|la preferida)\)$")
                            seen.add("declared")
                        elif display.active_refresh_hz:
                            seen.add("in use")
        self.assertEqual(seen, {"declared", "in use"})

    def test_a_refresh_under_the_range_doesnt_quote_it(self):
        monitor = Edid(manufacturer_id="GBT", refresh_min_hz=48, refresh_max_hz=144)
        film = Display(connector="DP-1", connected=True, active_width=3840, active_height=2160,
                       active_refresh_hz=24.0, monitor=monitor)
        self.assertEqual(render.display_mode(film), "3840 × 2160 · 24 Hz")
        self.assertEqual(render.display_mode(dataclasses.replace(film, active_refresh_hz=144.0)),
                         "3840 × 2160 · 144 Hz (admite 48–144 Hz)")


class TestOnTheGraphicsPage(unittest.TestCase):
    """Its dump has no EDID (it carried the TV's serial) and no recorded
    mode: mounted with what the kernel answers on that machine."""

    def test_the_tv_at_its_running_mode(self):
        qt.app()
        with volcado.mounted(EQUIPOS / "celeron-g3900") as root, fake_clock() as clock:
            path = root / "grabado.json"
            recorded = json.loads(path.read_text())
            recorded["drm_modes"] = {"card1": {"HDMI-A-1": {
                "width": 1920, "height": 1080, "refresh_hz": 60.0}}}
            path.write_text(json.dumps(recorded))
            sysroot.forget()
            collector = Collector()
            try:
                collector.snapshot()
                snapshot = next_snapshot(collector, clock)
            finally:
                collector.close()
        tv = next(d for g in snapshot.gpus for d in g.displays if d.connected)
        self.assertEqual((tv.active_width, tv.active_height), (1920, 1080))
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            # What a page adds as it catches up shows on the next turn.
            qt.app().processEvents()
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn("1920 × 1080", texts)
        # No preferred to set apart, and nothing unknown to say.
        self.assertFalse([t for t in texts if t.startswith(
            _("gpu.displays.preferred.only").split("{")[0])])

    def test_a_dump_without_the_running_mode_says_so(self):
        qt.app()
        folder = EQUIPOS / "i5-10400"
        self.assertNotIn("drm_modes", json.loads((folder / "grabado.json").read_text()))
        snapshot = foto(folder)[0]
        connected = [d.connector for g in snapshot.gpus for d in g.displays if d.connected]
        self.assertTrue(connected)
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            texts = visible_texts(window.stack.currentWidget())
        self.assertIn(_("gpu.displays.preferred.only").format(
            salidas=render.enumeration(connected)), texts)

    def test_a_card_asleep_is_not_asked(self):
        with mock.patch.object(drmmode, "active_modes") as asked:
            with volcado.mounted(EQUIPOS / "celeron-g3900"):
                drm._outputs("card1", ask_modes=False)
                asked.assert_not_called()
                drm._outputs("card1")
                asked.assert_called_once_with("card1")


if __name__ == "__main__":
    unittest.main()
