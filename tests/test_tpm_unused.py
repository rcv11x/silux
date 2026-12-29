"""A TPM that is there and the kernel doesn't offer isn't «not detected».

A VivoBook with a Ryzen 5 2500U has its TPM in ACPI and `tpm_crb` fails with
error -16. Being listed there isn't enough to say there is one: a board may
list it always and say in its status that it isn't there, as with the TPM
turned off in the BIOS.
"""

import dataclasses
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from silux import cli, render, report, sysroot, volcado
from silux.i18n import _
from silux.model import Board, to_jsonable
from silux.providers.base import Draft
from silux.providers.dmi import DmiBoard
from tests import made_up_arm, screens
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

DUMP = "ryzen5-2500u"


def _said(status=None, listed=True, platform=False):
    with tempfile.TemporaryDirectory() as tmp:
        if listed:
            device = pathlib.Path(tmp, "sys/bus/acpi/devices/MSFT0101:00")
            device.mkdir(parents=True)
            if status is not None:
                (device / "status").write_text(f"{status}\n")
        if platform:
            pathlib.Path(tmp, "sys/devices/platform/MSFT0101:00").mkdir(parents=True)
        with mock.patch.dict(os.environ, {sysroot.VARIABLE: tmp}):
            return DmiBoard._tpm_in_firmware()


class TestWhatTheFirmwareSays(unittest.TestCase):

    def test_each_status(self):
        for status, said in ((15, "unused"),            # present, enabled, shown, working
                             (11, "unused"),            # not shown in the interface
                             (7, "unused"),             # present and enabled, not working
                             (13, "disabled"), (1, "disabled"),
                             (0, None),                 # listed, and not there
                             (2, None),                 # the specification forbids it
                             (8, None)):                # working and not present
            with self.subTest(status=status):
                self.assertEqual(_said(status), said)

    def test_one_the_kernel_offers_without_its_version_is_in_use(self):
        """Old kernels have no `tpm_version_major`, and a 2.0 has no `caps`."""
        for listed, version in ((True, "TPM 2.0"), (False, None)):
            with self.subTest(listed=listed), volcado.mounted(EQUIPOS / DUMP):
                root = pathlib.Path(os.environ[sysroot.VARIABLE])
                (root / "sys/class/tpm/tpm0").mkdir(parents=True)
                if not listed:
                    (root / "sys/devices/platform/MSFT0101:00").rmdir()
                draft = Draft()
                DmiBoard().collect(draft)
                self.assertEqual((draft.board.tpm_version, draft.board.tpm_unused),
                                 (version, None))
                # Linux does see it: nothing says that it doesn't.
                self.assertEqual(render.tpm_tip(draft.board), "")

    def test_nor_on_a_board_with_no_dmi(self):
        """MADE UP: a board of a device tree, on such a kernel."""
        files = made_up_arm.le_potato()
        self.assertEqual(render.tpm_tip(made_up_arm.snapshot(files).board), _("board.tpm.none.tip"))
        offered = made_up_arm.snapshot(files | {"sys/class/tpm/tpm0/dev": "10:224\n"}).board
        self.assertEqual((offered.tpm_version, render.tpm_tip(offered)), (None, ""))

    def test_without_the_status(self):
        # No `_STA` to read: only the kernel's own device says it is there.
        self.assertIsNone(_said())
        self.assertEqual(_said(platform=True), "unused")
        self.assertEqual(_said(listed=False, platform=True), "unused")
        self.assertIsNone(_said(listed=False))
        # And with it, the status is what counts.
        self.assertIsNone(_said(0, platform=True))
        self.assertEqual(_said("?", platform=True), "unused")


class TestTheDumps(unittest.TestCase):

    def test_only_where_the_kernel_offers_none(self):
        found = {}
        for folder in volcados():
            board = shared_snapshot(folder).board
            if board.tpm_unused:
                found[folder.name] = board.tpm_unused
                self.assertIsNone(board.tpm_version)
        self.assertEqual(found, {DUMP: "unused"})

    def test_everywhere_it_is_said(self):
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        said = _("board.tpm.unused")
        self.assertIn(f"- TPM: {said}", screens.section(DUMP, _("nav.board")))
        self.assertIn(said, " ".join(cli.dump(snapshot, cli.Style(False)).split()))
        self.assertIn(f"TPM: {said}", report.build(snapshot, anonymous=True))
        self.assertEqual(to_jsonable(snapshot)["board"]["tpm_unused"], "unused")

    def test_a_machine_that_says_nothing_stays_not_detected(self):
        board = shared_snapshot(EQUIPOS / "fx-8150").board
        self.assertEqual(render.tpm(board), _("board.notdetected"))

    def test_not_detected_isnt_that_there_is_none(self):
        """On its row, on a PC and on an ARM laptop whose TPM Linux can't use
        yet: it read as if the machine had none."""
        from tests import pantalla

        for name in ("fx-8150", "snapdragon-x1p-64-100"):
            with self.subTest(name), pantalla.Ventana(shared_snapshot(EQUIPOS / name)) as window:
                window.select_section(_("nav.board"))
                value = window.board_page.firmware._values["TPM"]
                self.assertEqual(value.full_text(), _("board.notdetected"))
                self.assertIn(_("board.tpm.none.tip"), value.toolTip())


class TestTheWords(unittest.TestCase):

    def test_each_with_its_why(self):
        for state in ("unused", "disabled"):
            board = dataclasses.replace(Board(), tpm_unused=state)
            with self.subTest(state=state):
                self.assertEqual(render.tpm(board), _(f"board.tpm.{state}"))
                self.assertEqual(render.tpm_tip(board), _(f"board.tpm.{state}.tip"))
        # One in use says its version, and needs no why.
        used = dataclasses.replace(Board(), tpm_version="TPM 2.0", tpm_unused="unused")
        self.assertEqual((render.tpm(used), render.tpm_tip(used)), ("TPM 2.0", ""))

    def test_the_driver_isnt_blamed(self):
        for state in ("unused", "disabled"):
            tip = render.tpm_tip(dataclasses.replace(Board(), tpm_unused=state)).lower()
            self.assertNotIn("driver", tip)
            self.assertNotIn("fall", tip)


if __name__ == "__main__":
    unittest.main()
