"""Of a kernel error, only what is known for certain leaves the machine: who
wrote it, about which device and how many times. Whatever a name is and
wherever it is in the message, it isn't left, and nothing has to know it for
one. The window shows each one whole.
"""

import dataclasses
import json
import random
import re
import unittest

from silux import cli, harmless_errors, kernel_log, kernel_messages, model, privacidad, volcado
from silux.providers.system import group_errors
from silux.ui import full_report
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

# A name where the kernel, or systemd in its log, writes one. Formats of Linux
# 6.16 and systemd v258; the name is the same in all, to look for it.
NAME = "zorroxq"
WITH_A_NAME = (
    "BTRFS error (device sda3): devid 2 uuid {} is missing",
    "BTRFS error (device {}): open_ctree failed: -5",
    "BTRFS: device label {} devid 1 transid 7 /dev/sda3 scanned by mount (12)",
    "BTRFS error (device sda3): subvol '@{}' does not match subvolid 257",
    "EXT4-fs (sda1): /dev/disk/by-label/{}: bad geometry",
    "EXT4-fs error (device sda1): ext4_lookup:1855: inode #2: comm {}: bad entry",
    "XFS (dm-3): Invalid device [/dev/mapper/{}], error=-2",
    "vboxsf: Host rejected mount of '{}' with error -71",
    "overlayfs: failed to resolve '{}/upper': -2",
    "/dev/mapper/{}: Can't lookup blockdev", "{}: Can't open blockdev",
    "VFS: Cannot open root device \"LABEL={}\" or unknown-block(0,0): error -6",
    "device-mapper: ioctl: Unable to rename non-existent device, {} to {}",
    "device-mapper: table: 253:5: {}: device lookup failed",
    "md/raid1:md_{}: Disk failure on sda1", "md_{}: bad",
    "CIFS: VFS: \\\\{}\\fotos has not responded in 180 seconds",
    "NFS: Server {} reports our clientid is in use", "nfs: server {} not responding",
    "lockd: cannot unmonitor {}", "libceph: mon0 {}:6789 session lost",
    "nvme nvme1: Connect for subsystem {} is not allowed", "nvme_tcp: malformed address: {}",
    "iscsi: {} offline", "Pool '{}' has encountered an uncorrectable I/O failure",
    "usb 1-2: Product: {}", "usb 1-2: SerialNumber: {}", "input: {} as /devices/virtual/x",
    "hid-generic {}: bad report", "hid-generic 0003:046D:C52B.0001: {}: bad report",
    "Bluetooth: hci0: device {} lost", "Bluetooth: {}: bad", "wlan0: authenticated with {}",
    "{}: port 1(eth0) entered disabled state", "r8169 0000:03:00.0 {}: Link is Down",
    "Out of memory: Killed process 812 ({}) total-vm:1kB", "traps: {}[12] general protection",
    "nouveau 0000:01:00.0: {}[2629]: channel failed to initialise, -17",
    "NVRM: Xid (PCI:0000:01:00): 109, pid=28, name={}, channel 0x10",
    "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64  620.85.02  Release Build  ({}@pc)",
    "Failed to mount mnt-{}.mount - /mnt/{}.", "Timed out mounting {}.",
    "systemd[1]: Failed to start {}.", "systemd-cryptsetup[12]: Volume {} already active.",
    "Kernel command line: root=LABEL={} quiet", "Unknown kernel command line parameters \"{}\"",
    "[drm:x [{}]] *ERROR* bad", "[{}]: bad", "({}) bad", "{}", "{} bad", " {}", "é {}: ñ",
    "mce: [Hardware Error]: {}", "{}[Hardware Error]: x", "ACPI Error: {} bad", "{} 0000:01:00.0: x")


class TestNoNameIsLeft(unittest.TestCase):

    NAMES = (NAME, "Mis fotos " + NAME, f"L'{NAME} (2): x", f"{NAME}: nouveau", NAME.upper(),
             f"0000:01:00.0 {NAME}", f"amdgpu {NAME}", f"{NAME}/a", f"…{NAME}")

    def test_wherever_it_is(self):
        for line in WITH_A_NAME:
            for name in self.NAMES:
                message = line.replace("{}", name)
                with self.subTest(message=message):
                    covered = kernel_log.covered(message)
                    self.assertNotIn(NAME, covered.lower())
                    self.assertEqual(kernel_log.covered(covered), covered, "twice isn't once")

    def test_words_thrown_together(self):
        """Whatever the order: the pieces of a message, and a name."""
        dice = random.Random(20261223)
        pieces = [*("nouveau", "usb", "1-2", "0000:01:00.0", "BTRFS", "error", "(device sda3)", "[drm]",
                    "ata1.00", "[Hardware Error]", "(sda1)", "…", "kernel", "\x7f", "12", "-5", "0x1f"),
                  *(word for line in WITH_A_NAME for word in line.split() if "{}" not in word)]
        for _turn in range(20_000):
            words = dice.choices(pieces, k=dice.randint(1, 6))
            words.insert(dice.randint(0, len(words)), NAME)
            message = "".join(word + dice.choice((" ", " ", ": ", ":", "", "(", ")", "["))
                              for word in words)
            covered = kernel_log.covered(message)
            self.assertNotIn(NAME, covered, message)
            self.assertEqual(kernel_log.covered(covered), covered, message)


class TestWhoAndWhat(unittest.TestCase):

    def test_the_driver_and_its_device(self):
        for message, expected in {
                "nouveau 0000:01:00.0: made up": "nouveau 0000:01:00.0: …",
                "usb 5-2.2.4-port4: made up": "usb 5-2.2.4-port4: …",
                "usbhid 8-1:1.1: made up": "usbhid 8-1:1.1: …",
                "hid-steam 0003:28DE:1205.0003: made up": "hid-steam 0003:28DE:1205.0003: …",
                "i2c_designware AMDI0010:00: made up": "i2c_designware AMDI0010:00: …",
                "Bluetooth: hci0: made up": "Bluetooth: hci0: …",
                "EXT4-fs (nvme0n1p2): made up": "EXT4-fs (nvme0n1p2): …",
                "BTRFS error (device dm-0 state E): made up": "BTRFS error (device dm-0): …",
                "ata1.00: made up": "ata1.00: …", "wlp4s0: made up": "wlp4s0: …",
                "r8169 0000:03:00.0 enp3s0: made up": "r8169 0000:03:00.0: …",
                "[drm:made_up [amdgpu]] *ERROR* made up": "amdgpu: …",
                "ACPI Error: made up": "ACPI: …", "x86/cpu: made up": "x86/cpu: …",
                "mce: [Hardware Error]: made up": "[Hardware Error]: …",
                # The processor's own serial number (drivers/edac/mce_amd.c).
                "[Hardware Error]: PPIN: 0x02b1ad9e5b2f4c11": "[Hardware Error]: …",
                "systemd[1]: made up": "systemd: …",
                # A driver nobody knows, about a device of a form that is known.
                "zorro 0000:01:00.0: made up": "kernel 0000:01:00.0: …",
                "made up": "kernel: …", "": "kernel: …"}.items():
            with self.subTest(message=message):
                self.assertEqual(kernel_log.covered(message), expected)

    def test_a_device_only_by_its_form(self):
        for name in ("0000:01:00.0", "1-2.3:1.0", "sda1", "dm-3", "nvme0n1p2", "hci0", "ata12.01",
                     "PNP0C0A:00", "enp6s0", "wlo1", "md127", "DVI-I-2"):
            with self.subTest(device=name):
                self.assertTrue(kernel_log.is_device(name))
        for name in ("sda1x", "fotos", "FOTO:01", "enx00005e005301", "br-0123456789ab", "md_fotos",
                     "casa0", "tailscale0", "nas-1", "00:00:5e:00:53:01", "0000:01:00.0 fotos",
                     "sda1\n", "zt5u4uptmb", "wg0", "docker0"):
            with self.subTest(name=name):
                self.assertFalse(kernel_log.is_device(name))


class TestTheKnownMessages(unittest.TestCase):
    """The ones whose words are in `kernel_messages`: whole, and only whole."""

    # What a hole of each kind has.
    VALUES = {"device": "0000:01:00.0", "driver": "nouveau", "n": "-12", "x": "00200000",
              "long": "0xffffffffab104110", "flags": "Over|UE|-|PCC", "error": "-ENOMEM",
              "acpi": r"\_SB_.PCI0.GPP0", "where": "(20251212/psargs-365)", "…": NAME}

    def _filled(self, line, other=None, value=NAME):
        """The message with a value in each hole, and `value` in the `other`th."""
        holes = iter(range(100))

        def hole(found):
            return (value if next(holes) == other
                    else self.VALUES.get(found[1]) or found[1].split("|")[0])
        return re.sub(r"\{([^}]+)\}", hole, line)

    LINES = tuple(line for line in kernel_messages.KNOWN.splitlines()
                  if line and not line.startswith("# "))

    def test_each_keeps_its_words_and_loses_a_name(self):
        for line in self.LINES:
            message = self._filled(line)
            with self.subTest(message=message):
                covered = kernel_log.covered(message)
                self.assertEqual(covered, message.replace(NAME, "…"))
                self.assertEqual(kernel_log.covered(covered), covered)

    def test_a_name_in_any_hole_isnt_left(self):
        names = (NAME, f"Mis fotos {NAME}", f"0000:01:00.0 {NAME}", f"{NAME}: -12", f"-12 {NAME}")
        for line in self.LINES:
            for hole in range(line.count("{")):
                for name in names:
                    message = self._filled(line, hole, name)
                    with self.subTest(message=message):
                        covered = kernel_log.covered(message)
                        self.assertNotIn(NAME, covered)
                        self.assertEqual(kernel_log.covered(covered), covered)

    def test_with_anything_before_or_after_it_is_another(self):
        for line in self.LINES:
            message = self._filled(line)
            for other in (f"{NAME} {message}", f"{NAME}: {message}", f"{message} {NAME}",
                          f"{message}\n{NAME}", f"{message}: {NAME}"):
                with self.subTest(message=other):
                    self.assertNotIn(NAME, kernel_log.covered(other))

    def test_a_few_whole(self):
        for message, expected in {
                "usb 5-4.3: device descriptor read/64, error -32": None,
                "usb casa: device descriptor read/64, error -32":
                    "usb …: device descriptor read/64, error -32",
                "usb 5-4.3: device descriptor read/64, error -32 (casa)": "usb 5-4.3: …",
                "I/O error, dev sda, sector 5 op 0x0:(READ) flags 0x0 phys_seg 1 prio class 2": None,
                "I/O error, dev fotos, sector 5 op 0x0:(READ) flags 0x0 phys_seg 1 prio class 2":
                    "I/O error, dev …, sector 5 op 0x0:(READ) flags 0x0 phys_seg 1 prio class 2",
                "i8042 i8042: probe with driver i8042 failed with error -5": None,
                # A TPM the firmware describes badly; the addresses, covered.
                "tpm_crb MSFT0101:00: [Firmware Bug]: ACPI region does not cover the entire "
                "command/response buffer. [mem 0xfed40000-0xfed4087f flags 0x200] vs fed40080 f80":
                    "tpm_crb MSFT0101:00: [Firmware Bug]: ACPI region does not cover the entire "
                    "command/response buffer. …",
                "tpm_crb MSFT0101:00: error -EBUSY: can't request region for resource "
                "[mem 0xfed40080-0xfed40fff]":
                    "tpm_crb MSFT0101:00: error -EBUSY: can't request region for resource …",
                # Up to Linux 6.9, without the error.
                "tpm_crb MSFT0101:00: can't request region for resource [mem 0xfed40080-0xfed40fff]":
                    "tpm_crb MSFT0101:00: can't request region for resource …",
                "nouveau 0000:01:00.0: steam[29]: channel failed to initialise, -17":
                    "nouveau 0000:01:00.0: …: channel failed to initialise, -17",
                "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64  620.8  (ana@pc)  Do 3. Dez":
                    "NVRM: loading NVIDIA UNIX Open Kernel Module for x86_64  …",
                "BTRFS error (device dm-1): devid 2 uuid 7A3C is missing":
                    "BTRFS error (device dm-1): devid 2 uuid … is missing"}.items():
            with self.subTest(message=message):
                self.assertEqual(kernel_log.covered(message), expected or message)

    def test_a_disks_fault_without_its_number(self):
        """An NVMe's errors, as its driver and PCI's write them: what failed
        and on which disk, never the NQN, its model or an address."""
        serial = "S5GX" + "NX0R" + "123456"
        for message, expected in {
                "nvme0: Identify(0x6), Invalid Field in Command (sct 0x0 / sc 0x2) DNR ":
                    "nvme0: …(0x6), … (sct 0x0 / sc 0x2) …",
                "nvme0n1: Read(0x2) @ LBA 1953525160, 8 blocks, Unrecovered Read Error "
                "(sct 0x2 / sc 0x81) MORE DNR ":
                    "nvme0n1: …(0x2) @ LBA 1953525160, 8 blocks, … (sct 0x2 / sc 0x81) …",
                "nvme nvme1: Device not ready; aborting reset, CSTS=0x1": None,
                "nvme nvme1: Device not ready; aborting ana, CSTS=0x1": "nvme nvme1: …",
                f"nvme nvme1: Duplicate cntlid 1 with nvme0, subsys "
                f"nqn.2014.08.org.nvmexpress:144d144d{serial}, rejecting":
                    "nvme nvme1: Duplicate cntlid 1 with nvme0, subsys …, rejecting",
                f"nvme nvme0: VID:DID 144d:a80a model:Samsung {serial} firmware:{serial}":
                    "nvme nvme0: VID:DID 144d:a80a model:… firmware:…",
                "nvme 0000:02:00.0: PCIe Bus Error: severity=Uncorrectable (Non-Fatal), "
                "type=Transaction Layer, (Requester ID)": None,
                "nvme 0000:02:00.0:   device [15b7:5050] error status/mask=00100000/00000000": None,
                "nvme 0000:02:00.0:    [20] UnsupReq               (First)":
                    "nvme 0000:02:00.0:    [20] UnsupReq …",
                "nvme 0000:02:00.0:   TLP Header: 0x40000001 0x0000000f 0xfe8a1000 0x00000000":
                    "nvme 0000:02:00.0:   TLP Header: …",
                "nvme 0000:02:00.0: Unable to change power state from D3cold to D0, "
                "device inaccessible": None,
                f"nvme 0000:02:00.0: serial {serial}": "nvme 0000:02:00.0: …"}.items():
            with self.subTest(message=message):
                covered = kernel_log.covered(message)
                self.assertEqual(covered, expected or message)
                self.assertNotIn(serial, covered)
                self.assertEqual(kernel_log.covered(covered), covered)

    def test_a_long_one_made_on_purpose_costs_nothing(self):
        import time
        start = time.perf_counter()
        for message in ("DMAR: [DMA Read] Request device [a] fault addr " + "] fault addr " * 5000,
                        "nouveau 0000:01:00.0: " + "gr: 00 [] ch 5 [" * 120, "ACPI " * 400):
            self.assertIn("…", kernel_log.covered(message))
        self.assertLess(time.perf_counter() - start, 2)


class TestTheOnesThatArentAFault(unittest.TestCase):
    """What `harmless_errors` knows goes whole: covered, the window said
    «none» and the report «1 since the start»."""

    MESSAGES = {"tdx": "virt/tdx: TDX not supported by the host platform",
                "sgx": "x86/cpu: SGX disabled or unsupported by BIOS.",
                "pcspkr": "Module pcspkr is blacklisted",
                "kvm_amd": "kvm_amd: CPU 9 isn't AMD or Hygon"}

    def test_each_goes_whole_with_its_reason(self):
        self.assertEqual({why for _pattern, why in harmless_errors._HARMLESS}, set(self.MESSAGES))
        for why, message in self.MESSAGES.items():
            with self.subTest(message=message):
                self.assertEqual(kernel_log.covered(message), message)
                self.assertEqual(harmless_errors.reason(kernel_log.covered(message)), why)
                self.assertNotIn(NAME, kernel_log.covered(f"{message} {NAME}"))

    def test_the_table_has_no_place_for_a_name(self):
        """They aren't covered, so a pattern may only take its own words and
        numbers."""
        for pattern, _why in harmless_errors._HARMLESS:
            with self.subTest(pattern=pattern.pattern):
                left = pattern.pattern.replace(r"\d+", "").replace(r"\.", "")
                self.assertEqual(re.escape(left).replace("\\", ""), left)
                self.assertNotRegex(left, r"[.*+?\[\]{}|\\^$]")

    def test_both_groups_are_the_same_covered(self):
        failed = "virt/tdx: initialization failed: made up"
        for messages in (tuple(self.MESSAGES.values()),
                         (*self.MESSAGES.values(), failed), (f"fotos: {NAME}", "Module x is blacklisted",
                                                             self.MESSAGES["pcspkr"])):
            groups = tuple((message, 1) for message in messages)
            errors, harmless = harmless_errors.split(groups)
            with self.subTest(messages=messages):
                again = harmless_errors.split(kernel_log.covered_groups(groups))
                self.assertEqual(again[1], harmless)
                self.assertEqual(len(again[0]), len(errors))


class TestHowManyTimes(unittest.TestCase):

    def test_what_reads_the_same_is_one(self):
        groups = (("usb 1-2: SerialNumber: a", 2), ("usb 1-2: Product: b", 3), ("fotos: c", 1),
                  ("ACPI Error: d", 4), ("casa: e", 5))
        self.assertEqual(kernel_log.covered_groups(groups),
                         (("usb 1-2: …", 5), ("kernel: …", 6), ("ACPI: …", 4)))

    def test_a_dumps_lines_add_up_to_the_same(self):
        """The annex says them one by one, and the report how many times."""
        lines = ["usb 1-2: Product: b", "usb 1-3: Product: c", "fotos: c", "fotos: d",
                 " a call trace's line", "Hardware name: somebody's", "ACPI Error: d"]
        self.assertEqual(group_errors(volcado.covered_errors(lines)),
                         kernel_log.covered_groups(group_errors(lines)))
        self.assertEqual(len(volcado.covered_errors(lines)), 5)


class TestWhereItGoes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()
        base = shared_snapshot(EQUIPOS / "5800x3d")
        cls.snapshot = dataclasses.replace(base, system=dataclasses.replace(
            base.system, kernel_errors=((f"/dev/mapper/{NAME}: Can't lookup blockdev", 3),
                                        (f"usb 1-2: Product: {NAME}", 1))))

    def test_it_is_whole_in_the_window_and_not_in_a_report(self):
        whole = full_report.build(self.snapshot, sections=["system"], anonymous=False,
                                  inside_app=True)
        self.assertIn(NAME, whole)
        for text in (full_report.build(self.snapshot, inside_app=True),
                     full_report.build(self.snapshot, sections=["system"], inside_app=True)):
            self.assertNotIn(NAME, text)
            self.assertIn("usb 1-2: …", text)

    def test_nor_in_the_anonymous_json_or_terminal(self):
        covered = privacidad.anonymize(self.snapshot)
        self.assertEqual(covered.system.kernel_errors, (("kernel: …", 3), ("usb 1-2: …", 1)))
        self.assertNotIn(NAME, json.dumps(model.to_jsonable(covered)))
        self.assertNotIn(NAME, cli.dump(covered, cli.Style(False)))


class TestTheDumps(unittest.TestCase):
    pass


def _check(self, folder):
    """A dump has its kernel's errors as a report has them, and none is lost:
    as many as the lines that came."""
    recorded = (json.loads((folder / "grabado.json").read_text()).get("kernel") or {}).get("errores")
    if recorded is None:
        return
    self.assertEqual(volcado.covered_errors(recorded), recorded)
    groups = group_errors(recorded)
    self.assertEqual(kernel_log.covered_groups(groups), groups)
    self.assertEqual(sum(times for _text, times in groups), len(recorded))


per_dump(TestTheDumps, "errors", _check)


if __name__ == "__main__":
    unittest.main()
