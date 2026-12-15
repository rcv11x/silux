"""A card's power cap, its range and its fan's PWM scale, every minute.

`power1_cap` is another question to amdgpu's SMU (0.9 ms of CPU), read every
sample with `power1_cap_default`, `_min`, `_max` and `pwm1_max`. The range
and the scale never change; the cap, only when someone sets it (LACT,
CoreCtrl). Read at the start and every minute, as hwmon's limits are.
"""

import contextlib
import unittest
from unittest import mock

from silux import volcado
from silux.providers import drm
from silux.providers.base import Draft
from tests.opened import opened_paths
from tests.test_equipos import EQUIPOS

CAPS = ("/power1_cap", "/power1_cap_default", "/power1_cap_min", "/power1_cap_max", "/pwm1_max")


class TestEveryMinute(unittest.TestCase):

    def _samples(self, seconds: list[float]) -> list[tuple[list[str], dict]]:
        """What each sample at these times opened, and the card it gave."""
        found = []
        with contextlib.ExitStack() as stack:
            stack.enter_context(volcado.mounted(EQUIPOS / "5800x3d"))
            clock = stack.enter_context(mock.patch.object(drm.time, "monotonic"))
            gpus, state = drm.DrmGpus(), drm.GpuState()
            for second in seconds:
                clock.return_value = second
                draft = Draft()
                gpus.collect(draft)
                with opened_paths() as paths:
                    state.collect(draft)
                found.append((paths, next(g for g in draft.gpus if g.get("drm_node"))))
        return found

    def test_kept_within_a_minute(self):
        (first, card), (second, again) = self._samples([100.0, 101.0])
        self.assertTrue([p for p in first if p.endswith(CAPS)])
        self.assertEqual([p for p in second if p.endswith(CAPS)], [])
        for key in ("power_cap_w", "power_cap_default_w", "power_cap_min_w",
                    "power_cap_max_w", "fan_percent"):
            with self.subTest(key=key):
                self.assertEqual(again.get(key), card.get(key))
        self.assertIsNotNone(again.get("power_cap_w"))

    def test_read_again_after_a_minute(self):
        samples = self._samples([100.0, 160.5])
        self.assertTrue([p for p in samples[1][0] if p.endswith("/power1_cap")])


if __name__ == "__main__":
    unittest.main()
