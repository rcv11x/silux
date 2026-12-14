"""The reports' service on the Unix socket systemd hands it (S16).

It listened on 127.0.0.1:8081, where any process of the VPS could reach it
and give it any X-Real-IP it liked. Now `silux-informes.socket` makes a Unix
socket only the nginx group can open, and systemd passes it to the service
already listening (LISTEN_FDS, sd_listen_fds(3)). Without that, as in the
suite and by hand, it listens on 127.0.0.1 as before.
"""

import http.client
import importlib.util
import os
import pathlib
import socket
import tempfile
import threading
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("silux_informes", ROOT / "server" / "silux-informes.py")
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


class _OverUnix(http.client.HTTPConnection):
    """An HTTP connection to a Unix socket, as nginx makes it."""

    def __init__(self, path: str):
        super().__init__("localhost", timeout=10)
        self.unix_path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.unix_path)


class TestTheSocketSystemdPasses(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name)
        self.path = str(self.folder / "informes.sock")
        self.listening = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.listening.bind(self.path)
        self.listening.listen()
        self.addCleanup(self.listening.close)

    def test_it_takes_the_one_meant_for_it(self):
        mine = {"LISTEN_PID": str(os.getpid()), "LISTEN_FDS": "1"}
        taken = service.systemd_socket(mine, first_fd=self.listening.fileno())
        self.assertIsNotNone(taken)
        self.assertEqual(taken.fileno(), self.listening.fileno())
        self.assertEqual(taken.family, socket.AF_UNIX)
        taken.detach()

    def test_not_one_meant_for_another_process(self):
        # LISTEN_PID says whose: a child that inherits the environment
        # mustn't take the parent's sockets.
        other = {"LISTEN_PID": str(os.getpid() + 1), "LISTEN_FDS": "1"}
        self.assertIsNone(service.systemd_socket(other, first_fd=self.listening.fileno()))
        self.assertIsNone(service.systemd_socket({}, first_fd=self.listening.fileno()))

    def test_it_answers_through_it(self):
        server = service.make_server("127.0.0.1", 0, self.folder / "kept", None,
                                     listening=self.listening)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        connection = _OverUnix(self.path)
        connection.request("GET", service.PATH, headers={"X-Real-IP": "198.51.100.7"})
        answer = connection.getresponse()
        answer.read()
        connection.close()
        self.assertEqual(answer.status, 405)
        self.assertEqual(answer.getheader("Allow"), "POST")


if __name__ == "__main__":
    unittest.main()
