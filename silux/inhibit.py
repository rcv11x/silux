"""Keeping the machine awake while a long test runs: no sleep and no locked
screen, asked over D-Bus of whoever decides it on this desktop.

Two asks, each where it is answered, and neither needs privileges:

- logind's `sleep:idle` inhibitor, in block mode: it holds while the
  descriptor it hands back is open, on any machine with systemd or elogind.
- The freedesktop screen saver's (KDE, Xfce, LXQt and the idle daemons that
  follow it). Its release takes a cookie as an unsigned integer, which
  PySide's D-Bus can't send; the ask goes on a connection of its own, and
  closing that connection releases it, as those servers do with whatever a
  client that leaves held.

GNOME's session manager asks for unsigned integers too: there,
`gnome-session-inhibit` holds it while it runs, if it is installed. If it
isn't, GNOME's screen can lock, and its sleep is held by logind all the
same. Where nothing answers (no bus, a bare window manager) the test runs
as it would.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Callable, Optional

APP = "Silux"
LOGIND = ("org.freedesktop.login1", "/org/freedesktop/login1",
          "org.freedesktop.login1.Manager")
SCREEN_SAVER = ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver",
                "org.freedesktop.ScreenSaver")
# The session connection of the screen saver's ask, named so it can be closed.
SCREEN_CONNECTION = "silux-inhibit"
GNOME_INHIBIT = "gnome-session-inhibit"
# Started by Silux's own Python, which asks the kernel to end it when Silux
# ends, however it ends, and then becomes the program with the system's
# environment: a GNOME inhibition left behind would last the whole session.
LAUNCH = ("import ctypes, json, os, sys\n"
          "ctypes.CDLL(None).prctl(1, 15, 0, 0, 0)  # PR_SET_PDEATHSIG, SIGTERM\n"
          "os.execve(sys.argv[2], sys.argv[2:], json.loads(sys.argv[1]))\n")


def spawn_gnome_inhibit(why: str):
    """`gnome-session-inhibit` holding idle and suspend until it is ended,
    or None if it isn't installed."""
    from .system_deps import program_path

    program = program_path(GNOME_INHIBIT)
    if program is None:
        return None
    arguments = [program, "--app-id", "silux", "--reason", why,
                 "--inhibit", "idle:suspend", "--inhibit-only"]
    try:
        return subprocess.Popen(launch_command(arguments), stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


def launch_command(arguments: list[str]) -> list[str]:
    """The command that becomes `arguments` with the system's environment."""
    from . import pychild
    from .system_env import system_environment

    return pychild.code(LAUNCH, json.dumps(system_environment()), *arguments)


class Buses:
    """QtDBus, as `Inhibition` uses it: an interface on the system bus or on
    a session connection of its own, and closing that connection."""

    def interface(self, bus: str, target: tuple[str, str, str]):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface

        if bus == "system":
            connection = QDBusConnection.systemBus()
        else:
            connection = QDBusConnection.connectToBus(QDBusConnection.BusType.SessionBus,
                                                      SCREEN_CONNECTION)
        if not connection.isConnected():
            return None
        return QDBusInterface(*target, connection)

    def close_session(self) -> None:
        from PySide6.QtDBus import QDBusConnection

        QDBusConnection.disconnectFromBus(SCREEN_CONNECTION)


class Inhibition:
    """What keeps the machine awake while it is held: `hold` asks, `release`
    lets go. Holding again first lets go of what it held."""

    def __init__(self, buses: Optional[Callable[[], object]] = None,
                 spawn: Optional[Callable[[str], object]] = None):
        """`buses`: what makes the `Buses` to ask through; `spawn`: what
        starts GNOME's (`spawn_gnome_inhibit`)."""
        self._buses = buses or Buses
        self._spawn = spawn or spawn_gnome_inhibit
        self._fd: Optional[int] = None
        self._screen = False
        self._gnome = None

    @property
    def held(self) -> tuple[str, ...]:
        """What it holds now: "sleep", "screen" and "gnome"."""
        return tuple(kind for kind, on in (("sleep", self._fd is not None),
                                           ("screen", self._screen),
                                           ("gnome", self._gnome is not None)) if on)

    def hold(self, why: str) -> tuple[str, ...]:
        """Ask for neither sleep nor a locked screen, saying `why`. Returns
        what was granted.

        It never raises: whatever fails (no QtDBus, no bus, a refusal), the
        test runs without being held, and the reason goes to stderr.
        """
        self.release()
        try:
            return self._hold(why)
        except Exception as exc:  # noqa: BLE001
            print(f"silux: couldn't keep the machine awake: {exc!r}", file=sys.stderr)
            try:
                self.release()
            except Exception:  # noqa: BLE001
                pass
            return self.held

    def _hold(self, why: str) -> tuple[str, ...]:
        self._gnome = self._spawn(why)
        buses = self._buses()
        reply = _call(buses.interface("system", LOGIND), "Inhibit", "sleep:idle", APP, why,
                      "block")
        handle = next((arg for arg in reply if hasattr(arg, "fileDescriptor")), None)
        if handle is not None and handle.isValid():
            # Ours: the reply's own closes when it goes.
            self._fd = os.dup(handle.fileDescriptor())
        reply = _call(buses.interface("session", SCREEN_SAVER), "Inhibit", APP, why)
        if reply:
            self._screen = True
        else:
            buses.close_session()
        return self.held

    def release(self) -> None:
        if self._gnome is not None:
            gnome, self._gnome = self._gnome, None
            gnome.terminate()
            try:
                gnome.wait(timeout=2)
            except subprocess.TimeoutExpired:
                gnome.kill()
                gnome.wait()
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        if self._screen:
            self._screen = False
            try:
                self._buses().close_session()
            except ImportError:
                pass


def _call(interface, method: str, *args) -> list:
    """The reply's arguments, or nothing if there was no one to ask or it
    said no."""
    from PySide6.QtDBus import QDBusMessage

    if interface is None or not interface.isValid():
        return []
    reply = interface.call(method, *args)
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        return []
    return list(reply.arguments())
