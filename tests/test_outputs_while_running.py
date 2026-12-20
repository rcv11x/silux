"""The outputs change while Silux is open.

They were read with the static data, once: a monitor unplugged stayed in
the table, «N salidas libres» didn't move, and a new mode didn't show. Now
`DisplayOutputs` reads them again on the kernel's drm event and every
REDISCOVER_S for a mode changed, which sends none, without asking the
graphics libraries again or a card asleep its modes.
"""

import json
import unittest
from unittest import mock

from silux import sysroot, volcado
from silux.collector import Collector
from silux.providers import GpuApis
from silux.providers.base import Draft
from silux.uevents import REDISCOVER_S, DeviceChanges
from tests.test_equipos import EQUIPOS

DUMP = "5800x3d-noviembre"
CARD = "card1"


def _outputs(snapshot) -> dict:
    gpu = next(g for g in snapshot.gpus if g.drm_node == CARD)
    return {d.connector: d for d in gpu.displays}


def _unplug(root, connector: str) -> None:
    folder = root / "sys" / "class" / "drm" / f"{CARD}-{connector}"
    (folder / "status").write_text("disconnected\n")
    (folder / "enabled").write_text("disabled\n")
    (folder / "edid").write_bytes(b"")


def _set_mode(root, connector: str, mode) -> None:
    path = root / sysroot.RECORDING_FILE
    recorded = json.loads(path.read_text())
    if mode is None:
        recorded["drm_modes"][CARD].pop(connector, None)
    else:
        recorded["drm_modes"][CARD][connector] = mode
    path.write_text(json.dumps(recorded))
    sysroot.forget()


class TestWhileRunning(unittest.TestCase):

    def test_a_monitor_unplugged_and_a_mode_changed(self):
        with volcado.mounted(EQUIPOS / DUMP) as root:
            collector = Collector()
            self.addCleanup(collector.close)
            with mock.patch.object(GpuApis, "collect", autospec=True,
                                   side_effect=GpuApis.collect) as libraries:
                before = _outputs(collector.snapshot())
                self.assertTrue(before["DP-2"].connected)
                self.assertEqual(before["DP-1"].active_refresh_hz, 239.97)

                _unplug(root, "DP-2")
                _set_mode(root, "DP-2", None)
                _set_mode(root, "DP-1", {"width": 1920, "height": 1080, "refresh_hz": 60.0})
                after = _outputs(collector.snapshot())

            self.assertFalse(after["DP-2"].connected)
            self.assertIsNone(after["DP-2"].monitor)
            self.assertEqual((after["DP-1"].active_width, after["DP-1"].active_refresh_hz),
                             (1920, 60.0))
            # The graphics libraries were asked once, with the static data.
            self.assertEqual(libraries.call_count, 1)


class TestWhenItLooks(unittest.TestCase):
    """With the kernel's events: on a drm event or every REDISCOVER_S."""

    def setUp(self):
        from silux.providers.drm import DisplayOutputs

        self.now = 0.0
        self.events: frozenset[str] = frozenset()
        self.changes = DeviceChanges(lambda: self.events, clock=lambda: self.now)
        self.provider = DisplayOutputs(self.changes)

    def _sample(self) -> dict:
        self.changes.update()
        self.events = frozenset()
        draft = Draft()
        draft.gpu(0)["drm_node"] = CARD
        self.provider.collect(draft)
        return {d.connector: d.connected for d in draft.gpus[0]["displays"]}

    def test_on_an_event_or_every_few_seconds(self):
        with volcado.mounted(EQUIPOS / DUMP) as root:
            self.assertTrue(self._sample()["DP-2"])
            _unplug(root, "DP-2")
            self.now += 1.0
            self.assertTrue(self._sample()["DP-2"], "nothing said it changed")
            self.events = frozenset({"drm"})
            self.assertFalse(self._sample()["DP-2"], "the drm event")

            _set_mode(root, "DP-2", None)
            (root / "sys" / "class" / "drm" / f"{CARD}-DP-2" / "status").write_text("connected\n")
            self.now += 1.0
            self.assertFalse(self._sample()["DP-2"])
            self.now += REDISCOVER_S
            self.assertTrue(self._sample()["DP-2"], "the look every few seconds")

    def test_a_card_asleep_is_not_asked_its_modes(self):
        with volcado.mounted(EQUIPOS / DUMP) as root:
            device = root / "sys" / "class" / "drm" / CARD / "device"
            (device / "power").mkdir(exist_ok=True)
            (device / "power" / "runtime_status").write_text("suspended\n")
            with mock.patch("silux.drmmode.active_modes") as asked:
                self._sample()
            asked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
