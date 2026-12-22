"""The report and «Copiar como texto» say the same however wide the window is.

Both are read from the window's pages. A table's column with no room there
was missing from the report too: whatever a page leaves out for want of room
is still a datum of the machine. Every page and table goes through here, and
so will the next one. The JSON is made from the snapshot, with no window.
"""

import unittest
from unittest import mock

from silux.ui import full_report
from silux.ui.app import MainWindow
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# Those with the widest tables: several drives and monitors, an NVIDIA card,
# many USB devices, core types, a server's modules, a battery, no graphics.
DUMPS = ("7800x3d", "ryzen9-3900x", "core-ultra9-285k", "ryzen7-5800x-4070tis",
         "i7-12700kf", "ryzen5-4600h", "custom-apu-0405", "qemu-kvm-virtio")


def _report(snapshot, width: int, height: int) -> str:
    resize = MainWindow.resize

    def fixed(window, *_size):
        resize(window, width, height)

    with mock.patch.object(MainWindow, "resize", fixed):
        return full_report.build(snapshot, inside_app=True)


class TestTheSameAtAnyWidth(unittest.TestCase):
    pass


def _same(self, dump):
    qt.app()
    snapshot = shared_snapshot(EQUIPOS / dump)
    wide = _report(snapshot, 1920, 1080).splitlines()
    for size in ((640, 480), (900, 680)):
        with self.subTest(size=size):
            self.assertEqual(_report(snapshot, *size).splitlines(), wide)


for _dump in DUMPS:
    def _test(self, dump=_dump):
        _same(self, dump)
    setattr(TestTheSameAtAnyWidth, f"test_{_dump.replace('-', '_')}", _test)


if __name__ == "__main__":
    unittest.main()
