"""The report's annex: a dump written as text and read back the same."""

import os
import pathlib
import tempfile
import unittest
from typing import Optional

from silux import annex
from tests.per_dump import per_dump

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"


def tree(folder: pathlib.Path) -> dict:
    """Every path of a folder with what it is: its bytes, its link or empty."""
    found = {}
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        if path.is_symlink():
            found[name] = ("link", os.readlink(path))
        elif path.is_dir():
            if not any(path.iterdir()):
                found[name] = ("dir",)
        else:
            found[name] = ("file", path.read_bytes())
    return found


class TestTheDumpsGoAndComeBack(unittest.TestCase):

    def test_every_dump_in_the_suite(self):
        dumps = sorted(p for p in EQUIPOS.iterdir() if (p / "manifiesto.json").is_file())
        self.assertGreaterEqual(len(dumps), 4)
        for dump in dumps:
            with self.subTest(dump=dump.name), tempfile.TemporaryDirectory() as tmp:
                block = annex.to_text(dump)
                annex.to_folder(block, pathlib.Path(tmp) / "back")
                self.assertEqual(tree(pathlib.Path(tmp) / "back"), tree(dump))
                files = sum(1 for kind, *_ in tree(dump).values() if kind == "file")
                self.assertEqual(annex.size_of(block)[0], files)

    def test_what_the_manifest_says_comes_first(self):
        first = annex.to_text(EQUIPOS / "qemu-kvm").splitlines()[:4]
        self.assertEqual(first, ["silux-annex 1", "in /", "file grabado.json", "| {"])


class TestNoLinkLeavesItsDump(unittest.TestCase):
    """Followed as the kernel follows them, through one another, the links of
    a dump stay inside it: Silux reads through them, and what it reads ends
    in `tests/fixtures/screens/`, which is public."""


def _no_link_leaves(self, folder: pathlib.Path) -> None:
    self.assertEqual(annex.leaving_links(folder), [])


per_dump(TestNoLinkLeavesItsDump, "no_link_leaves", _no_link_leaves)


class TestOddFiles(unittest.TestCase):
    """What a dump can hold and a line of text cannot say as it is."""

    CASES = {
        "one_line": b"3400000\n",
        "empty": b"",
        "just_a_break": b"\n",
        "no_break_at_the_end": b"auto",
        "blank_lines": b"a\n\n\nb\n",
        "trailing_blanks": b"AMD Ryzen 7 5800X3D 8-Core Processor   \nx\t\n",
        "tabs": b"processor\t: 0\nmodel\t\t: 33\n",
        "control": b"bell\x07 here\n",
        "binary": bytes(range(256)) + b"\x00\x01",
        "carriage_return": b"dos\r\n",
        "with = in it": b"value\n",
        "equals": b"key = value\n",
        "quote": b'"quoted"\n',
        "pipe": b"| a pipe\n|\n",
        "latin": "Núcleo · 2,5 GHz\n".encode(),
    }

    def _back(self, mangle=lambda text: text) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / "source"
            (source / "sys/x").mkdir(parents=True)
            for name, data in self.CASES.items():
                (source / "sys/x" / name).write_bytes(data)
            (source / "proc/1").mkdir(parents=True)
            (source / "proc/mounts").symlink_to("self/mounts")
            block = mangle(annex.to_text(source))
            annex.to_folder(block, pathlib.Path(tmp) / "back")
            return tree(source), tree(pathlib.Path(tmp) / "back")

    def test_each_comes_back_byte_for_byte(self):
        source, back = self._back()
        self.assertEqual(back, source)

    def test_no_control_character_reaches_the_report(self):
        # Whoever reviews a report in a terminal would have them run: an
        # escape sequence in a sysfs file is someone else's text on screen.
        with tempfile.TemporaryDirectory() as tmp:
            for name, data in self.CASES.items():
                (pathlib.Path(tmp) / name).write_bytes(data)
            text = annex.to_text(pathlib.Path(tmp))
        self.assertEqual([c for c in text if ord(c) < 0x20 and c not in "\t\n" or c == "\x7f"], [])

    def test_and_after_an_editor_trims_the_lines(self):
        source, back = self._back(lambda text: "\n".join(l.rstrip() for l in text.split("\n")))
        self.assertEqual(back, source)

    def test_a_folder_whose_name_starts_with_a_dot(self):
        """NixOS's appimage-run keeps the host's /etc in `/.host-etc`: its
        annex came back with it as `/host-etc` (December 2026)."""
        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / "source"
            (source / ".host-etc").mkdir(parents=True)
            (source / ".host-etc" / "os-release").write_bytes(b"NAME=NixOS\n")
            annex.to_folder(annex.to_text(source), pathlib.Path(tmp) / "back")
            self.assertEqual(tree(pathlib.Path(tmp) / "back"), tree(source))


class TestAnAbsoluteLink(unittest.TestCase):
    """NixOS links `/etc/localtime` to `/etc/zoneinfo/…`, an absolute path,
    and its annex couldn't be read back (December 2026): the annex writes no
    link that leaves the dump. Written relative to its folder, it leads to
    the same place inside the dump."""

    def test_it_is_written_relative_to_its_folder(self):
        from silux import volcado

        self.assertEqual(volcado.link_inside("/etc/localtime", "/etc/zoneinfo/UTC"),
                         "zoneinfo/UTC")
        self.assertEqual(volcado.link_inside("/sys/class/net/eth0",
                                             "/sys/devices/virtual/net/eth0"),
                         "../../devices/virtual/net/eth0")
        self.assertEqual(volcado.link_inside("/proc/mounts", "self/mounts"), "self/mounts")

    def test_and_the_annex_reads_it_back(self):
        from silux import volcado

        with tempfile.TemporaryDirectory() as tmp:
            source = pathlib.Path(tmp) / "source"
            (source / "etc/zoneinfo").mkdir(parents=True)
            (source / "etc/zoneinfo/UTC").write_bytes(b"TZif2\n")
            (source / "etc/localtime").symlink_to(
                volcado.link_inside("/etc/localtime", "/etc/zoneinfo/UTC"))
            annex.to_folder(annex.to_text(source), pathlib.Path(tmp) / "back")
            self.assertEqual(tree(pathlib.Path(tmp) / "back"), tree(source))


class TestWhatItWillNotWrite(unittest.TestCase):
    """A report comes from someone else: reading it writes nothing outside
    the folder, nor through a link."""

    def _write(self, block: str) -> pathlib.Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name)
        with self.assertRaises(annex.AnnexError):
            annex.to_folder(block, base / "dump" / "back")
        return base

    def test_paths_and_links_that_leave(self):
        for block in ("silux-annex 1\nin /../..\nfile x = 1\n",
                      "silux-annex 1\nin /sys\nfile .. = 1\n",
                      "silux-annex 1\nin /sys\nfile a/../../x = 1\n",
                      "silux-annex 1\nin sys\nfile x = 1\n",
                      "silux-annex 1\nfile x = 1\n",
                      "silux-annex 1\nin /sys\nlink x -> /etc/passwd\n",
                      "silux-annex 1\nin /sys\nlink x -> ../../../escape\n"):
            with self.subTest(block=block):
                base = self._write(block)
                self.assertEqual([p.name for p in base.rglob("*") if not p.is_dir()], [])

    def test_a_file_written_through_a_link_is_not(self):
        # The link goes last: when it is made, «a» already is a folder.
        block = ("silux-annex 1\nin /sys\nlink a -> ../outside\n"
                 "in /sys/a\nfile x = 1\n")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((annex.AnnexError, FileExistsError)):
                annex.to_folder(block, pathlib.Path(tmp) / "back")
            self.assertFalse((pathlib.Path(tmp) / "outside").exists())

    def test_nothing_git_and_nothing_a_dump_does_not_hold(self):
        # A `.git/config` with `fsmonitor` runs a command whenever git runs
        # in the dump's folder: a shell prompt that shows the branch is enough.
        for block in ("silux-annex 1\nin /.git\nfile config = [core]\n",
                      "silux-annex 1\nin /sys/.git\nfile config = [core]\n",
                      "silux-annex 1\nin /sys\nfile .gitignore = *\n",
                      "silux-annex 1\nin /\nfile .gitattributes = x\n",
                      "silux-annex 1\nin /\nlink .git -> sys\n",
                      "silux-annex 1\nin /sys\ndir .git\n",
                      "silux-annex 1\nin /home/someone\nfile x = 1\n",
                      "silux-annex 1\nin /\nfile notes.txt = hi\n"):
            with self.subTest(block=block):
                base = self._write(block)
                self.assertEqual([p.name for p in base.rglob("*") if p.name != "back"
                                  and p.name != "dump"], [])

    def test_a_nul_in_a_name_says_what_it_is(self):
        for block in ("silux-annex 1\nin /sys\nfile a\x00b = 1\n",
                      "silux-annex 1\nin /sys/a\x00b\nfile x = 1\n",
                      "silux-annex 1\nin /sys\nlink a -> b\x00c\n"):
            with self.subTest(block=block):
                self._write(block)

    def test_past_what_a_dump_holds_nothing_is_written(self):
        # A report reaches the importer from anyone: a long «in» line of
        # one-letter folders made thousands of them in /tmp, which is memory.
        big = "| " + "x" * 998 + "\n"
        for what, block in (
                ("depth", "in /sys/" + "/".join("d" * 40) + "\nfile x = 1\n"),
                ("length", "in /sys/" + "/".join(["a" * 200] * 6) + "\nfile x = 1\n"),
                ("paths", "in /sys\n" + "".join(f"dir {n}\n" for n in range(50_001))),
                ("bytes", "in /sys\nfile big\n" + big * 20_100)):
            with self.subTest(what=what):
                base = self._write("silux-annex 1\n" + block)
                self.assertFalse((base / "dump" / "back").exists())

    def _leaves(self, base: pathlib.Path) -> list[str]:
        """The links under `base/dump/back` that resolve outside it."""
        back = base / "dump" / "back"
        real = os.path.realpath(back)
        return [p.name for p in back.rglob("*") if p.is_symlink()
                and os.path.commonpath([real, os.path.realpath(p)]) != real]

    def test_a_link_that_leaves_through_another(self):
        # Each looks inside on its own: «up» leads to /sys, and «a/up/../..»
        # from /sys is /sys again, written. Followed, «up» already is /sys,
        # and the two «..» climb above the dump.
        base = self._write("silux-annex 1\nin /sys/a\nlink up -> ..\n"
                           "in /sys\nlink out -> a/up/../..\n")
        self.assertEqual(self._leaves(base), [])

    def test_no_folder_is_made_through_a_link(self):
        # «upup» leads above the dump; a later link inside it had its folder
        # made through it before any check.
        base = self._write("silux-annex 1\nin /sys/a\nlink up -> ..\nlink upup -> up/../..\n"
                           "in /sys/a/upup/made\nlink x -> y\n")
        self.assertFalse((base / "dump" / "made").exists())
        self.assertEqual(self._leaves(base), [])

    def test_another_version_or_a_broken_block(self):
        for block in ("silux-annex 2\n", "nothing here\n", "silux-annex 1\nin /\nsocket x\n",
                      "silux-annex 1\nin /\nbinary x\n| 00000010  00\n",
                      "silux-annex 1\nin /\nfile x\n|\"unclosed\n"):
            with self.subTest(block=block):
                self._write(block)


class TestWhatWasLeftOut(unittest.TestCase):

    def test_one_file_in_the_singular(self):
        from silux import render
        from silux.i18n import _
        one = [{"ruta": "/sys/class/drm/card1-HDMI-A-1/edid", "dato": "monitor_serial"}]
        self.assertTrue(render.annex_removed(one).startswith(
            _("report.annex.removed.one").split("{")[0]))
        self.assertNotIn("1", render.annex_removed(one).split(":")[0])
        two = one + [{"ruta": "/sys/class/drm/card1-DP-1/edid", "dato": "monitor_serial"}]
        self.assertIn("2", render.annex_removed(two).split(":")[0])


class TestInTheReport(unittest.TestCase):

    def test_found_between_its_fences(self):
        block = annex.to_text(EQUIPOS / "qemu-kvm")
        report = f"# Informe\n\nAlgo.\n\n<details>\n\n```text\n{block}```\n\n</details>\n"
        self.assertEqual(annex.find(report), block)

    def test_a_report_without_one(self):
        with self.assertRaises(annex.AnnexError):
            annex.find("# Informe\n\n```\nsilux-annex 1 en una frase\n")



def _build_of_this_copy() -> str:
    """The build a report from this checkout says it is: a commit that exists
    here, also in the CI's shallow clone."""
    import subprocess

    commit = subprocess.run(["git", "-C", str(EQUIPOS.parents[2]), "rev-parse", "--short=8",
                             "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    return f"20261212.{commit}"


def _report_with(block: str, build: Optional[str] = None) -> str:
    build = _build_of_this_copy() if build is None else build
    title = "# Informe de Silux 2026.12.12" + (f" ({build})" if build else "")
    return (f"{title}\n\nLo de siempre.\n\n## Anexo: los datos en crudo\n\n"
            f"<details>\n<summary>…</summary>\n\n```text\n{block}```\n\n</details>\n")


class TestImportingAReport(unittest.TestCase):
    """`tools/importar_informe.py`: from someone's report to a dump of the suite."""

    def setUp(self):
        import sys
        sys.path.insert(0, str(EQUIPOS.parent.parent.parent))
        from tools import importar_informe
        self.tool = importar_informe
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name)

    def _report(self, block: str) -> pathlib.Path:
        path = self.base / "informe.md"
        path.write_text(_report_with(block), encoding="utf-8")
        return path

    def test_the_dump_and_what_it_shows(self):
        dump = EQUIPOS / "qemu-kvm"
        target, photo = self.tool.import_report(
            self._report(annex.to_text(dump)), "otra-vm", self.base / "equipos")
        self.assertEqual(tree(target), tree(dump))
        self.assertEqual(photo.cpu.types[0].brand, "QEMU Virtual CPU version 2.5+")

    def test_a_serial_left_in_it_leaves_nothing(self):
        block = (annex.to_text(EQUIPOS / "qemu-kvm")
                 + "in /sys/devices/virtual/dmi/id\nfile board_serial = S4EWNX0M123456\n")
        with self.assertRaises(SystemExit) as caught:
            self.tool.import_report(self._report(block), "otra-vm", self.base / "equipos")
        self.assertIn("board_serial", str(caught.exception))
        self.assertNotIn("S4EWNX0M123456", str(caught.exception))
        self.assertFalse((self.base / "equipos").exists())

    def test_a_module_serial_from_an_older_version_is_erased(self):
        import shutil

        from silux import volcado

        copy = self.base / "i5-3330"
        shutil.copytree(EQUIPOS / "i5-3330", copy, symlinks=True)
        eeprom = next(copy.glob("sys/devices/*/*/i2c-*/*-0052/eeprom"))
        data = bytearray(eeprom.read_bytes())
        data[122:126] = b"\x07\x82\x70\xe4"
        eeprom.write_bytes(bytes(data))
        target, _photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "ddr3", self.base / "equipos")
        imported = (target / eeprom.relative_to(copy)).read_bytes()
        self.assertEqual(imported[122:126], bytes(4))
        self.assertEqual(volcado._spd_without_serial(imported)[0], imported)

    def test_the_manifest_says_what_this_version_reads(self):
        """An older version took the snapshot back to back and left the
        sources with a rate out: RAPL, on a machine that read it."""
        import json
        import shutil

        copy = self.base / "5800x3d"
        shutil.copytree(EQUIPOS / "5800x3d", copy, symlinks=True)
        manifest = copy / "manifiesto.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["fuentes"] = [s for s in data["fuentes"] if s != "cppc"]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        target, photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "x3d", self.base / "equipos")
        written = json.loads((target / "manifiesto.json").read_text(encoding="utf-8"))
        self.assertEqual(written["fuentes"], sorted(photo.capabilities))
        self.assertIn("cppc", written["fuentes"])

    def test_nvml_reasons_an_older_version_wrote_become_keys(self):
        import json
        import shutil

        copy = self.base / "i5-12450h"
        shutil.copytree(EQUIPOS / "i5-12450h", copy, symlinks=True)
        recording = copy / "grabado.json"
        data = json.loads(recording.read_text(encoding="utf-8"))
        data["nvml"]["tarjetas"][0]["throttle_reasons"] = ["límite de potencia del driver"]
        recording.write_text(json.dumps(data), encoding="utf-8")
        target, photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "rtx", self.base / "equipos")
        nvidia = next(g for g in photo.gpus if g.vendor == "NVIDIA")
        self.assertEqual(nvidia.throttle_reasons, ("gpu.throttle.nv.swpower",))

    def test_the_owners_time_zone_from_an_older_version_becomes_utc(self):
        """Annexes up to 12.9 carry the machine's zoneinfo, which says where
        its owner lives; a dump of the suite keeps UTC."""
        import shutil

        from silux import volcado

        copy = self.base / "qemu-kvm"
        shutil.copytree(EQUIPOS / "qemu-kvm", copy, symlinks=True)
        zone = copy / "usr/share/zoneinfo/Australia/Melbourne"
        zone.parent.mkdir(parents=True)
        zone.write_bytes(b"TZif2 Melbourne")
        (copy / "etc").mkdir(exist_ok=True)
        (copy / "etc/localtime").unlink(missing_ok=True)
        (copy / "etc/localtime").symlink_to("../usr/share/zoneinfo/Australia/Melbourne")
        target, _photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "otra-vm", self.base / "equipos")
        self.assertEqual((target / "etc/localtime").read_bytes(), volcado.UTC_ZONE)
        self.assertFalse((target / "usr/share/zoneinfo").exists())

    def test_a_zfs_pool_an_older_version_left_in_the_kernel_line_is_covered(self):
        import shutil

        copy = self.base / "qemu-kvm"
        shutil.copytree(EQUIPOS / "qemu-kvm", copy, symlinks=True)
        (copy / "proc/cmdline").write_text(
            "zfs=tank/ROOT/ana-desktop rw spl.spl_hostid=0x1a2b3c4d quiet\n")
        target, photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "otra-vm", self.base / "equipos")
        written = (target / "proc/cmdline").read_text()
        self.assertNotIn("tank", written)
        self.assertNotIn("0x1a2b3c4d", written)
        self.assertEqual(written, "zfs=… rw spl.spl_hostid=… quiet\n")

    def test_the_loader_cache_from_an_older_version_is_left_out(self):
        import shutil

        copy = self.base / "qemu-kvm"
        shutil.copytree(EQUIPOS / "qemu-kvm", copy, symlinks=True)
        (copy / "etc").mkdir(exist_ok=True)
        (copy / "etc" / "ld.so.cache").write_bytes(b"ld.so-1.7.0" + bytes(64))
        target, _photo = self.tool.import_report(
            self._report(annex.to_text(copy)), "otra-vm", self.base / "equipos")
        self.assertFalse((target / "etc" / "ld.so.cache").exists())

    def test_without_an_annex_or_a_manifest(self):
        for block in ("", "silux-annex 1\nin /proc\nfile version = Linux\n"):
            with self.subTest(block=block[:20]), self.assertRaises(SystemExit):
                path = self.base / "informe.md"
                path.write_text(_report_with(block) if block else "# Informe\n", encoding="utf-8")
                self.tool.import_report(path, "nada", self.base / "equipos")
        self.assertFalse((self.base / "equipos").exists())

    def test_a_build_that_is_no_commit_of_silux(self):
        # A report's title names the commit its copy was built from; one made
        # up, or edited by hand, rarely names one that exists.
        block = annex.to_text(EQUIPOS / "qemu-kvm")
        for build in ("", "20261212.0000000000", "20261212.0000000000-compat", "20261212",
                      "20261212.zzzzzzzz"):
            with self.subTest(build=build):
                path = self.base / "informe.md"
                path.write_text(_report_with(block, build), encoding="utf-8")
                with self.assertRaises(SystemExit) as caught:
                    self.tool.import_report(path, "otra-vm", self.base / "equipos")
                self.assertIn("commit", str(caught.exception))
                self.assertFalse((self.base / "equipos").exists())

    def test_a_build_with_changes_the_compatible_one_or_a_trial(self):
        block = annex.to_text(EQUIPOS / "qemu-kvm")
        for number, suffix in enumerate(("+", "-compat", "+-compat", "-prueba")):
            with self.subTest(suffix=suffix):
                path = self.base / "informe.md"
                path.write_text(_report_with(block, _build_of_this_copy() + suffix),
                                encoding="utf-8")
                target, _photo = self.tool.import_report(path, f"vm{number}",
                                                         self.base / "equipos")
                self.assertTrue(target.is_dir())

    def test_a_manifest_that_leaves_the_dump_leaves_nothing(self):
        import json
        import shutil

        # Mounted, the dump is `<temp>/silux-equipo-…/raiz`: three «..» from
        # its /sys are the temporary folder, where this one is too.
        outside = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        copy = self.base / "qemu-kvm"
        shutil.copytree(EQUIPOS / "qemu-kvm", copy, symlinks=True)
        manifest = json.loads((copy / "manifiesto.json").read_text())
        manifest["vacios"].append(f"/sys/../../../{outside.name}/made")
        (copy / "manifiesto.json").write_text(json.dumps(manifest))
        with self.assertRaises(SystemExit) as caught:
            self.tool.import_report(self._report(annex.to_text(copy)), "otra-vm",
                                    self.base / "equipos")
        self.assertIn("vacios", str(caught.exception))
        self.assertFalse((outside / "made").exists())
        self.assertFalse((self.base / "equipos").exists())


class TestTheManifestStaysInside(unittest.TestCase):
    """The manifest comes with the annex, from someone else's report:
    mounting a dump makes its empty folders and locks its unreadable files,
    and none of that may happen outside the dump's copy."""

    def setUp(self):
        import shutil

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dump = pathlib.Path(tmp.name) / "qemu-kvm"
        shutil.copytree(EQUIPOS / "qemu-kvm", self.dump, symlinks=True)
        # Where a path that climbs out of the copy lands: the copy is
        # `<temp>/silux-equipo-…/raiz`, so three «..» from its /sys are the
        # temporary folder, where this one is too.
        self.outside = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, ignore_errors=True)
        (self.outside / "locked").mkdir(mode=0o755)
        self.up = f"/sys/../../../{self.outside.name}"
        self.manifest = (self.dump / "manifiesto.json").read_text()

    def _mount_with(self, key: str, entry) -> None:
        """Mount the dump with `entry` added to the manifest's `key`, or with
        `entry` as the whole manifest."""
        import json

        from silux import volcado

        manifest = json.loads(self.manifest)
        if key == "whole":
            manifest = entry
        else:
            manifest[key] = manifest.get(key, []) + [entry]
        (self.dump / "manifiesto.json").write_text(json.dumps(manifest))
        with self.assertRaises(volcado.DumpError), volcado.mounted(self.dump):
            pass

    def test_a_path_that_climbs_out_touches_nothing(self):
        import stat

        for key, entry in (("vacios", f"{self.up}/made"), ("sin_leer", f"{self.up}/made"),
                           ("ilegibles", f"{self.up}/locked")):
            with self.subTest(key=key):
                self._mount_with(key, entry)
                self.assertFalse((self.outside / "made").exists())
                self.assertEqual(stat.S_IMODE((self.outside / "locked").stat().st_mode), 0o755)

    def test_what_is_not_a_path_of_the_dump(self):
        (self.dump / "sys" / "link").symlink_to("../proc")
        for key, entry in (("vacios", "/home/someone/made"), ("vacios", "/sys//made"),
                           ("sin_leer", "/sys/./made"), ("vacios", 5), ("vacios", "/sys/a\x00b"),
                           ("ilegibles", "/sys/link"), ("vacios", "/sys/link/made"),
                           ("whole", ["vacios"])):
            with self.subTest(key=key, entry=entry):
                self._mount_with(key, entry)


class TestThisMachine(unittest.TestCase):
    """The annex of the machine running the suite, made as the report makes it."""

    def test_it_is_this_machine_read_back(self):
        from silux import volcado
        from silux.collector import Collector

        block, reason = annex.of_this_machine()
        self.assertIsNone(reason)
        with tempfile.TemporaryDirectory() as tmp:
            annex.to_folder(block, pathlib.Path(tmp) / "back")
            photo = volcado.snapshot_of(pathlib.Path(tmp) / "back")
        live = Collector().snapshot()
        self.assertEqual([t.brand for t in photo.cpu.types], [t.brand for t in live.cpu.types])
        self.assertEqual(len(photo.cpu.logical), len(live.cpu.logical))


if __name__ == "__main__":
    unittest.main()
