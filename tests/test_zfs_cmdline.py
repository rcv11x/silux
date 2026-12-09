"""A ZFS root's kernel command line names its pool and datasets, and they are covered.

Booting from ZFS, the kernel line says which pool and which dataset to
mount, and the names are the owner's own. A report from a ZFS machine
carried them (December 2026): `zfs=<pool>/ROOT/<name>`. The spl module's
`spl_hostid` is the host id the pools are tied to, one per machine.
"""

import unittest

from silux import privacidad

ARCH = ("initrd=\\initramfs-linux-cachyos.img zfs=tank/ROOT/ana-desktop rw "
        "nowatchdog spl.spl_hostid=0x1a2b3c4d zfs.zfs_arc_max=4294967296")
DEBIAN = "BOOT_IMAGE=/vmlinuz-6.12 rpool=tank bootfs=tank/ROOT/ana-desktop ro"
ILLUMOS_STYLE = "BOOT_IMAGE=/vmlinuz -B zfs-bootfs=tank/ROOT/ana-desktop,bootpath=x quiet"


def hidden(line: str) -> str:
    return " ".join(privacidad.hide_cmdline_identifiers(line))


class TestThePoolAndTheDatasets(unittest.TestCase):

    def test_archs_zfs_parameter(self):
        text = hidden(ARCH)
        self.assertNotIn("tank", text)
        self.assertNotIn("ana-desktop", text)
        self.assertIn("zfs=…", text)

    def test_debians_rpool_and_bootfs(self):
        text = hidden(DEBIAN)
        self.assertNotIn("tank", text)
        self.assertIn("rpool=…", text)
        self.assertIn("bootfs=…", text)

    def test_the_bootfs_given_with_dash_b(self):
        self.assertNotIn("tank", hidden(ILLUMOS_STYLE))

    def test_the_host_id_goes(self):
        text = hidden(ARCH)
        self.assertNotIn("0x1a2b3c4d", text)
        self.assertIn("spl.spl_hostid=…", text)

    def test_what_names_nobody_stays(self):
        parameters = privacidad.hide_cmdline_identifiers(ARCH)
        self.assertEqual(len(parameters), 6)
        self.assertIn("zfs.zfs_arc_max=4294967296", parameters)
        self.assertIn("nowatchdog", parameters)


if __name__ == "__main__":
    unittest.main()
