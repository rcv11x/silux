"""What identifies a person or their machine doesn't get into the failure log,
wherever in an error or a traceback it comes (`privacidad.Cover`).

The machine is made up: its name, its user, their home folder, a serial
number of each kind and its mounts. What isn't this machine's but is written
like an address, a UUID or somebody's folder is covered too: a dump of
another's, a router, a disk no longer plugged in.
"""

import contextlib
import pathlib
import pwd
import time
import unittest
import uuid
from unittest import mock

from silux import privacidad

HOST = "torre-de-ana"
LOGIN = "aruiz"
HOME = "/home/aruiz"
REAL_NAME = "Ana Ruiz Soto"
# As `of_this_machine` gives them, whatever each one is.
OWN = {"S5GXNF0R123456": "el número de serie de un disco",
       "MS-7C91-998877": "el número de serie de la placa",
       "0123abcd4567": "la dirección física de enp5s0",
       "ruizvpn": "una interfaz de red con nombre puesto a mano",
       REAL_NAME: "el nombre de quien usa este equipo",
       HOME: "la carpeta personal"}
MOUNTS = ["/mnt/fotos de ana", "/run/media/aruiz/PENDRIVE"]
# Made here: written out, it would pass for a disk's.
SOME_UUID = str(uuid.UUID(int=2 ** 127 // 3))


@contextlib.contextmanager
def machine(host=HOST, login=LOGIN, home=HOME, own=OWN, mounts=MOUNTS):
    person = pwd.struct_passwd((login, "x", 1000, 1000, REAL_NAME, home, "/bin/sh"))
    with mock.patch.object(privacidad.socket, "gethostname", return_value=host), \
            mock.patch.object(privacidad, "of_this_machine", return_value=own), \
            mock.patch.object(privacidad, "_more_serials",
                              return_value={"WD-WCC4N1234567": privacidad.COVERED_ID}), \
            mock.patch.object(privacidad, "_mounts_somebody_chose", return_value=mounts), \
            mock.patch.object(privacidad, "machine_words", return_value=frozenset({"arch"})), \
            mock.patch.object(privacidad, "person", return_value=person), \
            mock.patch.object(privacidad, "person_home", return_value=home):
        yield


# Each kind, in a line as an error or a traceback carries it, and what must
# not be left of it.
CASES = {
    "mac": ("no reply from 00:00:5e:00:53:af", ["00:5e", "53:af"]),
    "mac with dashes": ("BOOTIF=01-" + "00:00:5e:00:53:af".replace(":", "-"), ["00-5e", "53-af"]),
    "bluetooth": ("/org/bluez/hci0/dev_00_00_5E_00_53_AF: gone", ["00_5E", "53_AF"]),
    "mac in a name": ("no enx00005e0053af in /sys/class/net", ["5e0053"]),
    "ipv4": ("[Errno 113] 203.0.113.37:443: no route", ["203.0", "113.37"]),
    "ipv6": ("connect to 2001:db8:8603:8900::1f failed", ["2001", "8900", "1f "]),
    "ipv6 ending as an ipv4": ("::ffff:203.0.113.37 and 2001:db8::203.0.113.7:",
                               ["ffff", "203.0", "0.113", "2001"]),
    "ipv6 before a colon": ("fe80::53af%wlan0: refused", ["fe80", "53af"]),
    "ipv6 after a colon": ("ip:2001:db8::7", ["2001", "db8"]),
    "host": ("ssh://torre-de-ana/x and TORRE-DE-ANA.lan", ["torre", "TORRE"]),
    "user": ("user=aruiz uid=1000", ["aruiz"]),
    "real name": ("author Ana Ruiz Soto", ["Ana", "Ruiz"]),
    "home": ("/home/aruiz/.config/silux/settings.json", ["aruiz"]),
    "another's home": ("/home/luis/x and /var/home/marta/y", ["luis", "marta"]),
    "another's home in a deployment": (
        "/sysroot/ostree/deploy/default/var/home/marta/y, '/ostree/deploy/fedora/var/home/luis'",
        ["luis", "marta"]),
    "a mount": ("[Errno 5] '/mnt/fotos de ana/2019/a.png'", ["fotos", "de ana"]),
    "a pen drive": ("/run/media/aruiz/PENDRIVE/x: read-only", ["aruiz", "PENDRIVE"]),
    "one no longer mounted": ("/run/media/luis/BODA DE LUIS", ["luis", "BODA"]),
    "uuid": (f"UUID {SOME_UUID}", [SOME_UUID[:8], SOME_UUID[-12:]]),
    "machine-id": ("0f3c9a7be21d4c5f8a6b7c8d9e0f1a2b-6.12.1.conf", ["0f3c9a7b"]),
    "disk by its serial": ("/dev/disk/by-id/ata-WDC_WD40-XYZ987", ["XYZ987", "WD40"]),
    "disk by its label": ("/dev/disk/by-label/fotos", ["fotos"]),
    "a disk's serial": ("ValueError: 'S5GXNF0R123456'", ["S5GX", "123456"]),
    "a sata disk's serial": ("bad page of wd-wcc4n1234567", ["wcc4n", "1234567"]),
    "a board's serial": ("MS-7C91-998877", ["998877"]),
    "a serial nobody knew": ("DiskInfo(name='sda', serial='ZZ99X', size=4)", ["ZZ99X"]),
    "one in bytes": ("Smart(serial=b'ZZ99X', x=b'y')", ["ZZ99X"]),
    "one with spaces": ("Serial: XK 7Q ZW", ["XK", "7Q", "ZW"]),
    "one with spaces, in quotes": ("{'serial': 'zq 7w xk', 'size': 4}", ["zq", "7w", "xk"]),
    "a mount by hand, gone": ("[Errno 5] '/mnt/fotos-boda/a.png'", ["fotos", "boda"]),
    "a service tag": ("Service Tag: 7XK3Q, S/N: 99ZZ1", ["7XK3Q", "99ZZ1"]),
    "udev's": ("E:ID_SERIAL_SHORT=QQ77", ["QQ77"]),
    "an interface with a name": ("no ruizvpn", ["ruizvpn"]),
    "email": ("ana.ruiz@example.net", ["ana.ruiz"]),
}

# What a traceback needs to be of use, and isn't anybody's.
KEPT = (
    "RuntimeError: Fade::add, QObject::connect",
    "0000:03:00.0 hwmon3/temp1_input",
    "at 18:04:11, 12:30:01 h",
    "127.0.0.1 and ::1",
    "Silux 2026.12.23.1, Python 3.14.0, Qt 6.12.0",
    "DiskInfo(serial=None)",
    "/usr/lib/python3.14/json/decoder.py",
    "/sys/class/hwmon/hwmon3/temp1_input",
    "libEGL.so.1: cannot open shared object file",
)


class TestEachKind(unittest.TestCase):

    def test_alone_and_inside_a_traceback(self):
        with machine():
            cover = privacidad.Cover()
        for name, (line, gone) in CASES.items():
            trace = (f'  File "{HOME}/x.py", line 3, in f\n    raise OSError({line!r})\n'
                     f"OSError: {line}")
            with machine(), self.subTest(name):
                for text in (line, trace):
                    covered = cover.text(text)
                    for part in (*gone, LOGIN):
                        self.assertNotIn(part, covered)

    def test_what_tells_nobody_stays(self):
        with machine():
            cover = privacidad.Cover()
            for text in KEPT:
                with self.subTest(text):
                    self.assertEqual(cover.text(text), text)

    def test_what_is_gone_is_still_covered(self):
        """The disk is pulled out, and that is why it fails: neither its
        mount nor its serial number is on any list by then."""
        with machine(own={"QQ-778899": "el número de serie de un disco"},
                     mounts=["/datos/boda"]):
            before = privacidad.Cover()
        with machine(own={}, mounts=[]):
            covered = privacidad.Cover(before).text("/datos/boda/a.png of QQ-778899")
        self.assertEqual(covered, "[mount]/a.png of [private]")

    def test_the_rest_of_the_line_stays(self):
        with machine():
            cover = privacidad.Cover()
        self.assertEqual(cover.text("DiskInfo(name='sda', serial=b'ZZ99X', size=4)"),
                         "DiskInfo(name='sda', serial=b'[id]', size=4)")
        self.assertEqual(cover.text("serial=ZZ99X is wrong, size 4"),
                         "serial=[id] is wrong, size 4")

    def test_siluxs_own_folder_is_left_out(self):
        code = pathlib.Path(privacidad.__file__).resolve()
        with machine():
            self.assertEqual(privacidad.Cover().text(f'File "{code}", line 3'),
                             'File "silux/privacidad.py", line 3')

    def test_a_short_name_is_covered_and_everyones_is_not(self):
        """The report doesn't look for a machine's name of four letters; here
        it is only a word less."""
        with machine(host="luis", login="eva", home="/home/eva"):
            self.assertEqual(privacidad.Cover().text("luis eva Evaristo"),
                             "[host] [user] Evaristo")
        with machine(host="arch", login="silux", home="/home/silux"):
            self.assertEqual(privacidad.Cover().text("Arch silux/ui/app.py"),
                             "Arch silux/ui/app.py")


class TestALongText(unittest.TestCase):

    def test_it_takes_no_more_than_its_length(self):
        """A megabyte with no spaces in an error froze the window a minute.
        Each shape is what one of the patterns looks for, over and over."""
        with machine():
            cover = privacidad.Cover()
        slow = []
        for piece in ("a", "7", "f0", "a.", "a@", "ab:", "::", "1.", "/", "/home/", "/mnt/a",
                      "serial=", "serial='", "aa-", "luis_", " ", "\\", "dead:"):
            text = piece * (200_000 // len(piece))
            started = time.process_time()
            cover.text(text)
            if time.process_time() - started > 2:
                slow.append(piece)
        self.assertEqual(slow, [])


class TestThisMachines(unittest.TestCase):
    """The real one that runs the tests, whatever it has."""

    def test_nothing_of_it_is_left(self):
        own = privacidad.of_this_machine()
        text = "\n".join(own)
        covered = privacidad.Cover().text(text)
        left = [kind for value, kind in own.items() if value.lower() in covered.lower()
                and value.lower() not in privacidad._NOBODYS_LOGIN]
        # Said by their kind: a test's output is public too.
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
