"""A Radeon's power profile is read every 10 s, not every sample.

amdgpu answers `pp_power_profile_mode` by asking the SMU for each profile:
5.5 ms of CPU, Silux's dearest read, every second, for a profile that
changed not once in the measures. It changes only by hand (LACT, CoreCtrl,
gamemode) or when the driver plays video; 10 s to see it is enough.
"""

import contextlib
import pathlib
import unittest
from unittest import mock

from silux import volcado
from silux.providers import drm
from silux.providers.base import Draft
from tests.test_equipos import EQUIPOS


class TestEveryTenSeconds(unittest.TestCase):

    def _reads(self, seconds: list[float]) -> int:
        """How many times the profile is read in samples at these times."""
        read = []
        real = drm.read_text

        def counting(path, *args, **kwargs):
            if str(path).endswith("/pp_power_profile_mode"):
                read.append(path)
            return real(path, *args, **kwargs)

        with contextlib.ExitStack() as stack:
            stack.enter_context(volcado.mounted(EQUIPOS / "5800x3d"))
            gpus = drm.DrmGpus()
            state = drm.GpuState()
            now = iter(seconds)
            clock = stack.enter_context(mock.patch.object(drm.time, "monotonic"))
            stack.enter_context(mock.patch.object(drm, "read_text", counting))
            for _ in seconds:
                clock.return_value = next(now)
                draft = Draft()
                gpus.collect(draft)
                state.collect(draft)
        return len(read)

    def test_within_ten_seconds_once(self):
        self.assertEqual(self._reads([100.0, 101.0, 105.0, 109.5]), 1)

    def test_after_ten_seconds_again(self):
        self.assertEqual(self._reads([100.0, 101.0, 110.5]), 2)

    def test_still_shown_between(self):
        with volcado.mounted(EQUIPOS / "5800x3d"):
            gpus, state = drm.DrmGpus(), drm.GpuState()
            shown = []
            for _ in range(3):
                draft = Draft()
                gpus.collect(draft)
                state.collect(draft)
                shown.append(next(g for g in draft.gpus if g.get("drm_node"))["clocks"].power_profile)
        self.assertEqual(len(set(shown)), 1)
        self.assertIsNotNone(shown[0])


if __name__ == "__main__":
    unittest.main()
