"""A mount path as /proc/mounts writes it, unescaped the same way everywhere.

The kernel writes a space, a tab, a line break, a backslash and a # in octal
(Linux 6.18, fs/proc_namespace.c, mangle()). Storage, the disk test and the
dumper each undid some of them, storage only the space and the tab.
"""

import unittest

from silux import sysroot
from silux.providers import storage


class TestUnescapeMount(unittest.TestCase):

    def test_every_character_the_kernel_escapes(self):
        self.assertEqual(sysroot.unescape_mount(r"/media/a\040b\011c\012d\134e\043f"),
                         "/media/a b\tc\nd\\e#f")

    def test_a_backslash_followed_by_digits_stays_one(self):
        # A folder named «a\040» (a backslash and three digits) is written
        # «a\134040»: one backslash, not a space.
        self.assertEqual(sysroot.unescape_mount(r"/media/a\134040"), "/media/a\\040")

    def test_what_isnt_an_escape_is_left_alone(self):
        self.assertEqual(sysroot.unescape_mount(r"/media/a\041b"), r"/media/a\041b")

    def test_storage_lists_a_mount_with_a_backslash_and_a_hash(self):
        table = ("/dev/sdb1 /media/Back\\134up\\0431 ext4 rw,relatime 0 0\n"
                 "/dev/sdc1 /media/My\\040Disk exfat rw,relatime 0 0\n")
        self.assertEqual(storage.device_mounts(table), ["/media/Back\\up#1", "/media/My Disk"])


if __name__ == "__main__":
    unittest.main()
