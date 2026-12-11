"""What a virtual machine doesn't have is hidden and named, never a dash.

A tester's Proxmox VM (December 2026) read «Frecuencia: —» and «Temperatura:
—» in the CPU header and «BIOS de video: —» under its Virtio GPU. The
hypervisor gives no clock or sensor, and the emulated card no video BIOS:
those rows go, and a notice or the foot says why.
"""

import unittest

from tests import screens
from tests.test_equipos import EQUIPOS

VMS = ("qemu-kvm", "qemu-kvm-virtio")


class TestVirtualMachineRows(unittest.TestCase):

    def test_no_dash_for_what_a_vm_does_not_have(self):
        for dump in VMS:
            with self.subTest(dump=dump):
                cpu = screens.section(EQUIPOS / dump, "CPU")
                graphics = screens.section(EQUIPOS / dump, "Gráficos")
                self.assertNotIn("- Frecuencia: —", cpu)
                self.assertNotIn("- Temperatura: —", cpu)
                self.assertNotIn("- BIOS de video: —", graphics)

    def test_memory_asks_for_no_permissions_for_modules_it_says_do_not_exist(self):
        # «Memoria de una máquina virtual: no hay módulos que leer» sat above
        # «Lo que falta necesita permisos» for the SMBIOS table (B5).
        for dump in VMS:
            with self.subTest(dump=dump):
                memory = screens.section(EQUIPOS / dump, "Memoria")
                self.assertIn("no hay módulos que leer", memory)
                self.assertNotIn("Lo que falta necesita permisos", memory)

    def test_each_one_is_named(self):
        for dump in VMS:
            with self.subTest(dump=dump):
                cpu = screens.section(EQUIPOS / dump, "CPU")
                graphics = screens.section(EQUIPOS / dump, "Gráficos")
                self.assertIn("El hipervisor no expone la frecuencia del procesador.", cpu)
                self.assertIn("El hipervisor no expone la temperatura del procesador.", cpu)
                self.assertIn("no da más datos de esta tarjeta.", graphics)


if __name__ == "__main__":
    unittest.main()
