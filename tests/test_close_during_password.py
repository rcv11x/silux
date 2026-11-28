"""F-M3: closing the window while the password window is open aborted the
process (code 134). The sampling thread was blocked in the helper's first
request, waiting up to two minutes for pkexec; the window waited three
seconds for it and was destroyed with the thread still running, and Qt
aborts on that. Now, if the thread hasn't stopped, the wait is cut: pkexec
is ended (it keeps the user's real uid, so the user may signal it), the read
returns and the thread finishes.

The client here is the real one, waiting in its `select` on a process that
never answers, as pkexec does while the password is asked.
"""

import subprocess
import threading
import time
import unittest
from unittest import mock

from silux.privileged.client import CONNECT_TIMEOUT, PrivilegedClient
from tests.qt import app


class _Blocked:
    """A collector whose snapshot waits on a helper that never answers."""

    providers = ()
    interval_s = 1.0

    def __init__(self):
        self.client = PrivilegedClient()
        self.waiting = threading.Event()
        self.closed = False

    def snapshot(self):
        self.client._process = subprocess.Popen(
            ["sleep", "600"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.waiting.set()
        self.client.request({"action": "ping"}, timeout=CONNECT_TIMEOUT)

    def abort(self):
        self.client.abort()

    def close(self):
        self.closed = True
        self.client.close()

    def wants_between_samples(self):
        return False

    def invalidate(self):
        pass


class TestClosingWhileThePasswordIsAsked(unittest.TestCase):

    def test_the_thread_ends_and_nothing_is_left_running(self):
        from silux.ui import sampler as module

        app()
        blocked = _Blocked()
        with mock.patch.object(module, "Collector", lambda: blocked):
            thread = module.Sampler(interval_ms=1000)
            thread.start()
            self.assertTrue(blocked.waiting.wait(10))
            time.sleep(0.2)
            started = time.monotonic()
            thread.stop()
            took = time.monotonic() - started
        self.assertFalse(thread.isRunning())
        self.assertLess(took, 10)
        self.assertTrue(blocked.closed)
        self.assertIsNone(blocked.client._process)

    def test_abort_without_a_helper_does_nothing(self):
        PrivilegedClient().abort()


if __name__ == "__main__":
    unittest.main()
