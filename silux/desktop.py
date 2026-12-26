"""The icon and the menu entry on the user's desktop.

Without them the application doesn't appear in the launcher and the taskbar
gives it a generic icon. Everything goes to `~/.local/share`, so no root is
needed and nothing of the system is touched.

It lives in the package, not in `tools/`, because two places use it: the
`tools/install_desktop.py` tool and the button in Settings, which must also
work from the AppImage, where `tools/` doesn't travel.

The entry points at what is running, and each way of running it has its own
(`current_launcher`):

- from the AppImage, `silux.desktop` opens the `.AppImage` file, not the
  temporary folder it is mounted on, which goes away on exit;
- from source, `silux-dev.desktop`, «Silux (desarrollo)», with its own icon
  and identifier: the AppImage's and the repository's live side by side, and
  removing one doesn't leave the other without an icon;
- from an installed package, `silux.desktop` with `silux-gui`.

The PNGs are rendered from the SVG with Qt, already a dependency of the
interface, so neither rsvg-convert nor Inkscape is needed. With
`QImageReader` rather than `QtSvg`, which isn't in the AppImage; the `qsvg`
plugin is.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Callable, Mapping, Optional

from . import updates
from .i18n import _
from .system_env import system_environment

ROOT = pathlib.Path(__file__).resolve().parent.parent
SVG = pathlib.Path(__file__).resolve().parent / "ui" / "assets" / "silux.svg"

APP_ID = "silux"
DEV_APP_ID = "silux-dev"
# The sizes freedesktop's icon specification asks for, plus those Plasma and
# GNOME use in practice for the taskbar.
SIZES = (16, 22, 24, 32, 48, 64, 128, 256, 512)

# The project's name before it was called silux. Its installer left
# `cpuz.desktop` and its icon set, and nothing removed them: the menu kept an
# entry launching a module that no longer exists from a folder that doesn't
# either. Removed only if it is ours; a CPU-Z under Wine is something else.
LEGACY_ID = "cpuz"
LEGACY_MODULE = "cpuz.ui.app"
MODULE = "silux.ui.app"

# The words someone would search the launcher with. Without accents as well
# as with them, since nobody types «caché» with its accent when searching,
# and without trademarks: the name was changed precisely to stay clear of
# them.
KEYWORDS = (
    "hardware;cpu;procesador;processor;gpu;grafica;gráfica;graphics;tarjeta;"
    "radeon;geforce;vram;memoria;memory;ram;dimm;cache;caché;placa;motherboard;"
    "bios;uefi;red;network;ethernet;wifi;ip;monitor;pantalla;display;edid;"
    "sensor;sensores;temperatura;temperature;ventilador;fan;rpm;voltaje;"
    "voltage;vatios;watts;frecuencia;frequency;mhz;ghz;reloj;clock;"
    "monitorizacion;monitorización;monitoring;diagnostico;diagnóstico;info;"
    "sistema;system;"
)

# The identifier goes in three places that must match: the file's name (the
# window's `app_id` on Wayland), `Icon=` and `StartupWMClass=`, which X11
# compares with the window's class. `Version` is the specification's 1.4: no
# key here is newer, and desktop-file-validate up to 0.26 (Ubuntu 22.04, and
# the AppImage catalog's check) rejects 1.5 as unknown.
DESKTOP_TEMPLATE = f"""[Desktop Entry]
Type=Application
Version=1.4
Name=@NAME@
Name[en]=@NAME_EN@
GenericName=Información y sensores del equipo
GenericName[en]=Hardware information and sensors
Comment=Qué hardware tienes y qué está haciendo ahora mismo
Comment[en]=What hardware you have and what it is doing right now
Exec=@EXEC@
TryExec=@TRYEXEC@
Path=@PATH@
Icon=@ID@
Terminal=false
Categories=System;Monitor;
Keywords={KEYWORDS}
StartupNotify=true
StartupWMClass=@ID@
"""


class DesktopError(RuntimeError):
    """What prevents installing, said for whoever reads it."""


@dataclass(frozen=True)
class Launcher:
    """How this copy of silux is opened from the menu."""

    mode: str                       # "appimage", "development" or "package"
    app_id: str
    name: str
    name_en: str
    # The command, argument by argument. Empty if unknown: an AppImage
    # mounted without `$APPIMAGE` doesn't say where its file is.
    command: tuple[str, ...]
    working_dir: str = ""


def source_checkout() -> Optional[pathlib.Path]:
    """The repository's folder, if this silux runs from its source."""
    if (ROOT / "pyproject.toml").is_file() and (ROOT / "tools" / "install_desktop.py").is_file():
        return ROOT
    return None


def current_launcher(environ: Optional[Mapping[str, str]] = None) -> Launcher:
    """This copy, or the AppImage `environ` names. This process' own
    `$APPIMAGE` may be another program's: Silux opened from the terminal of
    an editor that is an AppImage inherits it, and would move the editor."""
    env = os.environ if environ is None else environ
    if env.get("APPIMAGE") and (environ is not None or updates.appimage_is_ours(env)):
        return Launcher("appimage", APP_ID, "Silux", "Silux", (env["APPIMAGE"],))
    if "/.mount_" in sys.executable:
        return Launcher("appimage", APP_ID, "Silux", "Silux", ())
    if (root := source_checkout()) is not None:
        return Launcher("development", DEV_APP_ID, "Silux (desarrollo)",
                        "Silux (development)", (sys.executable, "-m", MODULE), str(root))
    if (script := shutil.which("silux-gui")):
        return Launcher("package", APP_ID, "Silux", "Silux", (script,))
    return Launcher("package", APP_ID, "Silux", "Silux", (sys.executable, "-m", MODULE))


def data_home() -> pathlib.Path:
    return pathlib.Path(os.environ.get("XDG_DATA_HOME") or (pathlib.Path.home() / ".local" / "share"))


def hicolor() -> pathlib.Path:
    return data_home() / "icons" / "hicolor"


def icon_path(size: int, app_id: str = APP_ID) -> pathlib.Path:
    return hicolor() / f"{size}x{size}" / "apps" / f"{app_id}.png"


def scalable_path(app_id: str = APP_ID) -> pathlib.Path:
    return hicolor() / "scalable" / "apps" / f"{app_id}.svg"


def desktop_path(app_id: str = APP_ID) -> pathlib.Path:
    return data_home() / "applications" / f"{app_id}.desktop"


def icon_files(app_id: str) -> list[pathlib.Path]:
    """The icons Silux writes with that name, those that are there. One of
    another size, or a link, was put there by the user. `SIZES` has every
    size there has been: one no longer rendered has to stay on this list."""
    paths = [icon_path(size, app_id) for size in SIZES] + [scalable_path(app_id)]
    return sorted(path for path in paths if path.is_file() and not path.is_symlink())


def _read(path: pathlib.Path) -> Optional[str]:
    """Its text, that `_replace_text` writes back byte by byte: with its line
    endings and with what isn't UTF-8."""
    try:
        return path.read_bytes().decode("utf-8", "surrogateescape")
    except OSError:
        return None


def legacy_files(launcher: Launcher) -> list[pathlib.Path]:
    """What an old version left and this one no longer writes.

    The entry from when the project was called cpuz; and, if this copy is the
    repository's, the `silux.desktop` the installer used to write for the
    source, which now belongs to whoever runs it packaged.
    """
    old_files: list[pathlib.Path] = []
    text = _read(desktop_path(LEGACY_ID))
    # One that is a link was put there by the user.
    if text is not None and LEGACY_MODULE in text and not desktop_path(LEGACY_ID).is_symlink():
        old_files += [desktop_path(LEGACY_ID), *icon_files(LEGACY_ID)]
    if launcher.mode == "development" and not desktop_path(APP_ID).is_symlink():
        text = _read(desktop_path(APP_ID))
        # The source's says its folder: without one, it is a package's that has
        # no `silux-gui` in the PATH, with the same command.
        if text is not None and MODULE in text and _installed_command(text)[1]:
            old_files += [desktop_path(APP_ID), *icon_files(APP_ID)]
    return old_files


def _remove_legacy(launcher: Launcher) -> None:
    for old in legacy_files(launcher):
        if old.suffix == ".desktop":
            _take_away(old)
        else:
            old.unlink()


# -- the command --------------------------------------------------------------

# What makes an argument need quotes under the desktop entry specification.
# Inside the quotes, these four take a backslash.
_SHELL_SPECIAL = set(" \t\n\"'\\><~|&;$*?#()`")
_NEEDS_BACKSLASH = re.compile(r'(["`$\\])')


def _quote(argument: str) -> str:
    # `%` starts a field code (`%f`, `%U`); a literal one is written twice.
    return _quoted(argument).replace("%", "%%")


def _quoted(argument: str) -> str:
    if argument and not (_SHELL_SPECIAL & set(argument)):
        return argument
    return '"' + _NEEDS_BACKSLASH.sub(r"\\\1", argument) + '"'


def exec_line(command: tuple[str, ...]) -> str:
    """The command as it goes in `Exec=`.

    Two layers: the quoting, and on top the file's string value, where a
    backslash is written twice.
    """
    return " ".join(_quote(a) for a in command).replace("\\", "\\\\")


def _split(value: str) -> list[str]:
    """Split the command by the specification's rules, not the shell's:
    inside quotes, a backslash only escapes `"`, `` ` ``, `$` and itself."""
    parts: list[str] = []
    current: Optional[str] = None
    i = 0
    while i < len(value):
        c = value[i]
        if c in " \t":
            if current is not None:
                parts.append(current)
                current = None
        elif c == '"':
            current = current or ""
            i += 1
            while i < len(value) and value[i] != '"':
                if value[i] == "\\" and i + 1 < len(value) and value[i + 1] in '"`$\\':
                    i += 1
                current += value[i]
                i += 1
        else:
            current = (current or "") + c
        i += 1
    if current is not None:
        parts.append(current)
    return parts


def _string_value(value: str) -> str:
    """A path as a string value of the file: backslashes and control
    characters escaped, and a leading space kept."""
    escrito = (value.replace("\\", "\\\\").replace("\n", "\\n")
               .replace("\t", "\\t").replace("\r", "\\r"))
    return "\\s" + escrito[1:] if escrito.startswith(" ") else escrito


def parse_exec(value: str) -> tuple[str, ...]:
    """The reverse of `exec_line`, without the field codes."""
    empty = re.sub(r"\\(.)", lambda m: "\\" if m.group(1) == "\\" else m.group(0), value)
    return tuple(p.replace("%%", "%") for p in _split(empty)
                 if not re.fullmatch(r"%[a-zA-Z]", p))


def entry_text(launcher: Launcher) -> str:
    text = (DESKTOP_TEMPLATE
             .replace("@NAME@", launcher.name)
             .replace("@NAME_EN@", launcher.name_en)
             .replace("@EXEC@", exec_line(launcher.command))
             .replace("@TRYEXEC@", _string_value(launcher.command[0] if launcher.command else ""))
             .replace("@PATH@", launcher.working_dir)
             .replace("@ID@", launcher.app_id))
    if not launcher.working_dir:
        text = "\n".join(line for line in text.splitlines() if line != "Path=") + "\n"
    return text


# -- whose an entry is ----------------------------------------------------------
#
# Two lines of Silux's own at the end of each entry it writes. `X-Silux-File`,
# which file the AppImage is, so that one moved is known from another copy;
# and `X-Silux`, the print of all the rest: with it as it was, nobody has
# changed the entry.
FILE_KEY, PRINT_KEY = "X-Silux-File=", "X-Silux="

# The entries of the versions without a print, with the values that change
# taken out (`_form`): from 0.4.0rc1, from 0.4.0rc11 and from 2026.12.4, each
# as «Silux» and as «Silux (desarrollo)». `tests/fixtures/entries` has them as
# each version's own code wrote them.
FORMER_FORMS = frozenset({
    "e4c6465cde12e6ab", "3a6c1a7a4a6a62c7", "f2da803695813e6b",
    "e7684c4b148869a5", "0a804c2fddd0d760", "53a5d7b803bf2278"})


def _file_mark(launcher: Launcher) -> str:
    """Which file the AppImage is: the same one moved in its disk keeps the
    three, and a copy of it doesn't. Empty if it isn't one or isn't there."""
    if launcher.mode != "appimage" or not launcher.command:
        return ""
    seen = identity(pathlib.Path(os.path.realpath(launcher.command[0])))
    return "" if seen is None else "-".join(map(str, seen[1:]))


def _print_of(text: str) -> str:
    rest = "\n".join(line for line in text.splitlines() if not line.startswith(PRINT_KEY))
    return hashlib.sha256(rest.encode("utf-8", "surrogateescape")).hexdigest()[:32]


def written_text(launcher: Launcher) -> str:
    """The entry as Silux writes it on this computer: with its two lines."""
    text = entry_text(launcher)
    if mark := _file_mark(launcher):
        text += f"{FILE_KEY}{mark}\n"
    return f"{text}{PRINT_KEY}{_print_of(text)}\n"


def _value(text: str, key: str) -> Optional[str]:
    """A key's, in the entry's own group."""
    group = ""
    for line in text.splitlines():
        if line.startswith("["):
            group = line.strip()
        elif group == "[Desktop Entry]" and line.startswith(key):
            return line[len(key):]
    return None


def _form(text: str) -> str:
    """The print of an entry with the values that change taken out."""
    blank = re.sub(r"^(Exec|TryExec|Path)=.*$", r"\1=", text, flags=re.M)
    return hashlib.sha256(blank.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def by_silux(text: str) -> bool:
    """Whether the entry is as Silux wrote it, this version or another: then
    nothing of the user's is lost by writing it again."""
    kept = _value(text, PRINT_KEY)
    if kept is not None:
        return kept == _print_of(text)
    if _form(text) not in FORMER_FORMS:
        return False
    command, _folder = _installed_command(text)
    # An option added is the user's.
    if not command or command[1:] not in ((), ("-m", MODULE)):
        return False
    tried = _value(text, "TryExec=")
    return _value(text, "Exec=") == exec_line(command) and tried in (None, _string_value(command[0]))


def _silux_in(words: list[str]) -> tuple[int, int]:
    """Where in a command Silux is, from one word to another: past an `env`
    and its variables, or run by a program of the user's. Without anything
    called so, the program."""
    start = 0
    if words and os.path.basename(words[0]) == "env":
        start = 1
        while start < len(words) - 1 and (words[start].startswith("-") or "=" in words[start]):
            start += 1
    names = [os.path.basename(word).lower() for word in words]
    for number in range(start, len(words)):
        if tuple(words[number + 1:number + 3]) == ("-m", MODULE):
            return number, number + 3
        if names[number].endswith(".appimage") or names[number] in ("silux", "silux-gui"):
            return number, number + 1
    return start, start + 1


def _opened_by(text: str) -> tuple[tuple[str, ...], str]:
    """What Silux an entry opens and in which folder, whatever is around it."""
    command, folder = _installed_command(text)
    start, end = _silux_in(list(command))
    words = list(command[start:end])
    if words and os.sep not in words[0]:
        words[0] = shutil.which(words[0]) or words[0]
    return tuple(words), folder


def opens_this(text: str, launcher: Launcher) -> bool:
    command, folder = _opened_by(text)
    return _opens_this(command, folder if len(command) > 1 else launcher.working_dir, launcher)


def _follows(text: str, launcher: Launcher, former: str = "") -> bool:
    """Whether the entry is this copy's: it opens it, or opened it where it
    was, `former`, or from where the user has moved it, or it opened one the
    user has removed, as when a new version is downloaded by hand. One that
    may be on a disk not mounted now is another copy's."""
    if opens_this(text, launcher):
        return True
    command, _folder = _opened_by(text)
    if not command or os.sep not in command[0]:
        return False
    if former and command[0] == former:
        return True
    if os.path.lexists(command[0]):
        return False
    mark = _file_mark(launcher)
    return bool(mark) and (_value(text, FILE_KEY) == mark or _was_removed(command[0]))


FSTAB = pathlib.Path("/etc/fstab")


def _was_removed(path: str) -> bool:
    """Whether a file that isn't there was removed, and isn't on a disk not
    mounted now: its folder is there, and in no mount point of `fstab` with
    nothing mounted, whose folder is there all the same, empty."""
    folder = os.path.realpath(os.path.dirname(path))
    if not os.path.isdir(folder):
        return False
    for line in (_read(FSTAB) or "").splitlines():
        fields = line.split()
        if len(fields) < 2 or line.lstrip().startswith("#") or not fields[1].startswith("/"):
            continue
        # A space in it is written `\040`.
        point = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), fields[1])
        if pathlib.Path(folder).is_relative_to(point) and not os.path.ismount(point):
            return False
    return True


def pointed(text: str, launcher: Launcher) -> str:
    """An entry the user has changed, opening this copy: only the path, and
    the rest as they have it."""
    command, _folder = _installed_command(text)
    start, end = _silux_in(list(command))
    old = command[start] if command else ""
    module = end - start > 1 or len(launcher.command) > 1
    lines, group = [], ""
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        if body.startswith("["):
            group = body.strip()
        elif group == "[Desktop Entry]":
            if body.startswith("Exec="):
                # The field codes (`%U`) as they are.
                raw = _split(re.sub(r"\\(.)", lambda m: "\\" if m.group(1) == "\\" else m.group(0),
                                    body[len("Exec="):]))
                # Where `command`, which leaves them out, has each word.
                at = [number for number, word in enumerate(raw) if not re.fullmatch(r"%[a-zA-Z]", word)]
                words = [*(_quoted(word) for word in raw[:at[start]]),
                         *(_quote(word) for word in launcher.command),
                         *(_quoted(word) for word in raw[at[end - 1] + 1:])]
                body = "Exec=" + " ".join(words).replace("\\", "\\\\")
            elif body.startswith("TryExec=") and body == f"TryExec={_string_value(old)}":
                body = f"TryExec={_string_value(launcher.command[0])}"
            elif body.startswith("Path=") and module:
                body = f"Path={launcher.working_dir}"
            elif body.startswith(FILE_KEY) and (mark := _file_mark(launcher)):
                body = f"{FILE_KEY}{mark}"
        lines.append(body + ending)
    return "".join(lines)


def _shown(text: str) -> str:
    """The entry without what hides it."""
    lines, group = [], ""
    for line in text.splitlines(keepends=True):
        if line.startswith("["):
            group = line.strip()
        if group == "[Desktop Entry]" and re.fullmatch(r"(?:Hidden|NoDisplay)\s*=\s*true\s*", line):
            continue
        lines.append(line)
    return "".join(lines)


# -- writing ------------------------------------------------------------------


def _replace_text(path: pathlib.Path, text: str, mode: int) -> None:
    """`path` with that text, whole or as it was: a full disk or a power cut
    never leaves half of it."""
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".silux-")
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(text.encode("utf-8", "surrogateescape"))
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except OSError:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _gui_application():
    """The running application, or one without a screen for the tools.

    The environment is only touched when there is none: in the window, what
    is set here is inherited by the copy it opens, which then had no window.
    """
    from PySide6.QtGui import QGuiApplication

    if (app := QGuiApplication.instance()) is not None:
        return app
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QGuiApplication([])


def render_png(size: int, target: pathlib.Path, svg: pathlib.Path = SVG) -> pathlib.Path:
    """The SVG as a square PNG of `size` pixels, with Qt's SVG plugin."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QImageReader

    app = _gui_application()  # noqa: F841
    reader = QImageReader(str(svg))
    reader.setScaledSize(QSize(size, size))
    image = reader.read()
    if image.isNull():
        raise DesktopError(f"no se pudo dibujar {svg}: {reader.errorString()}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(target), "PNG"):
        raise DesktopError(f"no se pudo escribir {target}")
    return target


def render_icons(app_id: str = APP_ID) -> list[pathlib.Path]:
    """Rasterize the SVG to the specification's sizes."""
    app = _gui_application()

    # Out with the old before writing: new files rather than rewritten ones.
    for old in icon_files(app_id):
        old.unlink()

    # One that is a link is the user's, and writing would go through it, over
    # the file it leads to.
    written = [render_png(size, icon_path(size, app_id)) for size in SIZES
               if not icon_path(size, app_id).is_symlink()]

    scalable = scalable_path(app_id)
    if not scalable.is_symlink():
        scalable.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SVG, scalable)
        written.append(scalable)
    del app
    return written


def _write_entry(target: pathlib.Path, launcher: Launcher) -> None:
    """The entry at `target`, opening this copy and seen. Written anew if it
    is as Silux wrote it; one the user has changed only gets the path. Never
    through a link: that would write over the user's file it leads to."""
    if target.is_symlink():
        raise DesktopError(_("settings.shortcut.link").format(path=target))
    target.parent.mkdir(parents=True, exist_ok=True)
    text = _read(target)
    if text is not None and not by_silux(text) and not _installed_command(text)[0]:
        # It opens nothing, so there is no path to change.
        _take_away(target)
        text = None
    if text is None or by_silux(text):
        _replace_text(target, written_text(launcher), 0o755)
        return
    new = text if opens_this(text, launcher) else pointed(text, launcher)
    new = _shown(new)
    if new != text:
        _replace_text(target, new, target.stat().st_mode & 0o777)


def _take_away(entry: pathlib.Path) -> None:
    """An entry the user turns off: to the trash if they have changed it."""
    if by_silux(_read(entry) or ""):
        entry.unlink()
        return
    from .uninstall import Trash

    Trash()(entry)


def write_desktop(launcher: Launcher) -> pathlib.Path:
    if not launcher.command:
        raise DesktopError("no se sabe dónde está el archivo de este AppImage")
    target = desktop_path(launcher.app_id)
    _write_entry(target, launcher)
    return target


def refresh_caches() -> None:
    """Tell the desktop there are new icons and a new entry.

    Every command is optional: without them the desktop finds out anyway,
    only later. But on Plasma «later» can mean «at the next login»:
    `plasmashell` keeps the icons it already drew in memory, and a changed
    file isn't enough. It listens for a D-Bus signal to reload them, the one
    Plasma sends when the icon theme changes.
    """
    # Make the theme's folder look changed to anyone comparing dates.
    if hicolor().is_dir():
        os.utime(hicolor())
    for command in (
        ["update-desktop-database", str(desktop_path().parent)],
        ["gtk-update-icon-cache", "-f", "-t", str(hicolor())],
        # Plasma's menu entries come from its cache, not from the folder.
        ["kbuildsycoca6"],
        ["dbus-send", "--session", "--type=signal", "/KIconLoader",
         "org.kde.KIconLoader.iconChanged", "int32:0"],
    ):
        if shutil.which(command[0]):
            try:
                subprocess.run(command, check=False, capture_output=True, timeout=30,
                               env=system_environment())
            except (OSError, subprocess.TimeoutExpired):
                pass


def _user_dir(variable: str, fallback: str) -> pathlib.Path:
    """One of the user's own folders, in whatever language it is.

    Read from `user-dirs.dirs`, as `xdg-user-dir` does, without launching
    anything: the interface asks this.
    """
    home = pathlib.Path.home()
    config = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    try:
        for line in (config / "user-dirs.dirs").read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{variable}="):
                value = line.split("=", 1)[1].strip().strip('"')
                return pathlib.Path(value.replace("$HOME", str(home)))
    except OSError:
        pass
    return home / fallback


def desktop_dir() -> pathlib.Path:
    """The user's desktop folder («Escritorio» in Spanish)."""
    return _user_dir("XDG_DESKTOP_DIR", "Desktop")


def shortcut_path(app_id: str = APP_ID) -> pathlib.Path:
    return desktop_dir() / f"{app_id}.desktop"


def _write_shortcut(launcher: Launcher) -> pathlib.Path:
    """The same entry, on the desktop. Executable, which Plasma and GNOME
    require to launch it; GNOME also wants it marked as trusted, and `gio`
    does that if present."""
    target = shortcut_path(launcher.app_id)
    _write_entry(target, launcher)
    if shutil.which("gio"):
        try:
            subprocess.run(["gio", "set", str(target), "metadata::trusted", "true"],
                           check=False, capture_output=True, timeout=10,
                           env=system_environment())
        except (OSError, subprocess.TimeoutExpired):
            pass
    return target


# -- the state ----------------------------------------------------------------

@dataclass(frozen=True)
class DesktopStatus:
    """How this copy of silux's menu entry stands.

    `state`: «unsupported» (it can't be installed: an AppImage that doesn't
    say where its file is), «missing», «current», «elsewhere» (opens another
    copy that exists), «broken» (opens something that no longer exists) or
    «outdated» (opens this one, but the entry, the icons or what an old
    version left aren't today's).
    """

    state: str
    launcher: Launcher
    # What the installed entry points at, to say so: the command, or the
    # folder if it is the repository's.
    target: str = ""
    on_desktop: bool = False
    # What the one on the desktop opens, when it isn't there now.
    lost: str = ""


def _installed_command(text: str) -> tuple[tuple[str, ...], str]:
    """The command and folder of an installed entry: its own, not those of
    the actions it may have further down (`[Desktop Action …]`)."""
    command, folder, group = (), "", ""
    for line in text.splitlines():
        if line.startswith("["):
            group = line.strip()
        elif group not in ("", "[Desktop Entry]"):
            continue
        elif line.startswith("Exec="):
            command = parse_exec(line[len("Exec="):])
        elif line.startswith("Path="):
            folder = line[len("Path="):]
    return command, folder


def _runs(command: tuple[str, ...], folder: str) -> bool:
    if not command:
        return False
    program = command[0]
    found = (os.path.isfile(program) and os.access(program, os.X_OK)) \
        if os.sep in program else shutil.which(program) is not None
    return found and (not folder or os.path.isdir(folder))


def _icons_up_to_date(app_id: str) -> bool:
    """One that is a link is as the user wants it."""
    try:
        if not scalable_path(app_id).is_symlink() \
                and scalable_path(app_id).read_bytes() != SVG.read_bytes():
            return False
    except OSError:
        return False
    return all(path.is_symlink() or path.is_file()
               for path in (icon_path(size, app_id) for size in SIZES))


def status(launcher: Optional[Launcher] = None) -> DesktopStatus:
    """What is installed compared with what would be installed now.

    The content is compared (the whole entry and the SVG), not a version
    number someone would have to remember to bump.
    """
    launcher = launcher or current_launcher()
    on_the_desktop = on_desktop(launcher.app_id)
    if not launcher.command:
        return DesktopStatus("unsupported", launcher, on_desktop=on_the_desktop)
    lost = _not_found(shortcut_path(launcher.app_id), launcher) if on_the_desktop else ""
    text = _read(desktop_path(launcher.app_id))
    if text is None or not in_menu(launcher.app_id):
        return DesktopStatus("missing", launcher, on_desktop=on_the_desktop, lost=lost)
    command, folder = _opened_by(text)
    target = _shown_path(command, folder)
    if not opens_this(text, launcher):
        state = "elsewhere" if _runs(command, folder) else "broken"
        return DesktopStatus(state, launcher, target, on_the_desktop, lost)
    # A link, and one that opens another copy, aren't old ones of this.
    entry, shortcut = desktop_path(launcher.app_id), shortcut_path(launcher.app_id)
    up_to_date = (not _is_old(entry, launcher) and _icons_up_to_date(launcher.app_id)
                  and not legacy_files(launcher)
                  and not (on_the_desktop and _is_old(shortcut, launcher)))
    return DesktopStatus("current" if up_to_date else "outdated", launcher, target, on_the_desktop, lost)


def _shown_path(command: tuple[str, ...], folder: str) -> str:
    return (folder or (command[0] if command else "")).encode("utf-8", "replace").decode("utf-8")


def _not_found(path: pathlib.Path, launcher: Launcher) -> str:
    """What the entry opens, when it isn't there now; empty if it is."""
    text = _read(path)
    if text is None or opens_this(text, launcher):
        return ""
    command, folder = _opened_by(text)
    return "" if _runs(command, folder) else _shown_path(command, folder)


def _is_old(path: pathlib.Path, launcher: Launcher) -> bool:
    """Whether the entry opens this copy as another version wrote it. One the
    user has changed is as they want it."""
    text = _read(path)
    if text is None or path.is_symlink() or not by_silux(text) or not opens_this(text, launcher):
        return False
    return _without_marks(text) != entry_text(launcher)


def _without_marks(text: str) -> str:
    return "".join(line for line in text.splitlines(keepends=True)
                   if not line.startswith((FILE_KEY, PRINT_KEY)))


# -- installing and removing -------------------------------------------------


def _is_anothers(path: pathlib.Path, launcher: Launcher, former: str = "") -> bool:
    """Whether what is at `path` isn't this copy's to change without being
    asked for it: a link the user made, or an entry of another copy."""
    if path.is_symlink():
        return True
    text = _read(path)
    return text is not None and not _follows(text, launcher, former)


def refuse_links(asked: tuple[str, ...], app_id: str = APP_ID) -> None:
    """Says no, before anything is done, when a shortcut to change is a link
    the user made."""
    for path, name in ((desktop_path(app_id), "menu"), (shortcut_path(app_id), "desktop")):
        if name in asked and path.is_symlink():
            raise DesktopError(_("settings.shortcut.link").format(path=path))


def set_shortcuts(menu: bool, on_desktop: bool,
                  launcher: Optional[Launcher] = None,
                  asked: tuple[str, ...] = ("menu", "desktop"), former: str = "") -> None:
    """Each shortcut on its own: the menu entry and the one on the desktop.

    `asked`: which of the two the user has just turned on or off. The other
    only follows this copy, which may have been moved, from `former`: opening
    another copy, or being a link, it stays as it is. What the user changed
    in either stays (`_write_entry`). The icons stay while either needs them.
    What an older version left is removed whenever something is written.
    """
    launcher = launcher or current_launcher()
    if (menu or on_desktop) and not launcher.command:
        raise DesktopError("no se sabe dónde está el archivo de este AppImage")
    app_id = launcher.app_id
    entry, shortcut = desktop_path(app_id), shortcut_path(app_id)
    refuse_links(asked, app_id)
    _remove_legacy(launcher)
    # Only a visible one is removed: a file the user hid is theirs, and
    # removing it could uncover a system entry it was hiding.
    write_menu = menu and ("menu" in asked or not _is_anothers(entry, launcher, former))
    if not menu and "menu" in asked and in_menu(app_id):
        _take_away(entry)
    write_shortcut = on_desktop and ("desktop" in asked or not _is_anothers(shortcut, launcher, former))
    if not on_desktop and "desktop" in asked and on_the_desktop(app_id):
        _take_away(shortcut)
    if write_menu or write_shortcut:
        render_icons(app_id)
    elif not os.path.lexists(entry) and not os.path.lexists(shortcut):
        for icon in icon_files(app_id):
            icon.unlink()
    if write_menu:
        write_desktop(launcher)
        # Moved to another submenu it is excluded from one too, and that is
        # how the user has it.
        if "menu" in asked and _kde_excluded(app_id):
            _drop_kde_exclusion(app_id)
    if write_shortcut:
        _write_shortcut(launcher)
    refresh_caches()


def uninstall(launcher: Optional[Launcher] = None) -> int:
    """Remove this copy's entry, icons and desktop shortcut, as `remove_own`;
    return how many files were removed."""
    own = own_shortcuts(launcher)
    remove_own(own=own)
    return len(own)


@dataclass(frozen=True)
class Shortcuts:
    """What `remove_own` would find: whether there is something to remove,
    and what the shortcut that opens another copy opens, if there is one."""

    own: bool
    other: str = ""


def _what_it_runs(text: str) -> tuple[tuple[str, ...], str]:
    """An entry's command and folder: past an `env` and its variables, which
    people add by hand, and from the PATH if the program is named alone."""
    command, folder = _installed_command(text)
    words = list(command)
    if words and os.path.basename(words[0]) == "env":
        del words[0]
        while words and (words[0].startswith("-") or "=" in words[0]):
            del words[0]
    if words and os.sep not in words[0]:
        words[0] = shutil.which(words[0]) or words[0]
    return tuple(words), folder


def _opens_this(command: tuple[str, ...], folder: str, launcher: Launcher) -> bool:
    """Whether that is this copy. The same file by another path (/home, a
    link to /var/home) is this one."""
    if not command or not launcher.command:
        return False
    if (command, folder) == (launcher.command, launcher.working_dir):
        return True
    # Run by an interpreter, what comes after it says which.
    if launcher.command[1:] and (command[1:], folder) != (launcher.command[1:], launcher.working_dir):
        return False
    try:
        return os.path.samefile(command[0], launcher.command[0])
    except OSError:
        return False


@dataclass(frozen=True)
class _Found:
    """The shortcuts with Silux's names, by whose they are."""

    # The files that go with this copy, and which each one is: the entries
    # that open it, their icons, and what the project's former name left.
    own: dict[pathlib.Path, Optional[tuple[int, ...]]]
    # What those of another copy open.
    others: list[str]
    # Those that stay without opening another copy that is there: hidden by
    # the user, a link they made, one that opens it their own way, or to a
    # file that isn't there, which may be on a disk not mounted now.
    left: list[pathlib.Path]


def identity(path: pathlib.Path) -> Optional[tuple[int, ...]]:
    """Which file it is, and as it is now. None if it isn't a file: a link,
    a folder or nothing."""
    try:
        info = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _is_a_silux(command: tuple[str, ...], folder: str) -> bool:
    """Whether what an entry runs is a Silux, and not some other program that
    runs one: `gamemoderun`, a script of the user's."""
    return _runs(command, folder) and (
        "silux" in os.path.basename(command[0]).lower() or MODULE in command)


def _find(launcher: Launcher) -> _Found:
    """The icons stay while any shortcut that may need them does."""
    app_id = launcher.app_id
    own: dict[pathlib.Path, Optional[tuple[int, ...]]] = {}
    others: list[str] = []
    left: list[pathlib.Path] = []
    former = desktop_path(LEGACY_ID)
    seen, text = identity(former), _read(former)
    if text is not None and LEGACY_MODULE in text:
        if seen is not None:
            own[former] = seen
            own.update((icon, identity(icon)) for icon in icon_files(LEGACY_ID))
        else:
            left.append(former)
    for path in (desktop_path(app_id), shortcut_path(app_id)):
        seen, text = identity(path), _read(path)
        if text is None:
            if path.is_symlink():
                left.append(path)
            continue
        command, folder = _what_it_runs(text)
        if _hidden(text) or seen is None:
            left.append(path)
        elif _opens_this(command, folder, launcher):
            own[path] = seen
        elif _is_a_silux(command, folder):
            others.append(folder or command[0])
        else:
            left.append(path)
    icons = icon_files(app_id)
    if left:
        left += icons
    elif not others:
        own.update((icon, identity(icon)) for icon in icons)
    # A link, or one of a size Silux doesn't write.
    if hicolor().is_dir():
        left += sorted(path for path in hicolor().glob(f"*/apps/{app_id}.*") if path not in icons)
    return _Found(own, others, left)


def shortcuts(launcher: Optional[Launcher] = None) -> Shortcuts:
    found = _find(launcher or current_launcher())
    return Shortcuts(bool(found.own), found.others[0] if found.others else "")


def left_shortcuts(launcher: Optional[Launcher] = None) -> list[pathlib.Path]:
    """Those `remove_own` leaves because they may be the user's."""
    return _find(launcher or current_launcher()).left


def other_copy(launcher: Optional[Launcher] = None) -> str:
    """Where another Silux is, or nothing: the one another shortcut opens, a
    package's, or an AppImage in ~/AppImages or beside this one. The disk
    isn't searched: one kept elsewhere without a shortcut isn't known."""
    launcher = launcher or current_launcher()
    if other := shortcuts(launcher).other:
        return other
    mine = launcher.command[0] if launcher.command else ""
    # A package installs two programs, `silux` and `silux-gui`: from one of
    # them, the other isn't another copy. Nor is the environment's this code
    # runs in.
    package = shutil.which("silux") if launcher.mode != "package" else None
    if package and launcher.mode == "development" and pathlib.Path(package).is_relative_to(sys.prefix):
        package = None
    found = [package] if package else []
    folders = [appimages_dir()] + ([pathlib.Path(mine).parent] if launcher.mode == "appimage" and mine else [])
    for folder in folders:
        try:
            found += sorted(str(path) for path in folder.iterdir()
                            if re.fullmatch(r"silux.*\.appimage", path.name, re.IGNORECASE)
                            and path.is_file() and os.access(path, os.X_OK))
        except OSError:
            continue
    for path in found:
        try:
            if not (mine and os.path.samefile(path, mine)):
                return path
        except OSError:
            continue
    return ""


def own_shortcuts(launcher: Optional[Launcher] = None) -> dict[pathlib.Path, Optional[tuple[int, ...]]]:
    """What `remove_own` removes, and which file each one is. The entries
    first."""
    own = _find(launcher or current_launcher()).own
    return dict(sorted(own.items(), key=lambda item: item[0].suffix != ".desktop"))


def remove_own(launcher: Optional[Launcher] = None,
               trash: Optional[Callable[[pathlib.Path], None]] = None,
               own: Optional[dict[pathlib.Path, Optional[tuple[int, ...]]]] = None) -> None:
    """Removes the shortcuts that open this copy, or `own`, found before.
    Another's stay, and so do those that may be the user's. The entries go to
    the trash, since the user may have changed them, and only if all of them
    could, the icons, which Silux draws, are deleted."""
    from .uninstall import Trash

    trash = trash or Trash()
    failed: Optional[OSError] = None
    for path, seen in (own_shortcuts(launcher) if own is None else own).items():
        entry = path.suffix == ".desktop"
        if failed is not None and not entry:
            break
        try:
            if seen is None or identity(path) != seen:
                raise FileExistsError(f"{path} has changed")
            trash(path) if entry else path.unlink()
        except OSError as error:
            failed = failed or error
    refresh_caches()
    if failed is not None:
        raise failed


def install(launcher: Optional[Launcher] = None,
            on_desktop: Optional[bool] = None) -> tuple[list[pathlib.Path], pathlib.Path]:
    """Install the icons and the entry; return both.

    Reinstalling leaves the same as a clean install: it first removes what an
    old version left. `on_desktop` adds or removes the desktop shortcut; None
    leaves it as it is, updated if it exists.
    """
    launcher = launcher or current_launcher()
    asked = ("menu",) if on_desktop is None else ("menu", "desktop")
    if on_desktop is None:
        on_desktop = shortcut_path(launcher.app_id).is_file()
    set_shortcuts(True, on_desktop, launcher, asked)
    return icon_files(launcher.app_id), desktop_path(launcher.app_id)


# -- on start -----------------------------------------------------------------

def stale_shortcuts(launcher: Optional[Launcher] = None) -> tuple[bool, bool]:
    """Which shortcuts of this AppImage to rewrite on start: (menu, desktop).

    One that opened this very file where it was before the user moved it, or
    one the user has removed since, or that opens this one but is as an older
    version wrote it. Not one the user deleted or hid, and not one that opens
    another copy that is there or that may be on a disk not mounted now. Only
    `$APPIMAGE` is looked at: the disk is never searched.
    """
    launcher = launcher or current_launcher()
    if launcher.mode != "appimage" or not launcher.command:
        return False, False

    def stale(path: pathlib.Path) -> bool:
        text = _read(path)
        # A link is the user's: nothing is written through it.
        if text is None or path.is_symlink():
            return False
        if opens_this(text, launcher):
            return _is_old(path, launcher) or not _icons_up_to_date(launcher.app_id)
        return _follows(text, launcher)

    app_id = launcher.app_id
    return (in_menu(app_id) and stale(desktop_path(app_id)),
            on_desktop(app_id) and stale(shortcut_path(app_id)))


def repoint(launcher: Optional[Launcher] = None) -> bool:
    """Rewrites what `stale_shortcuts` says, and only that, without asking:
    it is what the user would want. Returns whether anything was written."""
    launcher = launcher or current_launcher()
    menu, escritorio = stale_shortcuts(launcher)
    if not (menu or escritorio):
        return False
    _remove_legacy(launcher)
    if not _icons_up_to_date(launcher.app_id):
        render_icons(launcher.app_id)
    if menu:
        write_desktop(launcher)
    if escritorio:
        _write_shortcut(launcher)
    refresh_marks(launcher)
    refresh_caches()
    return True


def refresh_marks(launcher: Optional[Launcher] = None) -> None:
    """Which file this copy is, in the entries of Silux's that open it: an
    update puts another in its place. Nothing the desktop shows changes, so
    it isn't told."""
    launcher = launcher or current_launcher()
    if launcher.mode != "appimage" or not launcher.command:
        return
    for path in (desktop_path(launcher.app_id), shortcut_path(launcher.app_id)):
        text = _read(path)
        if (text is not None and not path.is_symlink() and by_silux(text) and opens_this(text, launcher)
                and text != written_text(launcher) and not _is_old(path, launcher)):
            _replace_text(path, written_text(launcher), path.stat().st_mode & 0o777)


# -- what the user deleted or hid ---------------------------------------------

def _hidden(texto: str) -> bool:
    """`Hidden=true` (deleted, says the specification) or `NoDisplay=true`
    (kept out of the menus), in the entry's own group."""
    grupo = ""
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea.startswith("["):
            grupo = linea
        elif grupo == "[Desktop Entry]" and "=" in linea:
            clave, valor = (parte.strip() for parte in linea.split("=", 1))
            if clave in ("Hidden", "NoDisplay") and valor == "true":
                return True
    return False


def kde_menu_file() -> pathlib.Path:
    """Where Plasma's menu editor keeps its changes. Deleting an entry there
    leaves the file and adds an `<Exclude>` with its name."""
    config = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config")
    return config / "menus" / "applications-kmenuedit.menu"


_EXCLUDE = re.compile(r"(?P<pre>[ \t]*)<Exclude>(?P<body>.*?)</Exclude>(?P<post>\n?)", re.S)


def _kde_excluded(app_id: str) -> bool:
    texto = _read(kde_menu_file())
    if not texto:
        return False
    nombre = f"<Filename>{app_id}.desktop</Filename>"
    fuera = any(nombre in m.group("body") for m in _EXCLUDE.finditer(texto))
    # Moved to another submenu is an Exclude in one and an Include in another.
    dentro = any(nombre in bloque for bloque in re.findall(r"<Include>.*?</Include>", texto, re.S))
    return fuera and not dentro


def _drop_kde_exclusion(app_id: str) -> None:
    """Turning the menu shortcut on again undoes a delete from Plasma's menu
    editor; otherwise the switch would say «in the menu» and it would not be."""
    # The file itself: replacing a link to it would take the user's link away.
    ruta = pathlib.Path(os.path.realpath(kde_menu_file()))
    texto = _read(ruta)
    nombre = f"<Filename>{app_id}.desktop</Filename>"
    if not texto or nombre not in texto:
        return

    def limpiar(m: re.Match) -> str:
        cuerpo = re.sub(r"\s*" + re.escape(nombre), "", m.group("body"))
        if cuerpo == m.group("body"):
            return m.group(0)
        return "" if not cuerpo.strip() else f"{m.group('pre')}<Exclude>{cuerpo}</Exclude>{m.group('post')}"

    nuevo = _EXCLUDE.sub(limpiar, texto)
    if nuevo == texto:
        return
    _replace_text(ruta, nuevo, ruta.stat().st_mode & 0o777)


def in_menu(app_id: str = APP_ID) -> bool:
    """Whether the menu shows this entry: the file is there, not hidden and
    not deleted from Plasma's menu editor. Deleted by hand it is simply not
    there: no notice, no error."""
    texto = _read(desktop_path(app_id))
    return texto is not None and not _hidden(texto) and not _kde_excluded(app_id)


def on_desktop(app_id: str = APP_ID) -> bool:
    texto = _read(shortcut_path(app_id))
    return texto is not None and not _hidden(texto)


# Where a parameter has its name.
on_the_desktop = on_desktop


# -- where the AppImage lives -------------------------------------------------

def appimages_dir() -> pathlib.Path:
    """~/AppImages: where a shortcut can point without breaking, because
    nobody empties it the way Downloads or a temporary folder get emptied."""
    return pathlib.Path.home() / "AppImages"


def _is_in(path, folder: pathlib.Path) -> bool:
    """Whether the file is in the folder, as a link or not: the folder is
    resolved, the file itself is not followed."""
    return pathlib.Path(os.path.abspath(path)).parent.resolve() == folder.resolve()


def in_appimages(path) -> bool:
    return _is_in(path, appimages_dir())


def gets_emptied(path) -> bool:
    """Whether the file is where files don't last: Downloads, or a folder the
    system empties by itself. A folder the user picked for their programs
    isn't one, whatever it is.

    With Downloads turned off, `user-dirs.dirs` gives the home folder itself:
    then there is none. A home inside a temporary folder (a live session, a
    test) doesn't make everything in it temporary.
    """
    file = pathlib.Path(os.path.abspath(path)).parent.resolve()
    home = pathlib.Path.home().resolve()
    downloads = _user_dir("XDG_DOWNLOAD_DIR", "Downloads").resolve()
    if downloads != home and file.is_relative_to(downloads):
        return True
    temporary = [pathlib.Path(folder).resolve() for folder in
                 ("/tmp", "/var/tmp", os.environ.get("TMPDIR"), os.environ.get("XDG_RUNTIME_DIR")) if folder]
    return any(file.is_relative_to(folder) and not home.is_relative_to(folder) for folder in temporary)


def points_here(launcher: Optional[Launcher] = None) -> bool:
    """Whether a shortcut the user sees opens this copy."""
    launcher = launcher or current_launcher()
    app_id = launcher.app_id
    for visible, ruta in ((in_menu(app_id), desktop_path(app_id)),
                          (on_desktop(app_id), shortcut_path(app_id))):
        texto = _read(ruta) if visible else None
        if texto is not None and opens_this(texto, launcher):
            return True
    return False


@dataclass(frozen=True)
class Moved:
    """Where the AppImage is now, and whether the old one is still there
    (it could not be moved, only copied)."""

    path: pathlib.Path
    copied: bool


def _free_name(carpeta: pathlib.Path, nombre: str) -> pathlib.Path:
    """The name, or the name with -2, -3… if one with it is already there."""
    destino = carpeta / nombre
    raiz, extension = os.path.splitext(nombre)
    n = 2
    # A broken link takes the name too: not seen, moving went round for ever.
    while os.path.lexists(destino):
        destino = carpeta / f"{raiz}-{n}{extension}"
        n += 1
    return destino


def destination(path, folder: pathlib.Path) -> pathlib.Path:
    """Where `move_appimage` would leave the file; `path` itself if it is in
    that folder already. Nothing is created."""
    if _is_in(path, folder):
        return pathlib.Path(path)
    return _free_name(folder, pathlib.Path(path).name)


def move_appimage(path, folder: pathlib.Path) -> Moved:
    """Moves the AppImage into `folder`, made if it is not there, without
    overwriting anything.

    A hard link and then removing the old name: the link fails if the name is
    taken, so another file can never be overwritten, and it is a move when
    both are on the same file system. Across file systems or without
    permission to remove the old one, it is copied, and the old one stays. So
    does one opened through a link: the link is the user's.
    """
    source = pathlib.Path(path)
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    while not source.is_symlink():
        target = _free_name(folder, source.name)
        try:
            os.link(source, target)
        except FileExistsError:
            continue
        except OSError:
            break
        try:
            # Only the name of the very file that has the new one now.
            if not os.path.samestat(source.lstat(), target.lstat()):
                return Moved(target, copied=True)
            source.unlink()
        except OSError:
            return Moved(target, copied=True)
        return Moved(target, copied=False)
    # Whole or not at all: under a name of its own until it is, so that a
    # power cut or a full disk never leaves half an AppImage with its name.
    descriptor, name = tempfile.mkstemp(prefix=".silux-", suffix=".part", dir=folder)
    part = pathlib.Path(name)
    try:
        with open(source, "rb") as original, os.fdopen(descriptor, "wb") as copy:
            shutil.copyfileobj(original, copy, 1 << 20)
        part.chmod(0o755)
        while True:
            target = _free_name(folder, source.name)
            try:
                os.link(part, target)
            except FileExistsError:
                continue
            except OSError:
                # A file system without hard links (FAT, exFAT): the name is
                # taken first, so that what is replaced is only ours.
                try:
                    open(target, "xb").close()
                except FileExistsError:
                    continue
                try:
                    part.replace(target)
                except OSError:
                    # The empty one just made.
                    if target.lstat().st_size == 0:
                        target.unlink()
                    raise
            return Moved(target, copied=True)
    finally:
        part.unlink(missing_ok=True)


# What the AppImage's AppRun adds to the environment, pointing inside its
# mount. Opening the moved copy without them: it sets its own.
_DEL_MONTAJE = ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "QT_PLUGIN_PATH",
                "QT_QPA_PLATFORM_PLUGIN_PATH")
_DEL_RUNTIME = ("APPIMAGE", "APPDIR", "ARGV0", "OWD")


def relaunch_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """The environment to open another AppImage from this one: what this
    mount added, taken out again; the rest, as the user had it."""
    montaje = environ.get("APPDIR") or ""
    entorno = {k: v for k, v in environ.items() if k not in _DEL_RUNTIME}
    for variable in _DEL_MONTAJE:
        if variable not in entorno or not montaje:
            continue
        quedan = [parte for parte in entorno[variable].split(os.pathsep)
                  if parte and not parte.startswith(montaje)]
        if quedan:
            entorno[variable] = os.pathsep.join(quedan)
        else:
            del entorno[variable]
    return entorno
