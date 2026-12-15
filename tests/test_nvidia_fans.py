"""An NVIDIA's fans: their revolutions and how many, when NVML gives them.

`nvmlDeviceGetFanSpeed` gives the speed the driver asks for, in %, of the
first fan. An RTX 4070 Ti SUPER at rest answered 0, and Graphics said
«stopped»: that's the target, not a measure. Since R555 NVML also gives
how many fans there are (`nvmlDeviceGetNumFans`) and each one's measured
revolutions (`nvmlDeviceGetFanSpeedRPM`, nvmlFanSpeedInfo_t v1, as
nvidia-ml-py 13.620.70 defines it). With them it says the RPM; with the
percentage alone, «at 0 %».

The revolutions here are made up: no report has had a card that answers
them yet.
"""

import unittest

from silux import nvml, render
from silux.i18n import _
from tests import fake_nvml
from tests.screens import section
from tests.test_nvidia_power import collect, read_once


def _card(**changes) -> fake_nvml.Card:
    card = fake_nvml.rtx_4050_laptop()
    for name, value in changes.items():
        setattr(card, name, value)
    return card


class TestFromNvml(unittest.TestCase):

    def test_each_fan_and_how_many(self):
        gpu = read_once(_card(fan_percent=30, fan_rpms=[1450, 1480, 1470]))[2]
        self.assertEqual((gpu.fan_count, gpu.fan_rpm), (3, 1450))

    def test_a_driver_without_them(self):
        gpu = read_once(_card(fan_percent=0))[2]
        self.assertEqual((gpu.fan_count, gpu.fan_rpm, gpu.fan_percent), (None, None, 0.0))

    def test_the_count_without_the_revolutions(self):
        """A driver with nvmlDeviceGetNumFans and not nvmlDeviceGetFanSpeedRPM,
        which came later."""
        class WithoutRpm(fake_nvml.FakeNvml):
            nvmlDeviceGetFanSpeedRPM = None

        session, _fake, _gpu = read_once(_card(fan_percent=30, fan_rpms=[1450, 1480]))
        session._lib = WithoutRpm(_card(fan_percent=30, fan_rpms=[1450, 1480]))
        gpu = session.devices()[0]
        self.assertEqual((gpu.fan_count, gpu.fan_rpm, gpu.fan_percent), (2, None, 30.0))

    def test_the_structures_version(self):
        # nvmlFanSpeedInfo_v1 in nvidia-ml-py 13.620.70.
        self.assertEqual(nvml.FAN_SPEED_INFO_V1, 0x100000C)

    def test_they_reach_the_card(self):
        draft, _provider = collect(fake_nvml.FakeNvml(_card(fan_percent=0, fan_rpms=[0, 0])))
        self.assertEqual((draft.gpus[0]["fan_rpm"], draft.gpus[0]["fan_count"]), (0, 2))


class TestWhatGraphicsSays(unittest.TestCase):

    def test_a_percentage_alone_is_no_stop(self):
        self.assertEqual(render.fan(None, 0.0), _("fan.at").format(p=render.percent(0.0)))
        self.assertNotEqual(render.fan(None, 0.0), _("fan.stopped.rpm"))

    def test_stopped_by_its_revolutions_and_how_many(self):
        self.assertEqual(render.fan(0, 0.0, fans=2),
                         f"{_('fan.stopped.rpm')} · {_('fan.count').format(n=2)}")

    def test_the_4070_ti_super_at_rest(self):
        self.assertIn(f"- Ventilador: {_('fan.at').format(p=render.percent(0.0))}",
                      section("ryzen7-5800x-4070tis", "Gráficos"))


if __name__ == "__main__":
    unittest.main()
