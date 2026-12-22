"""The desktop and the graphical session, also without logind.

Under runit or sysvinit nobody sets XDG's variables; what the display
manager sets and the display itself still say it. What stays unknown hides
and is said, never «?» nor a dash.
"""

import unittest

from silux.i18n import _
from silux.providers.system import desktop, session_type
from tests import pantalla, qt
from tests.test_absent_rows import _dashed
from tests.test_equipos import EQUIPOS, foto, shared_snapshot, volcados


class TestTheFallbacks(unittest.TestCase):

    def test_desktop(self):
        self.assertEqual(desktop({"XDG_CURRENT_DESKTOP": "XFCE"}), "XFCE")
        self.assertEqual(desktop({"DESKTOP_SESSION": "icewm-session"}), "icewm-session")
        self.assertEqual(desktop({"GDMSESSION": "/usr/share/xsessions/plasma"}), "plasma")
        self.assertIsNone(desktop({"XDG_CURRENT_DESKTOP": "", "SHELL": "/bin/bash"}))

    def test_the_default_session_names_no_desktop(self):
        # antiX on an Atom N470: Home said its desktop was «lightdm-xsession».
        for name in ("lightdm-xsession", "/usr/share/xsessions/lightdm-xsession",
                     "Xsession", "default", "custom"):
            with self.subTest(name=name):
                self.assertIsNone(desktop({"DESKTOP_SESSION": name, "GDMSESSION": name}))
        # The next variable may still say it.
        self.assertEqual(desktop({"DESKTOP_SESSION": "default", "GDMSESSION": "icewm"}), "icewm")

    def test_the_desktop_in_xdgs_list(self):
        # From two reports: Debian's Cinnamon and Ubuntu's GNOME, as they set
        # the variable.
        self.assertEqual(desktop({"XDG_CURRENT_DESKTOP": "X-Cinnamon",
                                  "DESKTOP_SESSION": "cinnamon"}), "Cinnamon")
        self.assertEqual(desktop({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}), "GNOME")
        # A desktop built on another goes by its own name.
        self.assertEqual(desktop({"XDG_CURRENT_DESKTOP": "Budgie:GNOME"}), "Budgie")
        self.assertEqual(desktop({"XDG_CURRENT_DESKTOP": "sway"}), "sway")

    def test_session(self):
        self.assertEqual(session_type({"XDG_SESSION_TYPE": "wayland"}), "wayland")
        self.assertEqual(session_type({"DISPLAY": ":0"}), "x11")
        self.assertEqual(session_type({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}),
                         "wayland")
        self.assertIsNone(session_type({}))

    def test_a_tty_with_a_display(self):
        # From a report: Debian 13's Cinnamon, with the session «tty» while
        # Silux ran on display :0.
        self.assertEqual(session_type({"XDG_SESSION_TYPE": "tty", "DISPLAY": ":0",
                                       "WAYLAND_DISPLAY": None}), "x11")
        self.assertEqual(session_type({"XDG_SESSION_TYPE": "tty", "DISPLAY": ":0",
                                       "WAYLAND_DISPLAY": "wayland-0"}), "wayland")
        # Without one, it is a console (our QEMU dump).
        self.assertEqual(session_type({"XDG_SESSION_TYPE": "tty"}), "tty")


class TestOnTheSystemPage(unittest.TestCase):

    def test_a_dash_only_with_its_why(self):
        # Unknown, the desktop or the session is «—» with why on hover,
        # never a bare dash.
        qt.app()
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            with self.subTest(folder.name), pantalla.Ventana(snapshot) as window:
                window.select_section("Sistema")
                page = window.stack.currentWidget()
                for key, value in (("sys.kernel.desktop", snapshot.system.desktop),
                                   ("sys.field.session", snapshot.system.session_type)):
                    label = page.kernel.value_label(_(key))
                    self.assertEqual(_dashed(page.kernel, (key,)) == [key], not value, key)
                    self.assertEqual(label.explained(), not value, key)

    def test_cinnamon_without_its_prefix(self):
        qt.app()
        snapshot = shared_snapshot(EQUIPOS / "celeron-g3900")
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Sistema")
            page = window.stack.currentWidget()
            self.assertEqual(page.kernel.value_label(_("sys.kernel.desktop")).full_text(),
                             "Cinnamon")


if __name__ == "__main__":
    unittest.main()
