#!/usr/bin/env python3
"""Installs the privileged helper with its own polkit action.

Without it, Silux launches the helper with `pkexec python3 -c …`, which
falls into polkit's generic action, whose window shows the command and not
what's read. With its own action the window says it in our words. The
password is still asked when permissions are given (`auth_admin_keep`).

There's a security reason to copy the helper rather than point to where it
is: `pkexec` ties the authorization to the path of the program it runs and
**doesn't look at the arguments**. With the helper in the user's folder, a
permanent rule would give root without a password to any process running
as that user that could rewrite the file before silux launches it. Copied
to a place only root can write, that door doesn't exist.

For the same reason it's installed as an executable with a shebang and not
as an argument to `python3`: if the action pointed at the interpreter, the
authorization would hold for any Python script on the machine.

    sudo python3 -m silux.privileged.instalar
    sudo python3 -m silux.privileged.instalar --uninstall

The interface calls it on its own from the permissions notice; by hand it's
only needed to install it on a machine without a graphical environment.

It lives in the package and not in `tools/` because the end user runs it,
not whoever develops: `tools/` isn't in the AppImage, where the
interface's button had no installer to launch. For the same reason it
imports nothing from `silux`: it's copied as a loose file outside the mount
point, where the rest of the package isn't.
"""

from __future__ import annotations

import argparse
import errno
import os
import pathlib
import stat
import sys
import tempfile
from typing import NoReturn, Optional

SOURCE =pathlib.Path(__file__).resolve().parent / "helper.py"

TARGET = pathlib.Path("/usr/local/libexec/silux/silux-helper")
POLICY = pathlib.Path("/usr/share/polkit-1/actions/org.silux.helper.policy")

ACTION = "org.silux.helper"

# Why the installer stops, as its exit code. The interface says each in the
# user's language and never shows what the installer wrote, which is for
# whoever runs it by hand and only in Spanish. 1 is an uncaught error, 2
# argparse's, and 126 and 127 pkexec's.
EXIT_READ_ONLY = 3
EXIT_NOT_WRITABLE = 4
EXIT_UNSAFE_FOLDER = 5
EXIT_NO_PYTHON = 6
EXIT_NO_HELPER = 7
EXIT_NOT_ROOT = 8
# Anything else, once what had been written is undone.
EXIT_FAILED = 9


def _refuse(code: int, message: str) -> NoReturn:
    """Stop with `code`, saying why to whoever runs it by hand."""
    print(message, file=sys.stderr)
    raise SystemExit(code)

# What the password window says with the rule in place, in each interface
# language: everything the permission opens, no more, no less. Copied here
# rather than read from `db/lang` because root writes the rule, and root
# can't read inside the user's AppImage. `tests/test_privileged.py` compares
# it with the `perm.polkit.message` key of `es.json` and `en.json`.
MESSAGES = {
    "es": ("Silux necesita permiso para leer datos del hardware reservados al "
           "administrador: memoria, discos, voltaje, consumo y uso de la "
           "gráfica. Solo lee, no cambia nada."),
    "en": ("Silux needs permission to read hardware data reserved to the "
           "administrator: memory, disks, voltage, power and graphics usage. "
           "It only reads; it changes nothing."),
}

# `auth_admin_keep` and not `yes`: the password is asked when permissions
# are given (polkit remembers it a few minutes, for that process only),
# instead of leaving the door open to any process of the session. What
# installing gains is the window saying what's read, not dropping the
# password (docs/privilegios.md).
#
# `allow_inactive` set to `no` because a session that isn't in front of the
# machine has no business reading its sensors: that includes SSH sessions.
TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC
 "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1.0/policyconfig.dtd">
<policyconfig>
  <vendor>silux</vendor>
  <vendor_url>https://github.com/rcv11x/silux</vendor_url>

  <action id="{action}">
    <description>Leer la identificación y los sensores del hardware</description>
    <description xml:lang="en">Read hardware identification and sensors</description>
    <message>{message_es}</message>
    <message xml:lang="en">{message_en}</message>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">{target}</annotate>
    <annotate key="org.freedesktop.policykit.exec.allow_gui">true</annotate>
  </action>
</policyconfig>
"""


def policy() -> str:
    """The rule as it's written, to install it and to compare it.

    The client compares it with the installed one: changing the window's
    text must also reach whoever already had it in place.
    """
    return TEMPLATE.format(action=ACTION, target=TARGET,
                           message_es=MESSAGES["es"], message_en=MESSAGES["en"])


def installed() -> bool:
    """Whether the helper and its action are in place and usable."""
    return TARGET.is_file() and os.access(TARGET, os.X_OK) and POLICY.is_file()


# The system Pythons the shebang may name, in order.
INTERPRETERS = ("/usr/bin/python3", "/bin/python3", "/usr/local/bin/python3")
# How root runs it: `-I` (no PYTHONPATH, PYTHONSTARTUP or user
# site-packages) and `-S` (no `site`, whose .pth files in the system's
# site-packages run code at start). Joined in one word: the kernel hands
# everything after the interpreter to it as a single argument, and Python
# refuses "-I -S" before the helper runs. The client replaces a helper
# installed with other flags.
SHEBANG_FLAGS = "-IS"


def _interpreter() -> str:
    """A system Python for the shebang, that only root can change.

    An AppImage's won't do: its mount point is `nosuid` and belongs to the
    user, so pkexec refuses to run anything from there and root can't even
    read it. And whoever can change the interpreter changes what root runs:
    the file, every link on the way to it and their folders must be root's,
    as the helper's own folder (`/usr/local/bin` of the `staff` group, on an
    older Debian, doesn't pass).
    """
    for path in INTERPRETERS:
        if os.path.exists(path) and _only_root_changes(path):
            return path
    _refuse(EXIT_NO_PYTHON, "Ningún Python del sistema es solo de root: no instalo el ayudante.")


def _only_root_changes(program: str) -> bool:
    """Whether nobody but root can change this program, following its links."""
    path = program
    for _hop in range(16):
        folder = os.path.realpath(os.path.dirname(path))
        if not _root_only(folder, directory=True) or _unsafe_parent(folder) is not None:
            return False
        info = os.lstat(path)
        if not stat.S_ISLNK(info.st_mode):
            return _root_only(path, directory=False)
        path = os.path.join(os.path.dirname(path), os.readlink(path))
    return False


def _root_only(path: str, directory: bool) -> bool:
    """Root's, not writable by its group or others, and of the right kind."""
    info = os.lstat(path)
    kind = stat.S_ISDIR(info.st_mode) if directory else (
        stat.S_ISREG(info.st_mode) and info.st_mode & 0o111)
    return bool(kind) and info.st_uid in (OWNER, 0) and not info.st_mode & 0o022


def _unsafe_parent(folder: str) -> pathlib.Path | None:
    """The first folder above this one that someone other than root can
    change, or None. Writable by everyone only with the sticky bit, like
    /tmp: then nobody can rename or delete what belongs to someone else."""
    for part in pathlib.Path(os.path.realpath(folder)).parents:
        info = os.stat(part)
        abierta = info.st_mode & 0o002 and not info.st_mode & stat.S_ISVTX
        if info.st_uid not in (OWNER, 0) or abierta:
            return part
    return None


# Who has to own what the installer writes into. A constant so the tests,
# which cannot be root, can say «me».
OWNER = 0


def _check_folders(folder: pathlib.Path) -> None:
    """Root's and nobody else's, all the way up.

    Whoever can write a folder can swap what is inside it, file and checks
    included. The folder of its own must be a real folder owned by root and
    writable only by root; the ones above are followed to where they really
    are (on Silverblue /usr/local is a link to /var/usrlocal) and must be
    root's and not writable by everyone. A group may write them: on older
    Debian /usr/local belongs to `staff`, which the distribution counts as
    root.
    """
    info = os.lstat(folder)
    if not stat.S_ISDIR(info.st_mode):
        _refuse(EXIT_UNSAFE_FOLDER, f"{folder} no es una carpeta: no instalo nada ahí.")
    if info.st_uid != OWNER or info.st_mode & 0o022:
        _refuse(EXIT_UNSAFE_FOLDER,
                f"{folder} la puede cambiar alguien que no es root: no instalo nada ahí.")
    if (part := _unsafe_parent(str(folder))) is not None:
        _refuse(EXIT_UNSAFE_FOLDER,
                f"{part} la puede cambiar alguien que no es root: no instalo nada ahí.")


# -- whether it can be written at all -------------------------------------------

def _nearest_folder(path: pathlib.Path) -> pathlib.Path:
    """The nearest folder on the way to `path` that exists, its links
    followed: where whatever is made for `path` would be written."""
    for candidate in (path, *path.parents):
        if candidate.is_dir():
            return pathlib.Path(os.path.realpath(candidate))
    return pathlib.Path("/")


def _access_errno(folder: pathlib.Path) -> int:
    """What `access(folder, W_OK)` answers: 0, or its errno. Python's
    `os.access` says only yes or no, and which «no» it is tells a read-only
    system from a folder of someone else's. It only asks; nothing is
    written."""
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    if libc.access(os.fsencode(folder), os.W_OK) == 0:
        return 0
    return ctypes.get_errno()


def read_only(folder: pathlib.Path) -> bool:
    """Whether nobody, root included, can write in `folder`.

    Two ways, and both are needed (Linux 6.16):
    - a read-only mount, ostree's /usr or composefs: `statvfs` says so, but a
      user who isn't root asking `access` gets EACCES, since `do_faccessat`
      (`fs/open.c`) looks at permissions before the mount;
    - a read-only btrfs subvolume on a mount that isn't, SteamOS's root:
      `statvfs` says it can be written, and `access` answers EROFS to any
      user, since `btrfs_permission` (`fs/btrfs/inode.c`) checks the
      subvolume before the permissions.
    """
    if os.statvfs(folder).f_flag & os.ST_RDONLY:
        return True
    return _access_errno(folder) == errno.EROFS


def read_only_destination() -> Optional[pathlib.Path]:
    """The first folder the helper or its rule would be written in that is
    read-only, or None: then the helper can't be installed on this system,
    and permissions are given each time."""
    for destination in (TARGET.parent, POLICY.parent):
        folder = _nearest_folder(destination)
        if read_only(folder):
            return folder
    return None


def _check_writable() -> None:
    """Both destinations can be written, before anything is: on Silverblue
    /usr/local leads to /var, which can, and the rule's folder can't, and
    the helper was left without its rule."""
    for destination in (TARGET.parent, POLICY.parent):
        folder = _nearest_folder(destination)
        if read_only(folder):
            _refuse(EXIT_READ_ONLY, f"{folder} es de solo lectura: el ayudante no se puede "
                                    "instalar en este sistema.")
        if _access_errno(folder) != 0:
            _refuse(EXIT_NOT_WRITABLE, f"{folder} no se puede escribir: no instalo nada.")


# -- writing ------------------------------------------------------------------------

def _make_folders(folder: pathlib.Path) -> list[pathlib.Path]:
    """Make `folder` and those missing above it, root's and 0755 whatever the
    umask pkexec passed on (with 0750, a user couldn't see the helper is
    there); the ones made, from the top, to undo them. Failing half way, it
    undoes them itself."""
    missing = [part for part in (folder, *folder.parents) if not part.is_dir()]
    made: list[pathlib.Path] = []
    try:
        for part in reversed(missing):
            part.mkdir(mode=0o755)
            made.append(part)
            os.chmod(part, 0o755)
    except BaseException:
        _remove_folders(made)
        raise
    return made


def _remove_folders(made: list[pathlib.Path]) -> None:
    for folder in reversed(made):
        try:
            folder.rmdir()
        except OSError:
            pass


def _temporary(target: pathlib.Path, text: str, mode: int) -> str:
    """A new file beside `target` with `text`, owned and moded before it has
    its name: `mkstemp` opens it with O_EXCL and O_NOFOLLOW."""
    fd, temp_path = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchown(handle.fileno(), OWNER, OWNER)
            os.fchmod(handle.fileno(), mode)
    except BaseException:
        _unlink(temp_path)
        raise
    return temp_path


def _unlink(path) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _write_both(helper: str, rule: str) -> None:
    """The helper and its rule, both or neither, and never through a link.

    Each is written whole as a temporary beside its place, and only with the
    two ready are they renamed over what was there: a rename replaces a link,
    it doesn't follow it. If the rule doesn't reach its place, the helper is
    put back as it was: the old one, kept by a second name in its own folder
    while this runs, or none.
    """
    helper_temp = _temporary(TARGET, helper, 0o755)
    try:
        rule_temp = _temporary(POLICY, rule, 0o644)
    except BaseException:
        _unlink(helper_temp)
        raise
    old = None
    try:
        if os.path.lexists(TARGET):
            # `link` makes the name new or fails: it never writes over one.
            old = str(TARGET.parent / f".{TARGET.name}.old.{os.urandom(8).hex()}")
            os.link(TARGET, old, follow_symlinks=False)
        os.replace(helper_temp, TARGET)
    except BaseException:
        for path in (helper_temp, rule_temp, old):
            if path:
                _unlink(path)
        raise
    try:
        os.replace(rule_temp, POLICY)
    except BaseException:
        _unlink(rule_temp)
        if old:
            os.replace(old, TARGET)
        else:
            _unlink(TARGET)
        raise
    if old:
        _unlink(old)


def from_package() -> str:
    """The helper that comes alongside, for when this is run by hand."""
    if not SOURCE.is_file():
        _refuse(EXIT_NO_HELPER, f"No encuentro el ayudante en {SOURCE}")
    return SOURCE.read_text(encoding="utf-8")


def install(body: str) -> None:
    """Put the helper in the system with its polkit action.

    It takes the helper's **text** and not a path, a security decision and
    not one of style: with a path to a file the user can write, any process
    of theirs could change it while the password was typed (seconds, not a
    race), and what got installed, owned by root with the polkit action
    pointing at it, would be the attacker's. A text arriving through a pipe
    has no name to swap.

    Both destinations are checked before anything is written, and what fails
    later leaves nothing half done: no helper without its rule, no
    temporary, no folder it made.
    """
    if not body.strip():
        _refuse(EXIT_NO_HELPER, "No me han pasado ningún ayudante que instalar.")
    # The file's shebang is `/usr/bin/env python3`, which resolves against
    # the PATH of whoever runs it. Here root runs it through pkexec, so the
    # interpreter is pinned and the environment stops mattering.
    # `-I`: as root, no PYTHONPATH, PYTHONSTARTUP or user site-packages.
    # `-S`: no `site` either, whose .pth files in the system's site-packages
    # run code at start (Debian's /usr/local/lib/python3/dist-packages can
    # be the `staff` group's). The helper uses only the standard library.
    if body.startswith("#!"):
        body = body.split("\n", 1)[1]
    body = f"#!{_interpreter()} {SHEBANG_FLAGS}\n" + body

    _check_writable()
    made = _make_folders(TARGET.parent)
    try:
        _check_folders(TARGET.parent)
        _check_folders(POLICY.parent)
        # The helper 0755 and root's: anyone can run it (pkexec decides
        # whether they may), nobody but root can change what it does.
        _write_both(body, policy())
    except BaseException:
        _remove_folders(made)
        raise

    print(f"ayudante:  {TARGET}")
    print(f"política:  {POLICY}")
    print("Listo. La ventana de la contraseña dirá qué se lee.")


def uninstall_command() -> str:
    """The command that removes the helper, however silux is installed.

    Two files, deleted. `python3 -m silux.privileged.instalar --uninstall`
    does the same, but only exists where silux is installed as a package:
    whoever uses the AppImage doesn't have that module in their Python, and
    that's exactly who installed the helper from the window.
    """
    return f"sudo rm {TARGET} {POLICY}"


def leftover_path(kind: str) -> pathlib.Path:
    """What to remove of what an install left half done: the helper's own
    folder, which ends in `silux`, or the rule. Only ever these two fixed
    paths, never one worked out from what was found: it goes in a
    `sudo rm -r` the user may copy."""
    return TARGET.parent if kind == "helper" else POLICY


def uninstall() -> None:
    for path in (POLICY, TARGET):
        # A broken link too: it is what's left, and what Settings sees.
        if os.path.lexists(path):
            path.unlink()
            print(f"borrado: {path}")
    if TARGET.parent.is_dir() and not any(TARGET.parent.iterdir()):
        TARGET.parent.rmdir()
    print("Al dar permisos vuelve a salir el aviso.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--uninstall", action="store_true",
                        help="quita el ayudante y su acción de polkit")
    parser.add_argument("--check", action="store_true",
                        help="dice si están instalados y sale")
    parser.add_argument("--from-stdin", action="store_true",
                        help="lee el ayudante de la entrada estándar en vez de "
                             "usar el del paquete. Es como lo instala la "
                             "interfaz desde un AppImage, donde root no puede "
                             "leer dentro del punto de montaje. No se acepta "
                             "una ruta a propósito: la que había que dar era "
                             "de una carpeta del usuario, y eso deja instalar "
                             "como root lo que otro proceso ponga ahí")
    args = parser.parse_args(argv)

    if args.check:
        print("instalado" if installed() else "no instalado")
        return 0 if installed() else 1

    if os.geteuid() != 0:
        _refuse(EXIT_NOT_ROOT,
                "Hay que ejecutarlo como root: escribe en /usr/local/libexec y en "
                "/usr/share/polkit-1/actions.\n"
                "  sudo python3 -m silux.privileged.instalar")

    if args.uninstall:
        uninstall()
        return 0
    try:
        install(sys.stdin.read() if args.from_stdin else from_package())
    except OSError as error:
        _refuse(EXIT_FAILED, f"No se ha podido instalar ({error}); no ha quedado nada a medias.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
