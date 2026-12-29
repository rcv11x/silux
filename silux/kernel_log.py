"""What of a kernel error may leave the machine.

A kernel error can hold any name: a disk's label, a file server, a program, a
network. So in everything anonymous (the report, its annex, a dump, the JSON,
the terminal, a screenshot) only what is known for certain goes out, and not
the other way round: which driver or part of the kernel wrote it, the device
it is about if it has the kernel's own form, and how many times. The window
shows each one whole.

A message whose words are known (`kernel_messages`) keeps them, with «…» for
what could be a name. Any other is «driver device: …»; a driver this list
doesn't have is «kernel», and a name of another form than a device's isn't
said. Applying it twice gives the same as once: the dump writes it, and
`privacidad.anonymize` reads it back.
"""

from __future__ import annotations

import functools
import re
from typing import Iterable, Optional

from . import harmless_errors, kernel_messages

HIDDEN = "…"
# The kernel's own: a message of its main part, or one whose driver isn't here.
KERNEL = "kernel"
# What goes before what the hardware reports as failing (a machine check, an
# ECC error): `HW_ERR` in Linux's include/linux/printk.h.
HARDWARE_ERROR = "[Hardware Error]"
# The longest a message of the kernel's can be (Linux 6.16,
# kernel/printk/internal.h, PRINTKRB_RECORD_MAX), with its escapes written.
LONGEST = 2048

# Who writes a message, as it begins: a driver's name (`dev_driver_string`,
# drivers/base/core.c: its bus or class if it has none) or a part of the
# kernel's `pr_fmt`. Each one is in Linux 6.16's code or among the modules a
# distribution builds from 7.3, but NVIDIA's (open-gpu-kernel-modules) and
# systemd, which writes in the same log. Only the exact name counts.
_WRITERS = frozenset("""
    amdgpu radeon nouveau i915 xe ast mgag200 simple-framebuffer vc4-drm v3d panfrost panthor
    lima virtio_gpu vmwgfx qxl bochs-drm amdxdna intel_vpu rockchip-drm drm kfd
    NVRM nvidia nvidia-modeset nvidia-drm nvidia_drm nvidia-gpu nvidia-uvm

    snd_hda_intel snd_hda_codec_hdmi snd_hda_codec_generic snd-usb-audio snd_rn_pci_acp3x
    snd_pci_acp6x snd_sof_amd_rembrandt sof-audio-pci-intel-tgl sof-audio-pci-intel-mtl
    snd_ctxfi snd_emu10k1 snd_hdsp snd_ice1712 snd_oxygen snd_virtuoso snd_via82xx snd_intel8x0

    r8169 r8152 e1000e e1000 igb igc ixgbe i40e ice atlantic tg3 bnx2 bnxt_en bnx2x sky2 skge
    alx atl1c atl1e atl1 forcedeth jme via-rhine 8139too 8139cp mlx4_core mlx5_core cdc_ether
    cdc_ncm cdc_mbim qmi_wwan ax88179_178a asix smsc95xx lan78xx macb bcmgenet virtio_net vmxnet3
    be2net cxgb4 sfc b44 ne2k-pci pcnet32 cfg80211 mac80211
    iwlwifi iwl4965 iwl3945 ath ath9k ath9k_htc ath5k ath10k_pci ath11k_pci ath12k_pci brcmfmac
    brcmsmac b43 b43legacy rtw88_8822be rtw88_8822ce rtw88_8821ce rtw88_8723de rtw89_8852ae
    rtw89_8852be rtw89_8852ce rtw89_8851be rtw89_8922ae rtl8xxxu rtl8188ee rtl8192ce rtl8192ee
    rtl8723be rtl8821ae mt7921e mt7925e mt7915e mt76x2e mt76x0e mt76x2u mt7921u rt2800pci
    rt2800usb mwifiex_pcie carl9170 zd1211rw p54usb Bluetooth btusb btintel btrtl hci_uart_bcm

    nvme ahci ata_piix ata_generic pata_amd pata_atiixp pata_jmicron pata_marvell pata_via sata_nv
    sata_sil sata_sil24 sata_via sata_mv sata_promise libata scsi sd sr st sg uas usb-storage
    megaraid_sas mpt3sas mptsas aacraid hpsa smartpqi arcmsr mvsas isci virtio_blk sdhci-pci
    sdhci-acpi mmcblk rtsx_pci rtsx_usb floppy vmd loop zram zswap bcache device-mapper
    md md/raid md/raid0 md/raid1 md/raid10
    EXT2-fs EXT4-fs BTRFS XFS F2FS-fs FAT-fs exFAT-fs ntfs3 JBD2 JFS UDF-fs ISOFS bcachefs squashfs
    overlayfs fuse CIFS NFS NFSD nfs lockd RPC libceph vboxsf virtio-fs VFS

    usb usbcore usbhid usb_storage xhci_hcd ehci-pci ohci-pci uhci_hcd dwc3 dwc2 cdc_acm cdc_wdm
    usblp uvcvideo ucsi_acpi thunderbolt ftdi_sio cp210x ch341-uart pl2303 powermate xpad
    hid hid-generic hid-multitouch hid-steam logitech-djreceiver logitech-hidpp-device hid-sensor-hub
    i2c_hid_acpi wacom elan_i2c atkbd psmouse i8042 input corsair-psu corsair-cpro nzxt-kraken2
    nzxt-kraken3

    pci pcieport dpc aer shpchp pciehp i2c i2c_designware i2c_designware-pci i801_smbus
    piix4_smbus spi_master spi-nor intel-spi platform acpi pnp thermal faux_driver iTCO_wdt
    sp5100-tco tpm_tis tpm_crb nct6775 it87 k10temp coretemp jc42 spd5118 ee1004 asus_wmi
    asus-nb-wmi asus_ec_sensors asus_wmi_sensors dell-smbios dell_smm_hwmon dell-wmi-sysman hp-wmi
    hp_bioscfg ideapad_acpi thinkpad_acpi acer-wmi msi-ec gigabyte-wmi samsung-galaxybook applesmc
    intel_pmc_core intel_rapl_msr intel_rapl_common intel-lpss mei_me ccp amd_pmf amd-pmf amd_pmc
    amd_sfh pcie_mp2_amd opt3001 bmc150_accel_i2c cros-ec-dev cros_ec_lpcs intel_ish_ipc intel-hid
    intel-vbtn rtc_cmos vfio-pci virtio-pci parport_pc serial serial8250

    ACPI AMD-Vi DMAR OF PCI PM NMI EDAC TPM tpm efi efivars mce MCE microcode audit integrity ima
    cma cgroup cpufreq cpuidle clocksource firmware_class genirq iommu kvm kvm_amd kvm_intel
    memfd mm mtd nf_conntrack platform_profile power_supply pstore random rcu resctrl rfkill
    sched_ext SELinux smpboot swiotlb sysfs tsc tun watchdog workqueue x86/cpu x86/fpu x86/mce
    virt/tdx amd_pstate intel_pstate kernel systemd
""".split())

# A device's name, as the kernel and its buses give it: nothing in these forms
# is anybody's to choose but a number. Not a network's with its address in it
# («enx…»), nor one a tool makes from an ID (Docker's «br-…», ZeroTier's).
_DEVICE = re.compile(r"""
    [0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}(?:\.[0-7])?(?::pcie\d{3})?          # PCI
  | [0-9a-f]{2}:[0-9a-f]{2}\.[0-7]
  | \d{1,2}-\d{1,2}(?:\.\d{1,2}){0,5}(?::\d{1,2}\.\d{1,3}|-port\d{1,2})?    # USB: port, interface
  | usb\d{1,2}(?:-port\d{1,2})?
  | [0-9A-F]{4}:[0-9A-F]{4}:[0-9A-F]{4}\.[0-9A-F]{4}                        # HID: bus, maker, model
  | (?:i2c-)?(?=[A-Z]*\d)[A-Z]{3}[0-9A-Z]?[0-9A-F]{4}:[0-9a-f]{2}           # ACPI: its ID, which one
  | [0-9a-f]{2}:[0-9a-f]{2}                                                 # PnP
  | (?:sd|hd|vd)[a-z]{1,3}\d{0,3} | nvme\d{1,3}(?:n\d{1,3}(?:p\d{1,3})?)?
  | mmcblk\d{1,2}(?:p\d{1,3}|boot\d)? | (?:dm-|md|loop|sr|fd|zram|zd|nbd)\d{1,4}
  | \d{1,3}:\d{1,3}:\d{1,3}:\d{1,5} | ata\d{1,3}(?:\.\d{2})? | (?:host|target)\d{1,3}(?::\d+:\d+)?
  | (?:hci|phy|card|cpu|i2c-|spi|event|input|tty|ttyS|ttyUSB|thermal_zone|kfd|renderD|vcpu)\d{1,4}
  | (?:eth|wlan|wwan|usb)\d{1,3} | (?:en|wl|ww)(?:o\d{1,3}|(?:P\d{1,5})?p\d{1,3}s\d{1,3}(?:f\d)?)
  | (?:DP|HDMI-A|DVI-[DIA]|VGA|eDP|LVDS|DSI|Virtual|Writeback)-\d{1,2}
""", re.VERBOSE)

# «driver device: …», «driver: device: …», «XFS (dm-0): …» and «BTRFS error
# (device sda3): …», which keeps that it is an error or a warning. A program's
# has its number: «systemd[1]: …».
_WHO = re.compile(r"(?P<who>[A-Za-z0-9][\w/-]{0,40})(?:\[\d{1,7}\])?(?P<rest>[ :(].*|$)", re.S)
_ON_A_DEVICE = re.compile(r"(?P<between>:? )(?P<device>[^\s()]{2,40}?)(?=:? |:?$)")
_IN_BRACKETS = re.compile(r"(?P<kind>(?: (?:error|warning|critical|info))?) "
                          r"\((?P<said>(?:device )?)(?P<device>[^\s()]{2,40})[^()]{0,20}\)")
# DRM's old macro: «[drm:function [amdgpu]] *ERROR* …».
_DRM = re.compile(r"\[(?:drm)(?::\w+(?: \[(?P<module>\w+)\])?)?\]")


# What tells two messages of the same fault apart: addresses, numbers.
VARYING = re.compile(r"0x[0-9a-fA-F]+|\d+")
# Control characters but the tab: a message can carry one, as the ELF magic's
# 0x7F in «Invalid ELF header magic: != \x7fELF», which a page draws as a box.
_CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f]")


def written(message: str) -> str:
    """A message with its control characters written as codes: `\\x7f`."""
    return _CONTROL.sub(lambda found: f"\\x{ord(found.group()):02x}", message)


def is_device(name: str) -> bool:
    """Whether it has the form of a name the kernel gives a device."""
    return bool(_DEVICE.fullmatch(name))


def writer(name: str) -> Optional[str]:
    """The driver or part of the kernel of that name, if it is a known one."""
    return name if name in _WRITERS else None


def covered(message: str) -> str:
    """A kernel error with only what is known for certain: its words, if the
    whole of it is one of `kernel_messages`, or who wrote it. One that isn't
    a fault stays as it is if its pattern is the whole message, with no place
    for a name: what tells it from an error is that it is that one."""
    if harmless_errors.names_nobody(message):
        return message
    if len(message) <= LONGEST:
        message = written(message)
        for begins, pattern, pieces in _known():
            if message.startswith(begins) and (found := pattern.fullmatch(message)):
                return "".join(piece if hole is None else _told(hole, found[index])
                               for index, (piece, hole) in enumerate(pieces, 1))
    return _summary(message[:LONGEST])


# What each hole of `kernel_messages` may be. The ones not here are words, one
# of those written.
_HOLES = {
    "device": r"[^\s()\[\]]{1,40}?", "driver": r"[\w-]{1,40}|…",
    "n": r"[-+]?(?:0x[0-9a-fA-F]{1,9}|\d{1,12})", "x": r"[0-9a-fA-F]{1,8}",
    "long": r"0x[0-9a-fA-F]{1,16}",
    # drivers/edac/mce_amd.c, amd_decode_mce().
    "flags": r"(?:\|?(?:-|Over|CE|UE|MiscV|AddrV|PCC|TCC|SyndV|CECC|UECC|Deferred|Poison|Scrub))+",
    "error": r"-E[A-Z0-9]{2,15}|-\d{1,4}|AE_[A-Z_]{3,40}",
    "acpi": r"[\\^]*[A-Z_][A-Z0-9_]{0,3}(?:\.[A-Z_][A-Z0-9_]{0,3})*",
    "where": r"\(\d{8}/[a-z][a-z0-9]{2,9}-\d{1,4}\)", HIDDEN: r".*?",
}


@functools.cache
def _known() -> tuple[tuple[str, re.Pattern, tuple[tuple[str, Optional[str]], ...]], ...]:
    """Each message of `kernel_messages`: how it begins, its pattern, and its
    pieces, a text of its own or a hole. Only made when something is covered."""
    known = []
    for line in kernel_messages.KNOWN.splitlines():
        if not line or line.startswith("# "):
            continue
        pieces = [(text, None) if index % 2 == 0 else ("", text)
                  for index, text in enumerate(re.split(r"\{([^}]+)\}", line))]
        pattern = "".join(
            f"({re.escape(text)})" if hole is None
            else f"({_HOLES.get(hole) or '|'.join(re.escape(word) for word in hole.split('|'))})"
            for text, hole in pieces)
        known.append((pieces[0][0], re.compile(pattern, re.S), tuple(pieces)))
    return tuple(known)


def _told(hole: str, value: str) -> str:
    """What was in a hole, if it may be said."""
    if hole == HIDDEN:
        return HIDDEN
    if hole == "device":
        return value if is_device(value) or writer(value) else HIDDEN
    if hole == "driver":
        return writer(value) or HIDDEN
    return value


def _summary(message: str) -> str:
    """Who wrote it and about which device: «nouveau 0000:01:00.0: …»."""
    if HARDWARE_ERROR in message[:60]:
        return f"{HARDWARE_ERROR}: {HIDDEN}"
    if found := _DRM.match(message):
        return f"{writer(found['module'] or '') or 'drm'}: {HIDDEN}"
    # A disk's or a network's own line has no driver: «ata1.00: …».
    alone = re.match(r"[^\s()]{2,40}?(?=:(?: |$))", message)
    if alone and is_device(alone.group()):
        return f"{alone.group()}: {HIDDEN}"
    found = _WHO.match(message)
    if found is None:
        return f"{KERNEL}: {HIDDEN}"
    who, rest = writer(found["who"]) or KERNEL, found["rest"]
    if (on := _IN_BRACKETS.match(rest)) and is_device(on["device"]):
        return f"{who}{on['kind']} ({on['said']}{on['device']}): {HIDDEN}"
    if (on := _ON_A_DEVICE.match(rest)) and is_device(on["device"]):
        return f"{who}{on['between']}{on['device']}: {HIDDEN}"
    return f"{who}: {HIDDEN}"


def covered_groups(groups: Iterable[tuple[str, int]]) -> tuple[tuple[str, int], ...]:
    """`System.kernel_errors`, each message `covered` and how many times: the
    ones that read the same now are one, as `providers.system.group_errors`
    joins them when it reads a dump."""
    together: dict[str, list] = {}
    for message, times in groups:
        text = covered(message)
        together.setdefault(VARYING.sub("#", text), [text, 0])[1] += times
    return tuple((text, times) for text, times in together.values())
