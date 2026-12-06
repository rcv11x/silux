"""The short report says «no» only for what the firmware says is off.

«arranque seguro: no» and «TPM: no» came out where the window says «no se
puede leer» and «no detectado»: what Silux couldn't learn, given as a
fact about the machine.
"""

import dataclasses
import unittest

from silux import report
from silux.i18n import in_spanish
from tests.test_equipos import EQUIPOS, shared_snapshot


def _firmware_line(snapshot) -> str:
    return next(line for line in report.build(snapshot).splitlines()
                if line.startswith("- Firmware:"))


class TestFirmwareLine(unittest.TestCase):

    def setUp(self):
        self.snapshot = shared_snapshot(EQUIPOS / "fx-8150")

    def _with(self, **board):
        return dataclasses.replace(
            self.snapshot, board=dataclasses.replace(self.snapshot.board, **board))

    def test_unread_is_not_no(self):
        line = _firmware_line(self._with(secure_boot=None, firmware_uefi=True, tpm_version=None))
        self.assertIn(f"arranque seguro: {in_spanish('board.unreadable')}", line)
        self.assertIn(f"TPM: {in_spanish('board.notdetected')}", line)

    def test_legacy_bios_has_none(self):
        line = _firmware_line(self._with(secure_boot=None, firmware_uefi=False))
        self.assertIn("arranque seguro: no (BIOS heredada)", line)

    def test_what_the_firmware_says(self):
        self.assertIn("arranque seguro: no ·", _firmware_line(self._with(secure_boot=False)))
        self.assertIn("arranque seguro: sí ·", _firmware_line(self._with(secure_boot=True)))
        self.assertIn("TPM: 2.0", _firmware_line(self._with(tpm_version="2.0")))

    def test_the_dump(self):
        board = self.snapshot.board
        line = _firmware_line(self.snapshot)
        self.assertIsNone(board.tpm_version)
        self.assertTrue(line.endswith(f"TPM: {in_spanish('board.notdetected')}"), line)


if __name__ == "__main__":
    unittest.main()
