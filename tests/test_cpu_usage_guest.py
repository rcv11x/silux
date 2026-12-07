"""A virtual machine's time is counted once.

/proc/stat's guest and guest_nice are already inside user and nice
(proc(5)). Added again, a thread running a virtual machine half the time
read 66.7 % instead of 50 %.
"""

import pathlib
import tempfile
import unittest
from unittest import mock

from silux.providers import procfs

# user nice system idle iowait irq softirq steal guest guest_nice: half of
# the time in the virtual machine, the other half idle.
STAT = """cpu  50 0 0 50 0 0 0 0 50 0
cpu0 50 0 0 50 0 0 0 0 50 0
intr 0
"""


class TestGuestTime(unittest.TestCase):

    def test_counted_once(self):
        with tempfile.TemporaryDirectory() as root:
            stat = pathlib.Path(root) / "stat"
            stat.write_text(STAT)
            with mock.patch.object(procfs.sysroot, "path", lambda _p: stat):
                times = procfs.times()
        total, idle = times["cpu0"]
        self.assertEqual((total, idle), (100, 50))
        self.assertEqual((total - idle) / total, 0.5)


if __name__ == "__main__":
    unittest.main()
