"""«Enviar» sends the anonymous report, whatever the machine holds.

What goes to the author's server is the text the dialog shows, and that is
the anonymous one: no machine name, MAC, serial number, public IPv6 or
machine-id. Checked twice over: values that identify someone, made up and
put in a dump's snapshot; and those of the machine running the suite, which
the report's annex reads for real. The upload is replaced: no test goes on
the network.
"""

import dataclasses
import os
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from tests import qt
from tests.interval import later
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

# Made up, each with the shape of the real thing. The address and the MAC in
# pieces, so that this file doesn't carry one outside the documentation
# ranges (tools/comprobar_privacidad.py): the anonymizer doesn't hide those.
HOST = "portatil-de-ana"
MAC = ":".join(("a4", "bb", "6d", "12", "34", "56"))
PUBLIC_IPV6 = ":".join(("2a01", "4f8", "c17", "1234", "5678", "9abc", "def0", "1"))
SERIAL = "S5H7NS0R123456X"
GPU_SERIAL = "8a3f6c2d91e047b5"
MACHINE_ID = "c0ffee00c0ffee00c0ffee00c0ffee00"
MADE_UP = {HOST: "el nombre del equipo", MAC: "una MAC", MAC.replace(":", ""): "una MAC",
           PUBLIC_IPV6: "una IPv6 pública", SERIAL: "el número de serie de un disco",
           GPU_SERIAL: "el número de serie de la gráfica", MACHINE_ID: "el machine-id"}


def identifying(snapshot):
    """The snapshot with someone's data in it, where a machine has it."""
    system = dataclasses.replace(
        snapshot.system, hostname=HOST,
        boot=dataclasses.replace(snapshot.system.boot, entry=f"{MACHINE_ID}-6.12.1-arch1-1.conf",
                                 cmdline=(f"initrd=\\{MACHINE_ID}\\6.12.1-arch1-1\\initrd",
                                          "quiet")))
    first = next(i for i, n in enumerate(snapshot.network) if n.mac)
    network = list(snapshot.network)
    network[first] = dataclasses.replace(network[first], mac=MAC, ipv6=(PUBLIC_IPV6,))
    disks = list(snapshot.disks)
    disks[0] = dataclasses.replace(disks[0], serial=SERIAL)
    gpus = list(snapshot.gpus)
    gpus[0] = dataclasses.replace(gpus[0], unique_id=GPU_SERIAL)
    return dataclasses.replace(snapshot, system=system, network=tuple(network),
                               disks=tuple(disks), gpus=tuple(gpus))


def this_machine() -> dict[str, str]:
    from silux import privacidad

    found = dict(privacidad.of_this_machine())
    try:
        machine_id = pathlib.Path("/etc/machine-id").read_text().strip()
    except OSError:
        machine_id = ""
    if machine_id:
        found[machine_id] = "el machine-id de este equipo"
    return found


@unittest.skipIf(QApplication is None, "no PySide6")
class TestWhatGoes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.snapshot = identifying(shared_snapshot(EQUIPOS / "5800x3d"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": f"{tmp.name}/config",
                                             "XDG_DATA_HOME": f"{tmp.name}/data"})
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_case_is_there(self):
        """Without anonymizing, the report carries them: the test can fail.
        A disk's serial isn't on any page; it is looked for all the same."""
        from silux.ui import full_report

        text = full_report.build(self.snapshot, anonymous=False)
        for value in (HOST, MAC, PUBLIC_IPV6, GPU_SERIAL, MACHINE_ID):
            with self.subTest(value=value):
                self.assertIn(value, text)

    def test_only_the_anonymous_report_goes(self):
        from silux.settings import Preferences
        from silux.ui.app import MainWindow

        window = MainWindow(Preferences(welcome_shown=True).normalized())
        self.addCleanup(window.deleteLater)
        window.show()
        window._on_sample(self.snapshot)
        window._on_sample(later(self.snapshot, 1.0))
        self.app.processEvents()
        sent = []
        window._upload_report_text = lambda text: sent.append(text) or "7F3K"
        window.open_report(send=True)
        dialog = window._report_preview
        self.addCleanup(dialog.close)
        self.addCleanup(dialog.cancel_annex)
        deadline = time.monotonic() + 90
        while dialog.annex_pending() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertFalse(dialog.annex_pending())
        # Data need permissions: sent without them, as it was before asking.
        with mock.patch.object(dialog, "_choose_permissions", return_value=1):
            dialog.upload_button.click()
        deadline = time.monotonic() + 10
        while dialog.upload_state != "sent" and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertEqual(len(sent), 1)
        text = sent[0]
        # What goes is what was shown, annex included.
        self.assertEqual(text, dialog.report())
        self.assertIn("silux-annex", text)
        for value, what in {**MADE_UP, **this_machine()}.items():
            with self.subTest(what=what):
                self.assertNotIn(value, text, what)


if __name__ == "__main__":
    unittest.main()
