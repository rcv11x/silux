"""«Enviar»: the report, gzipped by HTTPS to the author's server, and why
it couldn't go when it couldn't.

No test goes on the network: the poster is replaced, and the server's
answers are written here as its tests decided them
(`propuestas/abiertas/envio-de-informes/` in the notes).
"""

import gzip
import io
import os
import socket
import time
import unittest
import urllib.error
from unittest import mock

from silux import __version__, render, report_upload
from silux.i18n import _
from silux.updates import UpdateError

REPORT = "# Informe de Silux 2026.12.8\n\n" + "- línea con tildes: ñ é\n" * 20_000


class Answer(io.BytesIO):
    """What the server sends back, as `urlopen` gives it."""


def answering(data: bytes, seen: list):
    def poster(url, body, timeout):
        seen.append((url, body, timeout))
        return Answer(data)
    return poster


def failing(error: BaseException):
    def poster(url, body, timeout):
        raise error
    return poster


def http_error(status: int, headers=None) -> urllib.error.HTTPError:
    """As `urlopen` raises it: its headers, an `HTTPMessage`, ignore case."""
    import http.client

    message = http.client.HTTPMessage()
    for name, value in (headers or {}).items():
        message[name] = value
    return urllib.error.HTTPError(report_upload.URL, status, "x", message, None)


class TestWhatGoes(unittest.TestCase):

    def test_the_report_gzipped_to_its_server(self):
        seen = []
        number = report_upload.upload(REPORT, answering(b'{"id": "7F3K"}', seen))
        self.assertEqual(number, "7F3K")
        (url, body, timeout), = seen
        self.assertEqual(url, "https://informes.universolinux.org/v1/informes")
        self.assertEqual(gzip.decompress(body).decode("utf-8"), REPORT)
        self.assertGreater(timeout, 0)

    def test_only_its_name_and_version_go_with_it(self):
        sent = []

        class Opener:
            def open(self, request, timeout):
                sent.append(request)
                return Answer(b'{"id": "7F3K"}')

        with mock.patch("silux.updates._opener", return_value=Opener()):
            report_upload.upload(REPORT)
        request, = sent
        self.assertEqual(request.get_method(), "POST")
        headers = {k.lower(): v for k, v in request.header_items()}
        self.assertEqual(headers, {
            "user-agent": f"silux/{__version__}",
            "content-type": "text/markdown; charset=utf-8",
            "content-encoding": "gzip",
            "accept": "application/json",
        })

    def test_never_without_https(self):
        with self.assertRaises(UpdateError) as raised:
            report_upload.post("http://informes.universolinux.org/v1/informes", b"", 1)
        self.assertEqual(raised.exception.code, "insecure")


class TestWhyItDidNotGo(unittest.TestCase):

    def code(self, poster) -> UpdateError:
        with self.assertRaises(UpdateError) as raised:
            report_upload.upload(REPORT, poster)
        return raised.exception

    def test_the_servers_own_answers(self):
        for status, code in ((400, "rejected"), (413, "toolarge"), (503, "full"),
                             (500, "http")):
            with self.subTest(status=status):
                error = self.code(failing(http_error(status)))
                self.assertEqual((error.code, error.status), (code, status))

    def test_too_many_says_when_to_come_back(self):
        error = self.code(failing(http_error(429, {"Retry-After": "120"})))
        self.assertEqual(error.code, "ratelimit")
        self.assertAlmostEqual(error.reset_at, time.time() + 120, delta=5)

    def test_the_network(self):
        for error, code in ((urllib.error.URLError(socket.gaierror(-2, "x")), "dns"),
                            (urllib.error.URLError(TimeoutError()), "timeout"),
                            (ConnectionRefusedError(111, "x"), "offline"),
                            (ConnectionResetError(104, "x"), "cut")):
            with self.subTest(error=error):
                self.assertEqual(self.code(failing(error)).code, code)

    def test_an_answer_that_isnt_a_number(self):
        for data in (b"<html>", b'{"id": "abcd"}', b'{"id": 7}', b"{}"):
            with self.subTest(data=data):
                self.assertEqual(self.code(answering(data, [])).code, "badreply")

    def test_each_reason_said_and_the_file_offered(self):
        for code in ("offline", "dns", "timeout", "cut", "connection", "tls", "insecure",
                     "nocerts", "notls", "toolarge", "rejected", "full", "badreply",
                     "nochild", "http", "ratelimit"):
            with self.subTest(code=code):
                text = render.upload_reason(code, status=500)
                self.assertTrue(text.startswith("No se ha podido enviar: "), text)
                self.assertNotIn("report.upload", text)
                self.assertNotIn("GitHub", text)
        self.assertIn("23:15", render.upload_reason(
            "ratelimit", reset_at=time.mktime((2026, 12, 8, 23, 15, 0, 0, 0, -1))))
        self.assertEqual(render.upload_reason("timeout"),
                         _("report.upload.failed").format(
                             reason=_("report.upload.err.unreachable"),
                             what=_("report.upload.failed.retry")))

    def test_sent_again_only_where_it_may_go(self):
        """What the same text would meet again isn't offered; a limit, from
        the time it says."""
        self.assertIsNone(report_upload.retry_from("rejected"))
        self.assertIsNone(report_upload.retry_from("toolarge"))
        self.assertIsNone(report_upload.retry_from("badreply"))
        self.assertEqual(report_upload.retry_from("ratelimit", 1234.0), 1234.0)
        self.assertEqual(report_upload.retry_from("timeout"), 0.0)
        for code in ("rejected", "toolarge", "badreply", "ratelimit"):
            with self.subTest(code=code):
                self.assertTrue(render.upload_reason(code, reset_at=1234.0).endswith(
                    _("report.upload.failed.keep")))


class TestInItsOwnProcess(unittest.TestCase):

    def test_the_report_reaches_it_whole(self):
        # Hundreds of kilobytes, more than an argument takes: through a file
        # in memory.
        data = REPORT.encode("utf-8")
        self.assertGreater(len(data), 128 << 10)
        fd = os.memfd_create("test-report")
        self.addCleanup(os.close, fd)
        os.write(fd, data)
        got = []
        with mock.patch.object(report_upload, "upload",
                               side_effect=lambda text: got.append(text) or "7F3K"):
            answer = report_upload._answer({"fd": fd, "size": len(data)})
        self.assertEqual(answer, {"id": "7F3K"})
        self.assertEqual(got, [REPORT])

    def test_its_failure_comes_back_with_its_reason(self):
        fd = os.memfd_create("test-report")
        self.addCleanup(os.close, fd)
        os.write(fd, b"x")
        with mock.patch.object(report_upload, "upload",
                               side_effect=UpdateError("ratelimit", "429", reset_at=5.0,
                                                       status=429)):
            answer = report_upload._answer({"fd": fd, "size": 1})
        self.assertEqual(answer, {"error": "ratelimit", "detail": "429", "reset_at": 5.0,
                                  "status": 429})


class TestWhatTheServerSays(unittest.TestCase):
    """What comes back is someone else's: a wait that isn't a number, or one
    of centuries, and a redirect elsewhere."""

    def test_a_wait_is_finite_and_two_days_at_most(self):
        from silux import updates

        now = time.time()
        for said in ("nan", "inf", "-inf"):
            with self.subTest(said=said):
                self.assertIsNone(updates._reset_at(None, said))
        for said, expected in (("60", now + 60), ("1e308", now + 2 * 86400), ("-5", now)):
            with self.subTest(said=said):
                self.assertAlmostEqual(updates._reset_at(None, said), expected, delta=5)
        self.assertAlmostEqual(updates._reset_at("1e308", None), now + 2 * 86400, delta=5)

    def test_a_report_follows_no_redirect(self):
        import http.server
        import threading
        import urllib.request

        from silux import updates

        asked = []

        class Elsewhere(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                asked.append(self.path)
                self.send_response(204)
                self.end_headers()

            def log_message(self, *args):
                pass

        elsewhere = http.server.HTTPServer(("127.0.0.1", 0), Elsewhere)
        port = elsewhere.server_address[1]

        class Redirecting(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{port}/elsewhere")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Redirecting)
        for running in (elsewhere, server):
            threading.Thread(target=running.serve_forever, daemon=True).start()
            self.addCleanup(running.server_close)
            self.addCleanup(running.shutdown)
        opener = urllib.request.build_opener(updates._no_redirects())
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}/v1",
                                         data=b"report", method="POST")
        with self.assertRaises(UpdateError) as raised:
            opener.open(request, timeout=10)
        self.assertEqual(raised.exception.code, "badreply")
        self.assertEqual(asked, [])

    def test_sending_asks_for_that_opener(self):
        from silux import updates

        with mock.patch.object(updates, "_opener") as opener:
            report_upload.post("https://example.invalid/v1", b"x", 5)
        opener.assert_called_once_with(redirects=False)


if __name__ == "__main__":
    unittest.main()
