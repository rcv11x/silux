"""NixOS's kernel command line names the machine, and it is covered.

A NixOS report carried its machine's name (December 2026): its kernel line
starts the system with `init=/nix/store/<hash>-nixos-system-<name>-<label>
/init`, and `<name>` is `system.name`, the host name unless set otherwise
(nixpkgs, nixos/modules/system/activation/top-level.nix). The hash is of
that machine's own configuration. Both go, wherever the line is shown.
"""

import unittest

from silux import privacidad

LINE = ("initrd=\\EFI\\nixos\\abc-initrd-linux-7.3.7-initrd.efi "
        "init=/nix/store/0123456789abcdfghijklmnpqrsvwxyz-nixos-system-ana-pc-2-"
        "26.11.20261203.dd3cfca/init amd_pstate=active loglevel=4")


class TestTheSystemsPath(unittest.TestCase):

    def test_the_name_and_the_hash_go(self):
        hidden = " ".join(privacidad.hide_cmdline_identifiers(LINE))
        self.assertNotIn("ana-pc", hidden)
        self.assertNotIn("0123456789abcdfghijklmnpqrsvwxyz", hidden)
        self.assertIn("init=/nix/store/…-nixos-system-…/init", hidden)

    def test_every_other_parameter_stays(self):
        hidden = privacidad.hide_cmdline_identifiers(LINE)
        self.assertEqual(len(hidden), 4)
        self.assertIn("amd_pstate=active", hidden)
        self.assertIn("loglevel=4", hidden)

    def test_another_systems_line_is_untouched(self):
        line = "BOOT_IMAGE=/vmlinuz-7.0.0-44-generic ro quiet splash"
        self.assertEqual(privacidad.hide_cmdline_identifiers(line), tuple(line.split()))


if __name__ == "__main__":
    unittest.main()
