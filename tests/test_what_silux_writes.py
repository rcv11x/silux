"""Every file Silux writes is on the uninstaller's list, or says here why not.

Two ways, since neither sees it all: the code is read, and each place that
writes has to be below; and the parts that write are run in an empty HOME,
and everything they leave there has to be on the list."""

import ast
import collections
import contextlib
import datetime
import os
import pathlib
import re
import tempfile
import unittest
from unittest import mock

from silux import desktop, history, logfile, presence, registro, render, saved, settings, uninstall, volcado
from tests import qt

PACKAGE = pathlib.Path(desktop.__file__).parent
NATIVE = PACKAGE.parent / "native" / "silux_bench" / "src"

# Why a place that writes isn't on the list.
CHOSEN = "where the user says, with the name they give it"
ONLY_THE_FOLDER = "a folder: it goes if it is empty"
TEMPORARY = "a temporary folder or file of its own, gone when it is done with"
DEVICE = "a device or the null one, not a file"
ROOT = "the permissions', as root: `instalar.uninstall` removes both"
NOT_A_FILE = "an address, a picture in memory or one of Silux's own, to read"
TOOL = "a tool of the repository"
SHORTCUT = "the shortcuts and the icons, `desktop._find`"

# Each function that writes, by its module: the names it gives, as examples
# that have to be on the list, or why not.
DATA = ".local/share/silux"
ICONS = [f"{folder}/{name}" for folder in ("run/silux-icons", ".cache/silux/icons")
         for name in ("arrow-8A94A6-down-5x3.2.png", "check-0F1216-15.png", "sensor-pin-FF9E57.png")]
WRITES = {
    "amdgpu.py": {"query": DEVICE, "vbios": DEVICE},
    "annex.py": {"main": TEMPORARY, "to_folder": TEMPORARY},
    "chip_turn.py": {"_lock_file": ["run/silux-chips.lock"]},
    "cli.py": {"_write_as_root": CHOSEN, "_write_report": CHOSEN},
    "cpu_ranking.py": {"save": TOOL},
    "cputest.py": {"save_history": [f"{DATA}/cpu-tests.json"]},
    "desktop.py": {"_replace_text": [".config/menus/.silux-ab12cd_9",
                                     ".local/share/applications/.silux-ab12cd_9",
                                     "Desktop/.silux-ab12cd_9"],
                   "_write_entry": ONLY_THE_FOLDER, "render_icons": SHORTCUT, "render_png": SHORTCUT,
                   "move_appimage": ["AppImages/.silux-ab12cd_9.part"]},
    "disktest.py": {"save_history": [f"{DATA}/disk-tests.json"]},
    "gpuapi.py": {"_capturing": TEMPORARY, "_silenced": DEVICE, "_vaapi_of": DEVICE},
    "history.py": {"make_private": ONLY_THE_FOLDER},
    "history_store.py": {
        "_connect": [f"{DATA}/silux.db{end}" for end in ("", "-wal", "-shm", "-journal")],
        "_mark_damaged": [f"{DATA}/silux.db.dañada"],
        "_migrate": [f"{DATA}/silux.db.v2.copia", f"{DATA}/silux.db.v2.copia-journal"],
        "_prepare": [f"{DATA}/silux.db.lock"],
        "_rescue_and_set_aside": [f"{DATA}/silux.db.rescate", f"{DATA}/silux.db.rescate-journal"],
        "_set_aside": [f"{DATA}/silux.db.roto", f"{DATA}/silux.db.roto.2", f"{DATA}/silux.db.roto.2-wal"],
        "_take_over_the_old_file": [f"{DATA}/silux.db-wal", f"{DATA}/historial.db-wal"],
        "used_in": "only read"},
    "i915.py": {"query": DEVICE},
    "logfile.py": {"_open_own": [f"{DATA}/silux.log"], "_write": [f"{DATA}/silux.log.1"],
                   "set_trap": [f"{DATA}/crash-ab12cd_9.txt"]},
    "memtest.py": {"save_history": [f"{DATA}/memory-tests.json"]},
    "presence.py": {"_open": ["run/silux-open.lock", f"{DATA}/silux-open.lock"]},
    "privileged/client.py": {"_open": TEMPORARY},
    "privileged/instalar.py": {"_make_folders": ROOT, "_temporary": ROOT, "_write_both": ROOT},
    "registro.py": {"open": [f"{DATA}/registros/silux-20261226-1200.csv"]},
    "report_send.py": {"private_folder": ONLY_THE_FOLDER,
                       "write": [".cache/silux/send/report-ab12cd_9.md"]},
    "saved.py": {"_set_aside": [f"{DATA}/cpu-tests.json.broken", f"{DATA}/disk-tests.json.v3.1"],
                 "save": [f"{DATA}/memory-tests.tmp"]},
    "settings.py": {"save": [".config/silux/settings.json", ".config/silux/settings.json.tmp"]},
    "sysroot.py": {"apply_second_reading": TEMPORARY},
    "ui/app.py": {"_guardar": "`settings.save`", "_on_share_save": CHOSEN, "_run": CHOSEN,
                  "_save_report": CHOSEN,
                  "_send_report": [f"{DATA}/informes/informe-silux-2026-12-26.md",
                                   f"{DATA}/informes/silux-report-2026-12-26-2.md"]},
    "ui/pages/cputest.py": {"save_image": CHOSEN},
    # The test's own file is the native module's.
    "ui/pages/disktest.py": {"start": ONLY_THE_FOLDER},
    "ui/pages/monitor.py": {"_alternar_registro": ONLY_THE_FOLDER},
    "ui/pages/settings.py": {"_open_config_folder": ONLY_THE_FOLDER, "_open_data_folder": ONLY_THE_FOLDER},
    "ui/tarjeta.py": {"guardar": CHOSEN, "save_image": CHOSEN},
    "ui/theme.py": {"_arrow_icon": ICONS, "_check_icon": ICONS, "sensor_icon": ICONS},
    "uninstall.py": {"_move": "the trash's folder"},
    "updates.py": {"install": ["AppImages/.silux-ab12cd_9.part"]},
    "volcado.py": dict.fromkeys((
        "_from_outside", "_link", "_nvml_reasons_as_keys", "_rename_all", "_second_reading_of_what_is_left",
        "_without_found", "_without_free_texts", "bring_up_to_date", "clean_contents", "copy_file",
        "cover_names_again", "cover_port_links", "describe", "directory", "drop_absent_traffic",
        "drop_serial_interfaces", "dump", "mounted", "rename_interfaces", "utc_time_zone"), TEMPORARY),
    "xe.py": {"query": DEVICE},
    # Opened, with something that isn't a mode: it can't be told by reading.
    "report_upload.py": {"post": NOT_A_FILE},
    "ui/circuit.py": {"_drawn": NOT_A_FILE},
    "ui/icons.py": {"_read_svg": NOT_A_FILE},
}
WRITES["ui/pages/monitor.py"]["_registrar"] = "`registro.open`"
WRITES["updates.py"]["open_url"] = NOT_A_FILE

# How many times, where it is more than one: another in the same function has
# to be looked at too. Not of what is only in a temporary folder.
TIMES = {
    ("cli.py", "_write_as_root"): 2,
    ("desktop.py", "_replace_text"): 2,
    ("desktop.py", "move_appimage"): 7, ("desktop.py", "render_icons"): 2,
    ("desktop.py", "render_png"): 2,
    ("history_store.py", "_connect"): 2, ("history_store.py", "_rescue_and_set_aside"): 3,
    ("history_store.py", "_set_aside"): 2,
    ("privileged/instalar.py", "_write_both"): 4,
    ("registro.py", "open"): 2, ("saved.py", "save"): 2, ("settings.py", "save"): 3,
    ("ui/app.py", "_send_report"): 2,
    ("ui/theme.py", "_arrow_icon"): 2, ("ui/theme.py", "_check_icon"): 2, ("ui/theme.py", "sensor_icon"): 2,
    ("uninstall.py", "_move"): 2, ("updates.py", "install"): 2,
}


class _Writes(ast.NodeVisitor):
    """The calls of a module that make or change a file, by the function they
    are in."""

    ALWAYS = {"write_text", "write_bytes", "touch", "mkstemp", "mkdtemp", "NamedTemporaryFile",
              "TemporaryFile", "TemporaryDirectory", "symlink_to", "hardlink_to", "symlink", "link",
              "makedirs", "mkdir", "copyfile", "copytree", "copy2", "copyfileobj", "rename", "renames",
              "mkfifo", "mknod", "QSettings", "QSaveFile", "QLockFile", "QTemporaryFile", "QFile",
              "QImageWriter", "QPdfWriter", "ZipFile", "FileHandler", "RotatingFileHandler",
              "TimedRotatingFileHandler"}
    # Those whose `open` takes the path before the mode, as the built-in one.
    OPENERS = ("", "io", "gzip", "lzma", "bz2", "codecs", "tarfile")

    def __init__(self) -> None:
        self.where = ["<module>"]
        self.found: collections.Counter = collections.Counter()

    def visit_ImportFrom(self, node) -> None:  # noqa: N802
        # Without the module in front, the calls wouldn't be told.
        if (node.module, True) in ((module, name in names) for module, names in (
                ("os", ("replace", "open")), ("sqlite3", ("connect",)), ("shutil", ("copy", "move")))
                for name in (alias.name for alias in node.names)):
            self.found[self.where[-1]] += 1

    def visit_FunctionDef(self, node) -> None:  # noqa: N802
        self.where.append(node.name)
        self.generic_visit(node)
        self.where.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node) -> None:  # noqa: N802
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        of = node.func.value.id if isinstance(node.func, ast.Attribute) \
            and isinstance(node.func.value, ast.Name) else ""
        if (name in self.ALWAYS
                or (of, name) in (("os", "replace"), ("sqlite3", "connect"), ("shutil", "copy"),
                                  ("shutil", "move"))
                # A path's: a text's takes two, a dataclass's names them.
                or (name == "replace" and isinstance(node.func, ast.Attribute)
                    and len(node.args) == 1 and not node.keywords)
                # An image's: a painter's takes none.
                or (name == "save" and node.args)
                or (name == "open" and self._writes(node, of))):
            self.found[self.where[-1]] += 1
        self.generic_visit(node)

    @classmethod
    def _writes(cls, node, of: str) -> bool:
        """One whose mode isn't written there may."""
        if of == "os":
            flags = {getattr(part, "attr", "") for argument in node.args[1:2] for part in ast.walk(argument)}
            return not {"O_RDONLY", "O_PATH"} & flags
        path_first = of in cls.OPENERS and (of or isinstance(node.func, ast.Name))
        modes = [keyword.value for keyword in node.keywords if keyword.arg == "mode"]
        modes += node.args[1 if path_first else 0:][:1]
        return any(not (isinstance(mode, ast.Constant) and isinstance(mode.value, str))
                   or re.search(r"[wax+]", mode.value) for mode in modes)


def writes_in(source: str) -> dict[str, int]:
    """How many times each function does."""
    visitor = _Writes()
    visitor.visit(ast.parse(source))
    return dict(visitor.found)


class _InAnEmptyHome(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"), "XDG_RUNTIME_DIR": str(self.home / "run")})
        patch.start()
        self.addCleanup(patch.stop)
        (self.home / "run").mkdir(mode=0o700)

    def _box(self, path: pathlib.Path) -> str:
        """The box that removes it, or nothing."""
        for place in uninstall.closed_list(self.home / "AppImages" / "silux.AppImage"):
            if place.folder == path.parent and place.names.fullmatch(path.name):
                return place.box
        found = desktop._find(desktop.current_launcher())
        return "shortcuts" if path in found.own else ""


class TestTheCode(_InAnEmptyHome):

    def test_every_place_that_writes_is_here(self):
        found = {}
        for path in sorted(PACKAGE.rglob("*.py")):
            if where := writes_in(path.read_text(encoding="utf-8")):
                module = path.relative_to(PACKAGE).as_posix()
                found[module] = {function: 1 if WRITES.get(module, {}).get(function) == TEMPORARY else times
                                 for function, times in where.items()}
        self.maxDiff = None
        self.assertEqual(found, {
            module: {function: TIMES.get((module, function), 1) for function in where}
            for module, where in WRITES.items()},
            "something new writes: put its file on the uninstaller's list "
            "(`uninstall.closed_list`) and here, or say why it doesn't go")

    def test_what_they_write_is_on_the_list(self):
        for module, functions in WRITES.items():
            for function, names in functions.items():
                for name in names if isinstance(names, list) else ():
                    with self.subTest(module=module, function=function, name=name):
                        self.assertTrue(self._box(self.home / name))

    def test_the_check_sees_them(self):
        for line in ("path.write_text(x)", "open(p, 'w')", "p.open('ab')", "open(p, mode='x')",
                     "os.open(p, os.O_WRONLY | os.O_CREAT)", "tempfile.mkstemp()", "a.replace(b)",
                     "os.replace(a, b)", "sqlite3.connect(p)", "pixmap.save(p, 'PNG')",
                     "shutil.copyfile(a, b)", "QSettings('silux')", "open(p, mode)", "p.open(mode)",
                     "open(p, 'a' if x else 'w')", "os.open(p, flags)", "tarfile.open(p, 'w')",
                     "bz2.open(p, 'wb')", "zipfile.ZipFile(p, 'w')", "from os import replace"):
            self.assertEqual(writes_in(f"def new():\n    {line}"), {"new": 1}, line)
        # A second one where there was one already.
        self.assertEqual(writes_in("def new():\n    a.touch()\n    b.touch()"), {"new": 2})
        for line in ("open(p)", "text.replace('a', 'b')", "replace(prefs, theme='dark')",
                     "painter.save()", "os.open(p, os.O_RDONLY)", "p.open('rb')", "p.unlink()",
                     "tarfile.open(p)", "gzip.open(p, 'rb')"):
            self.assertEqual(writes_in(f"def new():\n    {line}"), {}, line)

    def test_the_native_module_makes_one_file(self):
        # And with the name the list has.
        making = re.compile(r"O_CREAT|O_TMPFILE|File::create|fs::write|OpenOptions|create_dir|fs::copy|"
                            r"fs::rename|libc::(?:rename|mkdir|link|symlink)")
        found = set()
        for path in NATIVE.rglob("*.rs"):
            if path.is_relative_to(NATIVE / "bin"):
                continue                # not in what is shipped
            source = path.read_text(encoding="utf-8").partition("\nmod tests {")[0]
            if making.search("\n".join(line for line in source.splitlines()
                                       if not line.strip().startswith("//"))):
                found.add(path.relative_to(NATIVE).as_posix())
        self.assertEqual(found, {"disk/target.rs"})
        source = (NATIVE / "disk" / "target.rs").read_text(encoding="utf-8")
        prefix = re.search(r'NAME_PREFIX: &str = "([^"]+)"', source).group(1)
        digits = int(re.search(r"NAME_DIGITS: usize = (\d+)", source).group(1))
        self.assertEqual(self._box(self.home / ".cache" / "silux" / f"{prefix}{'0a' * (digits // 2)}"),
                         "data")


class TestRunning(_InAnEmptyHome):

    def test_everything_left_in_the_home_folder_is_on_the_list(self):
        from silux import cputest, disktest, memtest, report_send
        from silux.history_store import HistoryStore
        from silux.ui import theme

        qt.app()
        self.addCleanup(logfile.stop)
        self.addCleanup(presence.leave)
        presence.announce()
        logfile.start(window=True)
        logfile.failure("test", "something", "")
        logfile.flush()
        settings.save(settings.Preferences())
        store = HistoryStore(history.data_dir())
        store.record("cpu/usage", "%", 1.0, store._clock())
        store.flush_now()
        self.addCleanup(store.close)
        for test in (cputest, memtest, disktest):
            # Twice, the second over one of another version.
            saved.save(test.history_path(), 1000, [], ())
            saved.save(test.history_path(), test.HISTORY_VERSION, [], ())
        theme.stylesheet(theme.DARK)
        theme.sensor_icon("temperature", theme.DARK)
        with mock.patch.object(desktop, "refresh_caches"):
            desktop.set_shortcuts(True, True)
        registro.folder().mkdir(parents=True)
        (registro.folder() / registro.suggested_name()).touch()
        history.reports_dir().mkdir(parents=True)
        (history.reports_dir() / render.report_file_name(
            uninstall._processor(), datetime.date.today())).touch()
        (report_send.private_folder() / "report-ab12cd34.md").touch()

        written = [path for path in self.home.rglob("*") if not path.is_dir()]
        self.assertGreater(len(written), 25)
        self.assertEqual([str(path.relative_to(self.home)) for path in written if not self._box(path)], [])


class TestTheDumps(unittest.TestCase):
    """The only place that removes a folder with what is in it makes sure it
    is one of a dump being made."""

    def test_only_in_its_own_temporary_folder(self):
        with contextlib.ExitStack() as stack:
            work = pathlib.Path(stack.enter_context(
                tempfile.TemporaryDirectory(prefix=volcado.WORK_PREFIXES[0])))
            other = pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory()))
            (work / "dump" / "etc").mkdir(parents=True)
            (other / "etc").mkdir()
            (other / "etc" / "mine.txt").touch()
            # A link in the dump that leads out of it.
            (work / "dump" / "out").symlink_to(other)
            for folder in (other / "etc", other, work, work / "dump" / "out" / "etc",
                           pathlib.Path(tempfile.gettempdir())):
                with self.subTest(folder=folder), self.assertRaises(PermissionError):
                    volcado._drop_folder(folder)
            volcado._drop_folder(work / "dump" / "out")
            self.assertTrue((other / "etc" / "mine.txt").exists())
            volcado._drop_folder(work / "dump" / "etc")
            self.assertFalse((work / "dump" / "etc").exists())


if __name__ == "__main__":
    unittest.main()
