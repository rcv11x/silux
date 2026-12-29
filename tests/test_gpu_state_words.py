"""A GPU's state row says plainly whether it is held back: «sin límites»
read oddly, and «recortando por en reposo» did not read at all."""

import unittest

from silux import render
from tests.test_equipos import EQUIPOS, shared_snapshot

class TestTheStateRow(unittest.TestCase):
    def test_says_whether_it_is_held_back(self):
        import dataclasses
        gpu = shared_snapshot(EQUIPOS / "5800x3d").gpus[0]
        free = dataclasses.replace(gpu, throttled=False, throttle_reasons=())
        self.assertEqual(render.throttle_state(free), "no está limitada")
        held = dataclasses.replace(gpu, throttled=True, throttle_reasons=("gpu.throttle.nv.idle",))
        self.assertEqual(render.throttle_state(held), "limitada: en reposo")


class TestTheCeilingOfAHealthyNvidia(unittest.TestCase):
    """An RTX 5080 at 1 % and 42 °C, driver 620: NVML answers 0x400, «the
    reliability policy is currently limiting the GPU clocks»."""

    def test_its_state_says_it_and_its_tooltip_that_it_is_no_fault(self):
        from silux.i18n import _
        from tests import pantalla

        snapshot = shared_snapshot(EQUIPOS / "core-ultra9-285k")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            page = window.stack.currentWidget()
            section = next(s for s, gpu in zip(page._sections, snapshot.gpus)
                           if gpu.vendor == "NVIDIA")
            state = section.sensors.value_label(_("gpu.sensor.state"))
            self.assertEqual(state.full_text(),
                             "normal · tope de frecuencia: política de fiabilidad de NVIDIA")
            self.assertIn("no es una avería", state.toolTip())

    def test_no_fault_only_when_there_is_no_other_reason(self):
        """Beside «temperatura (hardware)» it denied what the row said, and
        of a reason nobody knows it said what nobody knows."""
        import dataclasses

        from silux import nvml
        from silux.i18n import _
        gpu = shared_snapshot(EQUIPOS / "core-ultra9-285k").gpus[0]
        for flags, healthy in ((0x400, True), (0x200, True), (0x600, True), (0x401, True),
                               (0x440, False), (0x420, False), (0x404, False),
                               (0x800, False), (0xC00, False), (0x40, False)):
            with self.subTest(flags=hex(flags)):
                held = dataclasses.replace(gpu, throttled=True,
                                           throttle_reasons=nvml._reasons(flags))
                self.assertEqual(_("gpu.tip.state.ceiling") in render.throttle_tip(held),
                                 healthy)
                # The report and the row have no tooltip: they say it too.
                self.assertTrue(render.throttle_state(held).startswith(
                    "normal · tope de frecuencia: " if healthy else "limitada: "))

    def test_no_header_counts_how_long(self):
        """It would say «Lleva 3 min recortando» of a card at rest."""
        from silux.throttling import ThrottleTracker

        second = 1_000_000_000
        for reason in ("reliability", "board", "unknown"):
            with self.subTest(reason=reason):
                tracker, key = ThrottleTracker(), f"gpu.throttle.nv.{reason}"
                for moment in range(0, 200, 10):
                    tracker.update("card", True, (key,), moment * second)
                self.assertIsNone(tracker.relevant("card", 200 * second))
                # With a limit that does count, that one and nothing else.
                for moment in range(200, 220, 10):
                    tracker.update("card", True, ("gpu.throttle.nv.swpower", key),
                                   moment * second)
                episode = tracker.relevant("card", 210 * second)
                self.assertEqual(episode.reasons, {"gpu.throttle.nv.swpower"})
                self.assertAlmostEqual(episode.duration_s(210 * second), 10.0)
                # Which ends when only the ceiling is left.
                tracker.update("card", True, (key,), 220 * second)
                self.assertFalse(tracker.relevant("card", 221 * second).ongoing())

    def test_limited_with_no_reason_given_still_counts(self):
        # An AMD or an Intel that says it is, and not why.
        from silux.throttling import ThrottleTracker
        tracker = ThrottleTracker()
        tracker.update("card", True, (), 0)
        self.assertIsNotNone(tracker.relevant("card", 10_000_000_000))


if __name__ == "__main__":
    unittest.main()
