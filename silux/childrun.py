"""Run a test in a child process of this same Python and read what it says.

A test that takes memory or writes to a disk runs apart: what it takes is
freed when the child goes, and a crash in native code takes the child and
not the window. The child says how far it has got on its standard output,
one JSON object per line, the last one with its `result`; killing it is how
a test is cancelled. A test whose work so far is worth keeping is asked
first: its standard input is closed, and it has a moment to answer.
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
import threading
import time
from typing import Callable, Optional, Sequence

from . import logfile, pychild


@dataclasses.dataclass(frozen=True)
class Outcome:
    # What the child gave as its result; None if it gave none. A child that
    # was asked to stop and answered has both this and `cancelled`.
    answer: Optional[dict] = None
    cancelled: bool = False
    # Why it gave none: it couldn't be started, or what it left on its
    # standard error and how it ended.
    not_started: Optional[str] = None
    detail: str = ""


# What a child run `clean` keeps of the environment: where programs and the
# home folder are, the language, what the AppImage's own Python needs to
# start (its AppRun sets these), the certificates a system points to and the
# proxy a network needs. Nothing else of the caller's: a PYTHONPATH,
# LD_PRELOAD or SSLKEYLOGFILE of theirs would load or log in the child.
CLEAN_KEEPS = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "LC_MESSAGES",
               "PYTHONHOME", "PYTHONNOUSERSITE", "PYTHONSAFEPATH", "LD_LIBRARY_PATH",
               "APPDIR", "APPIMAGE", "SILUX_APPDIR", "SSL_CERT_FILE", "SSL_CERT_DIR",
               "HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy")


def run(module: str, argument: str,
        on_message: Optional[Callable[[dict], None]] = None,
        stop: Optional[threading.Event] = None, timeout_s: float = 180, *,
        pass_fds: Sequence[int] = (), grace_s: float = 0.0, clean: bool = False) -> Outcome:
    """Run `python -m module argument` and wait for it. Call from a thread.

    `on_message` gets every message that isn't the result; setting `stop`,
    or `timeout_s` going by, kills the child. With `grace_s`, setting `stop`
    closes the child's standard input first and gives it that long to end
    by itself (`when_input_closes`, on its side) before killing it. The
    child keeps the descriptors in `pass_fds` open, under the same numbers.
    `clean`: the child starts in `/`, with only `CLEAN_KEEPS` of this
    environment (the report's upload).
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if clean:
        env = {key: os.environ[key] for key in CLEAN_KEEPS if key in os.environ}
        # The AppImage's own libraries, which its AppRun points to: outside
        # one, a LD_LIBRARY_PATH is all the caller's, and loads theirs.
        if "SILUX_APPDIR" not in env:
            env.pop("LD_LIBRARY_PATH", None)
        env["PYTHONPATH"] = root
    else:
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            [root] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    # Its tracebacks plain: from 3.13 Python colours them with FORCE_COLOR,
    # into a pipe too.
    env["PYTHON_COLORS"] = "0"
    # And one also when native code takes the child down, for the log.
    env["PYTHONFAULTHANDLER"] = "1"
    try:
        child = subprocess.Popen(
            pychild.command(module, argument),
            stdin=subprocess.PIPE if grace_s > 0 else None,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True,
            # What it writes is read whatever its bytes: one that isn't
            # UTF-8 stopped the reading, and with it the test's answer.
            encoding="utf-8", errors="replace",
            pass_fds=tuple(pass_fds), cwd="/" if clean else None)
    except OSError as error:
        return Outcome(not_started=str(error))

    finished = threading.Event()
    killed = threading.Event()

    def watch() -> None:
        deadline = time.monotonic() + timeout_s
        while not finished.wait(0.1):
            stopped = stop is not None and stop.is_set()
            if stopped and child.stdin is not None:
                _close(child.stdin)
                if finished.wait(grace_s):
                    return
            if stopped or time.monotonic() > deadline:
                killed.set()
                child.kill()
                return

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    # Its standard error, read meanwhile: read after its standard output,
    # a child with more than a pipe holds (64 KiB) on it waited for room to
    # write, and the parent for its result, until the time limit.
    errors_read: list[str] = []

    def drain() -> None:
        try:
            errors_read.append(child.stderr.read())
        except (OSError, ValueError):
            pass

    drainer = threading.Thread(target=drain, daemon=True)
    drainer.start()
    answer = None
    try:
        for line in child.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if not isinstance(message, dict):
                continue
            if "result" in message:
                answer = message["result"]
            elif on_message is not None:
                on_message(message)
        child.wait()
    except BaseException:
        # Ctrl+C in a terminal: the child goes with it. Left running, its
        # standard error couldn't be closed while `drain` reads it, and a test
        # of five minutes held the terminal until its end.
        killed.set()
        child.kill()
        # Or it stays a zombie for as long as anyone holds the exception.
        child.wait()
        raise
    finally:
        finished.set()
        watcher.join(timeout=2)
        drainer.join(timeout=2)
        child.stdout.close()
        child.stderr.close()
        if child.stdin is not None:
            _close(child.stdin)
    if stop is not None and stop.is_set():
        # Only a child that was asked has an answer worth anything.
        return Outcome(answer=answer if grace_s > 0 else None, cancelled=True)
    if answer is None:
        from .privacidad import readable

        # Saved, and on to a report: a terminal showing it runs an escape
        # sequence.
        errors = "".join(errors_read)
        if not killed.is_set():
            logfile.child_died(module, child.returncode, errors)
        # The log's part is not the page's: there, how it ended.
        errors = logfile.without_crash(errors)
        return Outcome(detail=readable(errors).strip()[-2000:] or f"exit {child.returncode}")
    return Outcome(answer=answer)


def _close(pipe) -> None:
    try:
        pipe.close()
    except OSError:
        # The child went first.
        pass


def when_input_closes(action: Callable[[], None]) -> None:
    """In a child run with `grace_s`: call `action` from a thread of its own
    once the parent closes this process's standard input, which is how it
    asks the test to stop and say what it has."""
    def wait() -> None:
        # The descriptor, not `sys.stdin.buffer`: a thread blocked in the
        # buffered reader holds its lock, and when the child ended on its
        # own, closing stdin at the interpreter's exit aborted the process
        # («_enter_buffered_busy», SIGABRT, a core dump after every test).
        try:
            while os.read(sys.stdin.fileno(), 4096):
                pass
        except (OSError, ValueError):
            pass
        action()

    threading.Thread(target=wait, daemon=True).start()


def die_with_parent() -> None:
    """In the child: ask the kernel to kill this process when the one that
    started it ends, whatever the window died of."""
    import ctypes
    import signal

    parent = os.getppid()
    try:
        ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return
    if os.getppid() != parent:
        # It ended before the kernel was asked.
        os._exit(0)


def answer_once(work: Callable[[dict], object]) -> None:
    """In a child that answers once: dies with its parent, does `work` with
    the plan the parent passed as JSON, and writes its answer as the one
    line the parent reads (`{"result": …}`)."""
    die_with_parent()
    answer = work(json.loads(sys.argv[1]))
    print(json.dumps({"result": answer}), flush=True)
