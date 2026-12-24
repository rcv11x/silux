"""A PCI device's name in sysfs: domain, bus, device and function.

The kernel writes it with `pci_name()` (`"%04x:%02x:%02x.%d"`, Linux 7.3): the
domain is at least four hex digits, not exactly four. Intel's VMD (RST, the
default on many laptops since Tiger Lake) puts the drives behind it in
domains from 0x10000, and a disk there was taken for its controller.
"""

import re

# A 32-bit domain is eight hex digits at most; the function, 0 to 7.
PCI_NAME = re.compile(r"[0-9a-f]{4,8}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")

# The only link widths PCIe has. Any other figure in sysfs is a sentinel,
# not a value.
PCIE_WIDTHS = frozenset({1, 2, 4, 8, 12, 16, 32})

# Whose ports are a hypervisor's, made up with its own figures: Red Hat's
# (QEMU, on ARM too, where nothing else says it is a guest), VMware's and
# Parallels's, as pci.ids (2026.12.03) names them.
VIRTUAL_PORTS = frozenset({"0x1b36", "0x15ad", "0x1ab8"})


def is_pci_name(name: str) -> bool:
    """Whether a sysfs folder's name is a PCI device's."""
    return PCI_NAME.fullmatch(name) is not None
