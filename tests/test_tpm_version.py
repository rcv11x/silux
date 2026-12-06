"""The TPM's version from the kernel's major number.

`tpm_version_major` says 1 for every TPM 1.x chip, and «TPM 1.0» was shown
for a TPM 1.2, a version that doesn't exist.
"""

import unittest

from tests.test_equipos import EQUIPOS, shared_snapshot


class TestTheTpmVersion(unittest.TestCase):

    def test_a_tpm_1_is_a_1_2(self):
        self.assertEqual(shared_snapshot(EQUIPOS / "i5-4590").board.tpm_version, "TPM 1.2")

    def test_a_tpm_2_is_a_2_0(self):
        self.assertEqual(shared_snapshot(EQUIPOS / "i5-10400").board.tpm_version, "TPM 2.0")


if __name__ == "__main__":
    unittest.main()
