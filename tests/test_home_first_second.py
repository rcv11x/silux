"""Home is laid out once: what the second reading brings has its room from the
first. A second after opening it the row under the charts went from two
columns to one, and everything moved: the drives' and the network's rates come
with the second reading and asked for their width only then.

And its line on the drives: the space that isn't mounted is said, as Storage
says it, or it read as taken. Never of a disk something mounted lives on
outside a single partition.

The cases: every dump; swap partitions and ZFS, in use though not mounted;
nothing mounted; everything mounted; one drive and several; no rates; a
whole disk mounted, a RAID, a volume group and a btrfs on two disks.
"""

import json
import pathlib
import shutil
import tempfile
import unittest

from silux import render, volcado
from silux.collector import Collector
from silux.model import to_jsonable
from tests import geometry, qt
from tests.interval import fake_clock, next_snapshot
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

# The size of a window nobody has touched, and a laptop's screen.
WINDOWS = ((900, 680), (1366, 768))

# The dumps with a disk mounted whole, without partitions: a btrfs with 3.6 TB
# taken and an exFAT drive.
MOUNTED_WHOLE = ("ryzen9-7950x", "i5-8600k")


def _first_and_second(folder):
    with volcado.mounted(folder), fake_clock() as clock:
        collector = Collector()
        try:
            return collector.snapshot(), next_snapshot(collector, clock)
        finally:
            collector.close()


def _window(test, width: int, height: int):
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.app import MainWindow

    app = qt.app()
    test.addCleanup(qt.reset_theme)
    preferences = Preferences(window_width=width, window_height=height).normalized()
    theme.apply(app, "dark", "normal", theme.letter_size("auto", width, height))
    window = MainWindow(preferences)
    window.resize(width, height)
    window.show()
    return window


class TestTheSecondReadingMovesNothing(unittest.TestCase):

    def _stays(self, folder):
        first, second = _first_and_second(folder)
        self.assertTrue(first.first_reading)
        for width, height in WINDOWS:
            with self.subTest(window=f"{width}x{height}"):
                window = _window(self, width, height)
                home = window.home_page
                cards = (home.cpu, home.gpu, home.memoria, home.discos, home.red)

                def places():
                    geometry.settle(qt.app(), 6)
                    return [(card.isVisibleTo(home), card.x(), card.y(), card.width(),
                             card.height()) for card in cards]
                window._on_sample(first)
                before = places()
                charts = [card.grafica.isVisibleTo(home) for card in cards
                          if card.grafica is not None]
                window._on_sample(second)
                after = places()
                # The columns, always; as wide to the pixel too, unless the
                # page came to fit whole without a chart and lost its side bar.
                self.assertEqual([(shown, x > 0) for shown, x, _y, _w, _h in before],
                                 [(shown, x > 0) for shown, x, _y, _w, _h in after])
                bar = home.verticalScrollBar().sizeHint().width()
                for (_s, x, _y, w, _h), (_s2, x2, _y2, w2, _h2) in zip(before, after):
                    self.assertLessEqual(max(abs(x - x2), abs(w - w2)), bar)
                # And the heights, unless a chart that gets no point goes
                # (`keep_the_chart`): its room was kept for the reading that
                # didn't come.
                if charts == [card.grafica.isVisibleTo(home) for card in cards
                              if card.grafica is not None]:
                    self.assertEqual(before, after)
                # The processor's goes only here: a dump's /proc/stat stands
                # still. The graphics card's, only where its usage was on its
                # way and its driver doesn't give it: not where it was known
                # from the first to wait for permissions.
                if first.gpus and charts[1] != home.gpu.grafica.isVisibleTo(home):
                    self.assertIsNone(
                        first.permission_note(f"gpus.{first.working_gpu}.usage"))
                qt.close_and_delete(window)


per_dump(TestTheSecondReadingMovesNothing, "it_stays", TestTheSecondReadingMovesNothing._stays)


class TestTheSpaceNotMounted(unittest.TestCase):

    def _says_what_storage_says(self, folder):
        snapshot = shared_snapshot(folder)
        if not snapshot.disks:
            return
        window = _window(self, 505, 700)
        self.addCleanup(qt.close_and_delete, window)
        window._on_sample(snapshot)
        geometry.settle(qt.app())
        line = window.home_page.discos.detalle
        text = line.text() or window.home_page.discos.nombre.text()
        window.select_section("Almacenamiento")
        geometry.settle(qt.app())
        storage = {segment.key: segment.value
                   for segment in window.storage_page._segmentos(snapshot.disks)}
        window.select_section("Inicio")
        geometry.settle(qt.app())
        free = sum(p.free_bytes or 0 for d in snapshot.disks for p in d.mounted_partitions)
        mounted = any(d.mounted_partitions for d in snapshot.disks)
        unmounted = storage.get("unmounted", 0)
        if folder.name in MOUNTED_WHOLE:
            # Storage's bar counts it, and Home doesn't say what isn't so.
            self.assertTrue(unmounted)
            unmounted = 0
        if not mounted:
            self.assertTrue(text.startswith("Ninguna partición montada · "), text)
            self.assertNotIn("sin montar", text)
        else:
            self.assertEqual(storage["free"], free)
            self.assertTrue(text.startswith(f"{render.decimal_size(free)} libres · "), text)
            self.assertEqual(f" · {render.decimal_size(unmounted)} sin montar · " in text,
                             bool(unmounted), text)
            self.assertEqual("sin montar" in text, bool(unmounted), text)
        # Whole at the narrowest window: on as many lines as it takes.
        if line.isVisibleTo(window.home_page):
            self.assertGreaterEqual(line.height(), line.heightForWidth(line.width()))
            self.assertLessEqual(line.width(), window.home_page.discos.width())

    def _changed(self, table, devices=(), btrfs=()):
        """What Home says of the i5-10400's drive (three partitions) with this
        /proc/mounts, `devices` (each name and what is under it) and one btrfs
        on these."""
        source = EQUIPOS / "i5-10400"
        folder = pathlib.Path(tempfile.mkdtemp(prefix="silux-mounts-"))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        shutil.copytree(source, folder / "dump", symlinks=True)
        dump = folder / "dump"
        (dump / "proc/mounts").write_text("".join(f"{line} rw 0 0\n" for line in table))
        for name, below, *parts in devices:
            real = dump / "sys/devices/virtual/block" / name
            for part in below:
                (real / "slaves" / part).mkdir(parents=True)
            for part in parts:
                (real / part).mkdir()
            (dump / "sys/block" / name).symlink_to(f"../devices/virtual/block/{name}")
        for name in btrfs:
            (dump / "sys/fs/btrfs/0000/devices" / name).mkdir(parents=True)
        with volcado.mounted(dump):
            collector = Collector()
            try:
                snapshot = collector.snapshot()
            finally:
                collector.close()
        window = _window(self, 900, 680)
        self.addCleanup(qt.close_and_delete, window)
        window._on_sample(snapshot)
        line = window.home_page.discos
        self.assertIn(" libres · ", line.detalle.text() or line.nombre.text())
        # Neither in the JSON nor in the report: only Home asks for it.
        self.assertNotIn("mounted_elsewhere", json.dumps(to_jsonable(snapshot)))
        return "sin montar" in (line.detalle.text() or line.nombre.text())

    def test_not_said_of_what_is_mounted_outside_a_partition(self):
        boot = "/dev/sda2 /boot ext4"
        self.assertTrue(self._changed([boot]))
        for case, arguments in {
                "raid": ([boot, "/dev/md0 / ext4"], [("md0", ["sda3"])]),
                "volume group": ([boot, "/dev/dm-0 / ext4"], [("dm-0", ["sda1", "sda3"])]),
                "volume group on a raid": ([boot, "/dev/dm-0 / ext4"],
                                           [("dm-0", ["md0"]), ("md0", ["sda3"])]),
                # The board's own RAID (Intel RST): it has partitions, and
                # what is under is the RAID's, not theirs.
                "a raid's partition": ([boot, "/dev/md126p1 / ext4"],
                                       [("md126", ["sda3"], "md126p1")]),
                "encrypted on one": ([boot, "/dev/dm-0 / ext4"],
                                     [("dm-0", ["md126p1"]), ("md126", ["sda3"], "md126p1")]),
                "btrfs on one": ([boot, "/dev/md126p1 / btrfs"],
                                 [("md126", ["sda3"], "md126p1")], ["md126p1"]),
                "a bcache's partition": ([boot, "/dev/bcache0p1 / ext4"],
                                         [("bcache0", ["sda3"], "bcache0p1")]),
                "btrfs on two": ([boot, "/dev/sda1 / btrfs"], (), ["sda1", "sda3"]),
                "whole disk": ([boot, "/dev/sda / ext4"],)}.items():
            with self.subTest(case=case):
                self.assertFalse(self._changed(*arguments))

    def test_still_said_with_one_partition_under_it(self):
        for case, arguments in {
                "encrypted": ([" ".join(("/dev/dm-0", "/", "ext4"))], [("dm-0", ["sda2"])]),
                "btrfs on one": (["/dev/sda2 / btrfs"], (), ["sda2"])}.items():
            with self.subTest(case=case):
                self.assertTrue(self._changed(*arguments))

    def test_as_many_as_there_are(self):
        """So that the rule doesn't quietly stop finding any."""
        said = [folder.name for folder in volcados()
                for snapshot in (shared_snapshot(folder),)
                if any(d.mounted_partitions for d in snapshot.disks)
                and render.space(snapshot.disks, snapshot.system.swaps)[-1]]
        self.assertGreaterEqual(len(said), 38)

    def test_a_swap_partition_and_zfs_are_in_use(self):
        with_swap = 0
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            if not any(d.mounted_partitions for d in snapshot.disks):
                continue
            _used, _free, _reserved, swap, unmounted = render.space(
                snapshot.disks, snapshot.system.swaps)
            if (swap or render.in_zfs_pool(snapshot.disks)) and not unmounted:
                with_swap += 1
        self.assertGreater(with_swap, 0)


per_dump(TestTheSpaceNotMounted, "as_storage_says_it",
         TestTheSpaceNotMounted._says_what_storage_says)


if __name__ == "__main__":
    unittest.main()
