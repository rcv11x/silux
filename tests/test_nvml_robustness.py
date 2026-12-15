"""What NVML answers, read as it is.

A clock NVML gives as 0 MHz was read as «no datum»: a current clock at 0 is a
reading, and only a ceiling of 0 MHz is no ceiling (a maximum, the customer
boost or the default application clock, which the TFLOPS are worked out
from). And the driver's version was the one call made without catching what
ctypes raises, so a library that failed there took every card with it.
"""

import unittest

from silux import nvml
from tests import fake_nvml
from tests.test_nvidia_power import read_once


class TestAClockAtZero(unittest.TestCase):

    def setUp(self):
        card = fake_nvml.rtx_4050_laptop()
        card.clocks = {nvml.CLOCK_GRAPHICS: 0, nvml.CLOCK_MEMORY: 405, nvml.CLOCK_VIDEO: 0}
        card.max_clocks = {nvml.CLOCK_GRAPHICS: 0, nvml.CLOCK_MEMORY: 8001}
        self.gpu = read_once(card)[2]

    def test_a_current_clock_at_zero_is_zero(self):
        self.assertEqual((self.gpu.core_hz, self.gpu.video_hz, self.gpu.memory_hz),
                         (0, 0, 405_000_000))

    def test_a_ceiling_at_zero_is_none(self):
        self.assertIsNone(self.gpu.core_max_hz)
        self.assertEqual(self.gpu.memory_max_hz, 8_001_000_000)


class TestTheDriversVersion(unittest.TestCase):

    def test_a_library_that_raises_there_still_gives_its_cards(self):
        class Raising(fake_nvml.FakeNvml):
            def nvmlSystemGetDriverVersion(self, buffer, length):
                raise OSError("exception: access violation reading 0x0")

        session = nvml.Nvml()
        session._lib, session._active = Raising(fake_nvml.rtx_4050_laptop()), True
        cards = session.devices()
        self.assertEqual(len(cards), 1)
        self.assertIsNone(cards[0].driver_version)


if __name__ == "__main__":
    unittest.main()
