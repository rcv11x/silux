"""The TPM's version, as the kernel gives it and never made up.

`tpm_version_major` says 1 for every TPM 1.x, 1.1b and 1.2 alike: «TPM 1.0»
was shown for a TPM 1.2, a version that doesn't exist. The minor version is
in the TPM 1.x chip's `caps`; without it, all that is known is «1.x».
"""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import sysroot
from silux.providers.dmi import DmiBoard
from tests.test_equipos import EQUIPOS, shared_snapshot

# The kernel's caps_show, as an Infineon TPM 1.2 answers it.
CAPS_1_2 = "Manufacturer: 0x49465800\nTCG version: 1.2\nFirmware version: 3.17\n"
CAPS_1_1 = "Manufacturer: 0x41544d4c\nTCG version: 1.1\nFirmware version: 1.0\n"


class TestTheDumps(unittest.TestCase):

    def test_a_tpm_1_without_its_caps_is_a_1_x(self):
        # The dump was made before Silux read `caps`.
        self.assertEqual(shared_snapshot(EQUIPOS / "i5-4590").board.tpm_version, "TPM 1.x")

    def test_a_tpm_2_is_a_2_0(self):
        self.assertEqual(shared_snapshot(EQUIPOS / "i5-10400").board.tpm_version, "TPM 2.0")


class TestTheCaps(unittest.TestCase):

    def _tpm(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as tmp:
            chip = pathlib.Path(tmp, "sys/class/tpm/tpm0")
            for name, text in files.items():
                (chip / name).parent.mkdir(parents=True, exist_ok=True)
                (chip / name).write_text(text)
            with mock.patch.dict(os.environ, {sysroot.VARIABLE: tmp}):
                return DmiBoard._tpm()

    def test_the_minor_version_comes_from_the_caps(self):
        self.assertEqual(self._tpm({"tpm_version_major": "1\n", "caps": CAPS_1_2}), "TPM 1.2")

    def test_a_1_1b_is_not_called_a_1_2(self):
        self.assertEqual(self._tpm({"tpm_version_major": "1\n", "device/caps": CAPS_1_1}),
                         "TPM 1.1")

    def test_a_kernel_without_the_major_number(self):
        self.assertEqual(self._tpm({"caps": CAPS_1_2}), "TPM 1.2")

    def test_caps_without_a_version_say_only_1_x(self):
        self.assertEqual(self._tpm({"tpm_version_major": "1\n", "caps": "Manufacturer: 0x0\n"}),
                         "TPM 1.x")

    def test_a_tpm_2(self):
        self.assertEqual(self._tpm({"tpm_version_major": "2\n"}), "TPM 2.0")


if __name__ == "__main__":
    unittest.main()
