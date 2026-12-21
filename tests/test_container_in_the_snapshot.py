"""The container Silux runs in, said where it changes how the rest reads.

In a container the distribution is the container's, and the kernel, the
hardware and the sensors the host's: the snapshot says which container (`system.container`, in the JSON
and `--get`), the report's header has a row for it as for a virtual machine,
and System and the terminal show it. No dump comes from a container: each
case is a real dump with the file its runtime leaves (Docker's `/.dockerenv`,
Podman's `/run/.containerenv`, Toolbx's `/run/.toolboxenv`).
"""

import contextlib
import pathlib
import shutil
import unittest

from silux import render, report, volcado
from silux.collector import Collector
from silux.i18n import _
from silux.model import to_jsonable
from tests import pantalla, qt
from tests.interval import second_snapshot
from tests.test_equipos import EQUIPOS, shared_snapshot


@contextlib.contextmanager
def _mounted(dump: str):
    with volcado.mounted(EQUIPOS / dump) as root:
        yield pathlib.Path(root)


def _snapshot(dump: str, marks=(), drop=()):
    """A real dump with a container's marks put in or folders taken out."""
    with _mounted(dump) as root:
        for mark in marks:
            path = root / mark.lstrip("/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
        for folder in drop:
            target = root / folder.lstrip("/")
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.exists():
                shutil.rmtree(target)
        collector = Collector()
        try:
            return second_snapshot(collector)
        finally:
            collector.close()


class TestTheField(unittest.TestCase):

    def test_which_container(self):
        for marks, kind in (((), None),
                            (("/.dockerenv",), "docker"),
                            (("/run/.containerenv",), "podman"),
                            (("/run/.containerenv", "/run/.toolboxenv"), "toolbx")):
            with self.subTest(kind=kind):
                self.assertEqual(_snapshot("i5-10400", marks).system.container, kind)

    def test_no_dump_is_in_one(self):
        for dump in ("i5-10400", "qemu-kvm", "ryzen7-5800x"):
            with self.subTest(dump):
                self.assertIsNone(shared_snapshot(EQUIPOS / dump).system.container)

    def test_in_the_json_and_get(self):
        from silux import cli

        snapshot = _snapshot("i5-10400", ("/.dockerenv",))
        self.assertEqual(to_jsonable(snapshot)["system"]["container"], "docker")
        self.assertEqual(cli.got(snapshot, ["system.container"], identifiers=False)[0],
                         ["docker"])


class TestTheDump(unittest.TestCase):

    def test_the_tools_marks_go_empty(self):
        # Looked at only for being there, like Podman's, which holds the
        # container's name: a dump keeps them, empty.
        import tempfile

        for mark in ("run/.toolboxenv", "run/.containersetupdone"):
            with self.subTest(mark), _mounted("i5-10400") as root, \
                    tempfile.TemporaryDirectory() as out:
                (root / mark).parent.mkdir(parents=True, exist_ok=True)
                (root / mark).write_text("name=someones-box\n")
                folder = volcado.dump("otro", pathlib.Path(out), own={})
                self.assertEqual((folder / mark).read_bytes(), b"")


class TestWhereItIsSaid(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.inside = _snapshot("i5-10400", ("/run/.containerenv", "/run/.toolboxenv"))
        cls.outside = shared_snapshot(EQUIPOS / "i5-10400")

    def test_the_reports_header(self):
        # As the project writes it; the JSON keeps «toolbx».
        row = f"- **{_('report.head.container')}:** Toolbx"
        self.assertIn(row, report.header(self.inside, anonymous=True, translate=_))
        self.assertNotIn(_("report.head.container"),
                         report.header(self.outside, anonymous=True, translate=_))

    def test_an_unnamed_one(self):
        self.assertEqual(render.container_name("container-other"),
                         _("report.head.container.unknown"))

    def test_the_terminal(self):
        from silux import cli

        for snapshot, shown in ((self.inside, True), (self.outside, False)):
            with self.subTest(shown=shown):
                text = cli.dump(snapshot, cli.Style(enabled=False))
                self.assertEqual(_("sys.kernel.container") in text, shown)

    def test_the_system_page(self):
        qt.app()
        for snapshot, shown in ((self.inside, True), (self.outside, False)):
            with self.subTest(shown=shown), pantalla.Ventana(snapshot) as window:
                window.select_section("Sistema")
                qt.app().processEvents()
                page = window.stack.currentWidget()
                label = page.kernel._values[_("sys.kernel.container")]
                self.assertEqual(not label.isHidden(), shown)
                if shown:
                    self.assertEqual(label.full_text(), "Toolbx")
                    self.assertIn(_("sys.tip.container"), label.toolTip())


if __name__ == "__main__":
    unittest.main()
