"""NVML's calls recorded in a dump, and answered from it once mounted.

A dump used to keep the cards Silux had made of NVML's answers: a later
version's logic never ran on them, and a power one version took from the
samples buffer stayed in the dump as measured. Now each call goes in with
what NVML wrote, and the mounted dump answers the same calls.
"""

import json
import unittest
from unittest import mock

from silux import nvml, nvml_record, sysroot
from silux.providers import nvidia
from silux.providers.base import Draft
from tests import fake_nvml
from tests.arbol import arbol

SERIAL = "1650123456789"
UUID = "GPU-8c1f2d3e-4b5a-6978-8a9b-0c1d2e3f4a5b"

# The dumps that kept the cards Silux made of NVML's answers, not the calls.
# A dump made now records the calls, and one redone from a new report leaves
# the list; it only grows with a report made before 2026.12.8. The suite
# names them when it ends (conftest.py).
OLD_NVML_DUMPS = {"i5-12450h", "i7-10700f", "i7-12700kf", "i7-4710hq", "ryzen5-5500",
                  "ryzen5-5600g", "ryzen7-5800x"}


def old_nvml_dumps() -> list[str]:
    from tests.test_equipos import volcados

    found = []
    for folder in volcados():
        kept = json.loads((folder / sysroot.RECORDING_FILE).read_text())
        if "tarjetas" in (kept.get("nvml") or {}) and nvml_record.SPACE not in kept:
            found.append(folder.name)
    return sorted(found)


class _WithSerial(fake_nvml.FakeNvml):
    """The fake card, also answering its serial number and UUID."""

    def nvmlDeviceGetSerial(self, handle, buffer, size):
        buffer.value = SERIAL.encode()
        return 0

    def nvmlDeviceGetUUID(self, handle, buffer, size):
        buffer.value = UUID.encode()
        return 0


def recorded(card: fake_nvml.Card, fake_class=fake_nvml.FakeNvml):
    """Two readings of `card` one second apart while dumping: the cards
    NVML gave each time, and what the dump recorded."""
    fake = fake_class(card)
    sysroot.start_recording()
    try:
        with fake_nvml.loaded(fake):
            session = nvml.Nvml()
            assert session.open()
            first = session.devices()
            fake.advance(1.0, 54000)
            second = session.devices()
            session.close()
    finally:
        data = sysroot.recorded_data()
    return (first, second), data


def mounted(data: dict, files: dict = None):
    """A dump with `data` as what it recorded: the machine's NVML can't be
    loaded meanwhile."""
    files = dict(files or {}, **{f"/{sysroot.RECORDING_FILE}": json.dumps(data)})
    return arbol(files)


def replayed(data: dict):
    with mounted(data), mock.patch.object(nvml.ctypes, "CDLL", side_effect=AssertionError):
        session = nvml.Nvml()
        assert session.open()
        return session.devices(), session.devices()


class TestThereAndBack(unittest.TestCase):

    def test_a_card_with_a_sensor_reads_the_same(self):
        live, data = recorded(fake_nvml.rtx_4070())
        self.assertEqual(replayed(data), live)

    def test_a_card_with_no_sensor_reads_the_same(self):
        live, data = recorded(fake_nvml.rtx_4060_desktop())
        again = replayed(data)
        self.assertEqual(again, live)
        # The second reading's estimate is only the samples taken since the
        # first: the order of the calls came back too.
        self.assertEqual(again[1][0].power_estimate_samples, 48)

    def test_the_rule_runs_on_the_dump(self):
        # The rule that made this: a card that answers only through its
        # samples buffer has no sensor and an estimate, never a power.
        card = replayed(recorded(fake_nvml.rtx_4060_desktop())[1])[0][0]
        self.assertIsNone(card.power_w)
        self.assertIs(card.power_sensor, False)
        self.assertEqual(card.power_estimate_w, 53.1)


class TestWhatIsRecorded(unittest.TestCase):

    def test_every_call_with_its_code_and_what_it_wrote(self):
        record = recorded(fake_nvml.rtx_4060_desktop())[1][nvml_record.SPACE]["record"]
        power = json.dumps(["nvmlDeviceGetPowerUsage", {"card": 0}, "out"])
        self.assertEqual(record["calls"][power], [{"code": 3, "out": [None, 0]}] * 2)
        name = json.dumps(["nvmlDeviceGetName", {"card": 0}, "out", 96])
        self.assertEqual(record["calls"][name][0]["out"][1], "NVIDIA GeForce RTX 4060")

    def test_a_function_the_library_lacks_is_said(self):
        functions = recorded(fake_nvml.rtx_4070())[1][nvml_record.SPACE]["record"]["functions"]
        self.assertIs(functions["nvmlDeviceGetPowerUsage"], True)
        self.assertIs(functions["nvmlDeviceGetTemperatureV"], False)

    def test_the_serial_number_goes_blank(self):
        data = recorded(fake_nvml.rtx_4070(), _WithSerial)[1]
        self.assertNotIn(SERIAL, json.dumps(data))
        self.assertIn('"code": 0, "out": [null, ""', json.dumps(data))

    def test_nothing_without_dumping(self):
        with fake_nvml.loaded(fake_nvml.FakeNvml(fake_nvml.rtx_4070())):
            session = nvml.Nvml()
            session.open()
            session.devices()
        self.assertIsNone(sysroot.recording(nvml_record.SPACE))


class TestWhatTheDumpDoesNotHave(unittest.TestCase):
    """What isn't recorded isn't made up."""

    def test_a_function_it_lacked_is_still_lacking(self):
        data = recorded(fake_nvml.rtx_4070())[1]
        with mounted(data):
            session = nvml.Nvml()
            session.open()
            self.assertIsNone(session._symbol("nvmlDeviceGetTemperatureV"))
            self.assertIsNotNone(session._symbol("nvmlDeviceGetTemperature"))

    def test_a_question_it_has_no_answer_for(self):
        data = recorded(fake_nvml.rtx_4070())[1]
        with mounted(data):
            session = nvml.Nvml()
            session.open()
            reasons = []
            value = session._integer("nvmlDeviceGetPowerUsage", nvml.ctypes.c_void_p(7),
                                     reasons=reasons)
        self.assertIsNone(value)
        self.assertEqual(reasons, ["nvmlDeviceGetPowerUsage: NVML_ERROR_FUNCTION_NOT_FOUND (13)"])

    def test_an_old_dump_never_opens_this_machines_nvml(self):
        with mounted({"nvml": {"abierta": False}}), \
                mock.patch.object(nvml.ctypes, "CDLL", side_effect=AssertionError):
            self.assertFalse(nvml.Nvml().open())


class TestTheOldDumps(unittest.TestCase):

    def test_the_old_dumps_are_these(self):
        self.assertEqual(set(old_nvml_dumps()), OLD_NVML_DUMPS)


class TestTheProviderOnADump(unittest.TestCase):

    def test_the_card_comes_from_the_calls(self):
        data = recorded(fake_nvml.rtx_4060_desktop())[1]
        self.assertNotIn("tarjetas", data.get("nvml", {}))
        draft = Draft()
        draft.gpu(0).update(pci_slot=fake_nvml.SLOT, vendor="NVIDIA", driver="nvidia",
                            drm_node="card1", integrated=False)
        with mounted(data, fake_nvml.bus()), \
                mock.patch.object(nvml.ctypes, "CDLL", side_effect=AssertionError):
            provider = nvidia.NvidiaGpus()
            self.assertTrue(provider.available())
            provider.collect(draft)
            provider.client.close()
        gpu = draft.gpus[0]
        self.assertEqual(gpu["name"], "NVIDIA GeForce RTX 4060")
        self.assertIsNone(gpu.get("power_w"))
        self.assertEqual(gpu["power_estimate_w"], 53.1)


class TestNothingOfTheCard(unittest.TestCase):
    """What the dump records of a card passes the dump's own privacy check:
    the snapshot made from it leaves anonymize nothing to cover. A UUID
    recorded as NVML said it made the dumper refuse the whole annex for
    every NVIDIA card with its driver; any identifier recorded later fails
    here, not only the serial number."""

    def snapshot(self, data: dict):
        draft = Draft()
        draft.gpu(0).update(pci_slot=fake_nvml.SLOT, vendor="NVIDIA", driver="nvidia",
                            drm_node="card1", integrated=False)
        with mounted(data, fake_nvml.bus()), \
                mock.patch.object(nvml.ctypes, "CDLL", side_effect=AssertionError):
            provider = nvidia.NvidiaGpus()
            self.assertTrue(provider.available())
            provider.collect(draft)
            provider.client.close()
        return draft.freeze()

    def test_the_dumps_privacy_check_passes(self):
        from silux import volcado

        for card in (fake_nvml.rtx_4070(), fake_nvml.rtx_4060_desktop()):
            with self.subTest(card=card.name):
                data = recorded(card, _WithSerial)[1]
                snapshot = self.snapshot(data)
                self.assertTrue(snapshot.gpus[0].unique_id)
                self.assertEqual(volcado._what_anonymize_would_cover(snapshot), [])
                self.assertFalse(UUID in json.dumps(data))


if __name__ == "__main__":
    unittest.main()
