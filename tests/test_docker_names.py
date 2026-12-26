"""The names Docker makes up don't leave the machine.

A bridge is called after its network's ID and a container's `veth`, at
random: they name nobody, but no other machine has them, and two reports with
the same are the same machine's. One with 18 containers gave the 18, in the
report and, in the annex, in /proc/net/dev and in its bridges' links to
their ports, also where the dump had left the interface out.
"""

import dataclasses
import json
import pathlib
import re
import shutil
import tempfile
import unittest

from silux import privacidad, volcado
from silux.model import NetworkInterface, Sensor, SensorKind
from silux.ui import full_report
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot, volcados

BRIDGES = ("br-1a2b3c4d5e6f", "br-0a1b2c3d4e5f")
VETHS = ("veth1a2b3c4", "veth0a1b2c3", "vethffffffff")
REAL = re.compile("|".join((*BRIDGES, *VETHS)))
DEV = ("Inter-|   Receive  |  Transmit\n face |bytes packets|bytes packets\n"
       "{}")


class TestTheNames(unittest.TestCase):

    def test_which_ones_are_a_machines_own(self):
        for name in (*BRIDGES, *VETHS, "ztcf" + "wv4v3o"):
            with self.subTest(name=name):
                self.assertTrue(privacidad.one_machines_name(name))
        # Numbered ones say nothing: podman's, Proxmox's, a bridge by hand.
        for name in ("docker0", "br0", "veth0", "veth12", "veth100i0", "vmbr0", "eth0", "lo",
                     "br-ana", "br-000000000001", "veth0000001", "ztinterfaz1"):
            with self.subTest(name=name):
                self.assertFalse(privacidad.one_machines_name(name))

    def test_each_kind_numbered_in_name_order_and_keeping_its_form(self):
        self.assertEqual(privacidad.made_up_substitutes(("lo", *VETHS, *BRIDGES)), {
            "br-0a1b2c3d4e5f": "br-000000000001", "br-1a2b3c4d5e6f": "br-000000000002",
            "veth0a1b2c3": "veth0000001", "veth1a2b3c4": "veth0000002",
            "vethffffffff": "veth0000003"})
        for new in ("br-000000000001", "veth0000001"):
            with self.subTest(new=new):
                self.assertTrue(privacidad.is_system_name(new))
                self.assertTrue(privacidad.is_substitute(new))
        # How the terminal and the page tell Docker's bridges.
        self.assertTrue(privacidad.is_docker_bridge("br-000000000001"))


class TestTheReport(unittest.TestCase):

    def test_none_goes_out(self):
        snapshot = shared_snapshot(EQUIPOS / "ryzen5-2500u")
        added = tuple(NetworkInterface(name=name, kind="puente", up=True)
                      for name in (*BRIDGES, *VETHS))
        sensors = tuple(Sensor(key=f"net/{name}/rx", chip="net", device=f"Red ({name})",
                               device_key=f"net:{name}", label="Bajada",
                               kind=SensorKind.NETWORK, value=1.0) for name in VETHS)
        full = dataclasses.replace(snapshot, network=snapshot.network + added,
                                   sensors=snapshot.sensors + sensors)
        covered = privacidad.anonymize(full)
        self.assertNotRegex(repr(covered), REAL)
        self.assertEqual({i.name for i in covered.network} - {i.name for i in snapshot.network},
                         {"br-000000000001", "br-000000000002",
                          "veth0000001", "veth0000002", "veth0000003"})
        # A sensor stays its interface's.
        self.assertIn("net:veth0000001", {s.device_key for s in covered.sensors})
        qt.app()
        self.assertNotRegex(full_report.build(full), REAL)

    def test_a_network_unit_that_failed(self):
        covered = privacidad.covered_text(
            "sys-devices-virtual-net-veth1a2b3c4.device",
            privacidad.free_text_rules({}, frozenset()).unit, None, {})
        self.assertNotRegex(covered, REAL)


class TestTheAnnex(unittest.TestCase):

    def _tree(self, root: pathlib.Path, names) -> dict:
        (root / "sys/class/net").mkdir(parents=True)
        for name in names:
            folder = root / "sys/devices/virtual/net" / name
            folder.mkdir(parents=True)
            (folder / "mtu").write_text("1500\n")
            (root / "sys/class/net" / name).symlink_to(f"../../devices/virtual/net/{name}")
        docker = root / "sys/devices/virtual/net/docker0"
        for name in (*VETHS, "ana-vpn"):
            (docker / f"lower_{name}").symlink_to(f"../{name}")
        # The veth kept is in the network left out, and the other way round.
        (root / "sys/devices/virtual/net" / VETHS[1] / "master").symlink_to(f"../{BRIDGES[0]}")
        (root / "sys/devices/virtual/net" / VETHS[0] / "master").symlink_to(f"../{BRIDGES[1]}")
        lines = DEV.format("".join(f"{name}: 1 2 3 4\n" for name in names))
        (root / "proc/self/net").mkdir(parents=True)
        (root / "proc/self/net/dev").write_text(lines)
        return {"segunda_lectura": {"/proc/self/net/dev": lines}}

    def test_none_is_left_in_a_new_one(self):
        names = ("lo", "docker0", "ana-vpn", *BRIDGES, *VETHS)
        with tempfile.TemporaryDirectory(prefix=volcado.WORK_PREFIXES[0]) as folder:
            root = pathlib.Path(folder)
            clean = volcado._Anonymizer(root, self._tree(root, names))
            clean.drop_serial_interfaces()
            clean.drop_absent_traffic()
            clean.clean_contents()
            clean.cover_port_links()
            clean.rename_interfaces()
            (root / "grabado.json").write_text(json.dumps(clean.clean_recording()))
            paths = [str(p.relative_to(root)) for p in root.rglob("*")]
            texts = [p.read_text() for p in root.rglob("*") if p.is_file()]
            links = [str(p.readlink()) for p in root.rglob("*") if p.is_symlink()]
            ports = {p.name for p in root.rglob("lower_*")}
            dev = (root / "proc/self/net/dev").read_text()
        for text in (*paths, *texts, *links):
            self.assertNotRegex(text, REAL)
            self.assertNotIn("ana-vpn", text)
        # The one kept still has its counters and its link, and the heading.
        self.assertIn("veth0000001: 1 2 3 4", dev)
        self.assertTrue(dev.startswith("Inter-|"))
        self.assertEqual(ports, {"lower_veth0000001", "lower_interfaz1"})

    def test_an_older_one_is_brought_up_to_date(self):
        # As an older Silux wrote them: one of each kind, its real name, and
        # the traffic of every one.
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder, "x")
            shutil.copytree(EQUIPOS / "n100", root, symlinks=True)
            old = {"br-000000000001": BRIDGES[0], "veth0000001": VETHS[0]}
            volcado._Anonymizer(root, json.loads((root / "grabado.json").read_text()))._rename_all(old)
            extra = f"{VETHS[1]}: 1 2 3 4\n"
            with open(root / "proc/self/net/dev", "a", encoding="utf-8") as table:
                table.write(extra)
            self.assertRegex((root / "grabado.json").read_text(), REAL)
            volcado.bring_up_to_date(root)
            for path in root.rglob("*"):
                self.assertNotRegex(str(path.relative_to(root)), REAL)
                if path.is_symlink():
                    self.assertNotRegex(str(path.readlink()), REAL)
                elif path.is_file():
                    self.assertIsNone(REAL.search(path.read_bytes().decode("latin-1")), path)
            # And it says of the machine what it said.
            again = volcado.snapshot_of(root)
        self.assertEqual([i.name for i in again.network],
                         [i.name for i in shared_snapshot(EQUIPOS / "n100").network])

    def test_no_dump_has_one(self):
        for folder in volcados():
            net = folder / "sys/class/net"
            names = [e.name for e in net.iterdir()] if net.is_dir() else []
            with self.subTest(dump=folder.name):
                self.assertEqual(privacidad.made_up_substitutes(names), {})


if __name__ == "__main__":
    unittest.main()
