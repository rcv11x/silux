"""The System page's vulnerabilities, as two testers' reports showed them.

The list was titled «Las mitigadas» and listed «Vulnerable: No microcode»
too; and a status the kernel does not know («Unknown: No mitigations», in
a QEMU guest) counted nowhere: 17 known, 8 + 6 + 2 said.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, foto, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None


@unittest.skipIf(QApplication is None, "sin PySide6")
class TestTheVulnerabilities(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()

    def _page(self, equipo):
        from silux.settings import Preferences
        from silux.ui import theme
        from silux.ui.pages.system import SystemPage

        pagina = SystemPage(theme.palette_for(self.app, "dark"), Preferences().normalized())
        self.addCleanup(pagina.deleteLater)
        pagina.show()
        pagina.apply(shared_snapshot(EQUIPOS / equipo))
        self.app.processEvents()
        return pagina

    def test_the_list_is_not_called_the_mitigated_ones(self):
        pagina = self._page("qemu-kvm")
        self.assertNotIn("mitigadas", pagina.vuln_fold.boton.text().lower())

    def test_every_known_one_is_counted_somewhere(self):
        pagina = self._page("qemu-kvm")
        valores = pagina.security._values
        cuentas = [valores[_(k)].full_text() for k in
                   ("sys.vuln.unaffected", "sys.vuln.mitigated", "sys.vuln.open",
                    "sys.vuln.unknown")]
        numeros = [int(c) if c.isdigit() else 0 for c in cuentas]
        self.assertEqual(sum(numeros), int(valores[_("sys.vuln.known")].full_text()))
        self.assertEqual(numeros[3], 1)

    def test_one_the_kernel_doesnt_know_isnt_listed_as_affecting(self):
        """The list is of those that affect this processor; one the kernel
        doesn't know about («mmio_stale_data: Unknown: No mitigations» on a
        Samsung 300E) is counted, and its words go to that count's tooltip."""
        unknown = next(v for v in shared_snapshot(EQUIPOS / "qemu-kvm").system.vulnerabilities
                       if v.state == "unknown")
        pagina = self._page("qemu-kvm")
        self.assertNotIn(unknown.name, pagina.vulns._values)
        self.assertIn(f"{unknown.name}: {unknown.status}",
                      pagina.security._values[_("sys.vuln.unknown")].toolTip())

    def test_without_unknown_ones_the_row_does_not_show(self):
        pagina = self._page("5800x3d")
        self.assertFalse(pagina.security._values[_("sys.vuln.unknown")]
                         .isVisibleTo(pagina.security))


if __name__ == "__main__":
    unittest.main()
