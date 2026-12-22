"""The reports' server (`server/silux-informes.py`) against what Silux sends.

Every report here is made by Silux itself, from a dump, through the dialog
«Enviar» sends from: with its annex, and without it for each way the annex
can fail. The server is taken over HTTP as Nginx would call it, and «Enviar»
reaches it through `report_upload`, its headers and its gzip, with only the
last hop moved from HTTPS to this machine. A report that the server refused
gave a 400 to everyone whose annex couldn't be made.
"""

import gzip
import hashlib
import http.client
import http.server
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

from silux import annex, i18n
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

try:
    from PySide6.QtWidgets import QApplication
except ImportError:                                    # pragma: no cover
    QApplication = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("silux_informes", ROOT / "server" / "silux-informes.py")
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)

DAY_START = 1_795_910_400.0    # 2026-11-29 00:00 UTC
NOW = DAY_START + 72_800       # 20:13:20 that day

# What was decided, written here and not taken from the service: a test that
# reads the service's own numbers moves with them.
MB = 1024 * 1024
MAX_AS_SENT, MAX_INFLATED = 1 * MB, 1 * MB
PER_HOUR, PER_DAY, ALL_PER_DAY = 5, 20, 200
ATTEMPTS_PER_HOUR = 30
KEEP_DAYS, MAX_FOLDER, MIN_FREE = 90, 2 * 1024 * MB, 2 * 1024 * MB

# The dumper's refusal when a GPU's unique ID is still uncovered, as it
# printed it on a machine with an NVIDIA card and Silux 2026.12.8.
REFUSAL = annex.REFUSED + json.dumps({"campos": ["gpus[0].unique_id"],
                                      "archivos": {"gpus[0].unique_id": ["/grabado.json"]}})

_made: dict = {}


def report(dump: str = "7800x3d", language: str = "es", fails: str = "") -> str:
    """The report «Enviar» sends for `dump`, in `language`: with its annex,
    or with the annex failed as `fails` says (refused, an error, a timeout)."""
    key = (dump, language, fails)
    if key not in _made:
        from silux.ui import full_report
        from silux.ui.background import CommandResult
        from silux.ui.report_preview import ReportPreviewDialog

        qt.app()
        i18n.set_language(language)
        try:
            dialog = ReportPreviewDialog()
            dialog.set_report(full_report.build(shared_snapshot(EQUIPOS / dump), inside_app=True), 0)
            result = {
                "": CommandResult(returncode=0, stdout=annex.to_text(EQUIPOS / dump)),
                "refused": CommandResult(returncode=1, stderr=REFUSAL),
                "error": CommandResult(returncode=1, stderr="Traceback …\nOSError: [Errno 28] No space left on device"),
                "timeout": CommandResult(error=f"took more than {annex.TIMEOUT_S} s"),
            }[fails]
            dialog._annex_done(result)
            _made[key] = dialog.report()
            dialog.deleteLater()
        finally:
            i18n.set_language("es")
    return _made[key]


def variant(n: int) -> bytes:
    """The report with a line of its own under its title: a different report
    each, where the same one sent again would count once. Not at its end,
    where the annex goes last."""
    title, rest = report().split("\n", 1)
    return f"{title}\n<!-- {n} -->\n{rest}".encode()


class Clock:
    def __init__(self, now=NOW):
        self.now = now

    def __call__(self):
        return self.now


class Webhook(http.server.BaseHTTPRequestHandler):
    """Discord, as far as the service sees it: what it posts is kept."""

    received: list

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.received.append((self.headers["Content-Type"], body))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


@unittest.skipIf(QApplication is None, "no PySide6")
class ServiceTest(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name)
        self.clock = Clock()
        self.posts = []
        hook = type("Hook", (Webhook,), {"received": self.posts})
        self.discord = http.server.HTTPServer(("127.0.0.1", 0), hook)
        self._serve(self.discord)
        webhook = f"http://127.0.0.1:{self.discord.server_address[1]}/api/webhooks/1/x"
        self.server = service.make_server("127.0.0.1", 0, self.folder, webhook, self.clock)
        self._serve(self.server)

    def _serve(self, server):
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def post(self, body: bytes, gzipped=True, address="198.51.100.7", path=service.PATH,
             method="POST", headers=None):
        if gzipped and body:
            body = gzip.compress(body)
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1],
                                                timeout=10)
        sent = {"Content-Type": "text/markdown; charset=utf-8", "User-Agent": "Silux/2026.12.8"}
        if address is not None:
            sent["X-Real-IP"] = address
        if gzipped:
            sent["Content-Encoding"] = "gzip"
        sent.update(headers or {})
        connection.request(method, path, body=body, headers=sent)
        answer = connection.getresponse()
        data = answer.read()
        connection.close()
        return answer.status, json.loads(data) if data else None, dict(answer.getheaders())

    def wait_for_posts(self, count=1):
        deadline = time.monotonic() + 10
        while len(self.posts) < count and time.monotonic() < deadline:
            time.sleep(0.02)
        return self.posts


class ToThisMachine:
    """`updates`' opener, with the server's HTTPS address moved to the local
    one and Nginx's X-Real-IP added: the rest is what «Enviar» sends."""

    def __init__(self, url: str, address: str = "198.51.100.7") -> None:
        self.url = url
        self.address = address

    def open(self, request, timeout):
        from silux import report_upload

        assert request.full_url == report_upload.URL
        request.full_url = self.url
        request.add_header("X-Real-IP", self.address)
        return urllib.request.build_opener().open(request, timeout=timeout)


class TestEnviar(ServiceTest):
    """«Enviar» through `report_upload`, to the server: every kind of report
    Silux makes gets its number, kept as it was sent."""

    KINDS = [("7800x3d", "es", ""), ("7800x3d", "en", ""),
             ("ryzen5-5500", "es", "refused"), ("ryzen5-5500", "en", "refused"),
             ("i5-4590", "es", "error"), ("i5-4590", "en", "timeout")]

    def test_every_kind_gets_its_number(self):
        from silux import report_upload, updates

        url = f"http://127.0.0.1:{self.server.server_address[1]}{service.PATH}"
        for n, (dump, language, fails) in enumerate(self.KINDS):
            with self.subTest(dump=dump, language=language, fails=fails or "with its annex"):
                text = report(dump, language, fails)
                self.assertEqual("\nsilux-annex " in text, not fails)
                # Each from someone else: one person's hourly cap is five.
                opener = ToThisMachine(url, f"198.51.100.{n + 10}")
                with mock.patch.object(updates, "_opener", return_value=opener):
                    number = report_upload.upload(text)
                kept = next(self.folder.rglob(f"{number}.md"))
                self.assertEqual(kept.read_text(encoding="utf-8"), text)

    def test_a_refusal_comes_back_as_rejected(self):
        """What the server refuses comes back to Silux as `rejected`, which
        doesn't offer to send it again."""
        from silux import report_upload, updates
        from silux.updates import UpdateError

        url = f"http://127.0.0.1:{self.server.server_address[1]}{service.PATH}"
        with mock.patch.object(updates, "_opener", return_value=ToThisMachine(url)), \
                self.assertRaises(UpdateError) as raised:
            report_upload.upload("# Informe de Silux 2026.12.8\n\nnada más\n")
        self.assertEqual(raised.exception.code, "rejected")


class TestAReportArrives(ServiceTest):

    def test_kept_as_it_came_with_its_number(self):
        sent = report().encode()
        status, answer, _headers = self.post(sent)
        self.assertEqual(status, 201)
        ident = answer["id"]
        self.assertRegex(ident, r"^[A-HJ-NP-Z2-9]{4}$")
        day = self.folder / "2026-11-29"
        self.assertEqual((day / f"{ident}.md").read_bytes(), sent)
        about = json.loads((day / f"{ident}.json").read_text())
        self.assertEqual(about["version"], report().split()[4])
        self.assertEqual(about["size"], len(sent))
        self.assertEqual(about["received"], "2026-11-29T20:13:00+00:00")

    def test_without_gzip_too(self):
        status, _answer, _headers = self.post(report(language="en").encode(), gzipped=False)
        self.assertEqual(status, 201)

    def test_the_notice_says_what_it_is_and_brings_the_file(self):
        sent = report(language="en").encode()
        ident = self.post(sent)[1]["id"]
        content_type, body = self.wait_for_posts()[0]
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        self.assertIn(f"**Informe {ident}** · Silux ".encode(), body)
        self.assertIn(b"CPU: AMD Ryzen 7 7800X3D", body)
        self.assertIn(b"GPU: Radeon RX 7900 XTX", body)
        self.assertIn("Distribución: ".encode(), body)
        self.assertIn(f'filename="informe-{ident}.md"'.encode(), body)
        self.assertIn(sent, body)

    def test_every_card_of_a_hybrid_laptop_and_the_name_alone(self):
        about = service.summary(report("i7-4710hq"))
        self.assertEqual(about["cpu"], "Intel Core i7-4710HQ")
        self.assertEqual(about["gpu"],
                         "GeForce GTX 850M (dormida) · HD Graphics 4600 (integrada)")

    def test_a_report_of_an_earlier_version_too(self):
        # Until 2026.12.19 Home had each name first under its card's title,
        # and no rows at the top. Machines that haven't updated send those.
        text = report()
        start = text.index("\n## Inicio\n")
        end = text.index("\n## ", start + 5)
        earlier = (text[:start] + "\n## Inicio\n\nGigabyte B650M AORUS ELITE AX\n"
                   "silux-pc · CachyOS · Linux 7.3.6 · KDE Plasma · encendido 5 h 29 min\n\n"
                   "### Procesador\n\nAMD Ryzen 7 7800X3D\n"
                   "8 núcleos · 16 hilos · Ryzen 7 (Raphael)\n13.3 % 4.08 GHz 75.8 °C\n\n"
                   "### Gráfica\n\nRadeon RX 7900 XTX\n"
                   "GDDR6 · PCIe 4.0 × 16 · 96 unidades de cómputo\n"
                   "19.0 % 43.0 °C 39 W\n" + text[end:])
        about = service.summary(earlier)
        self.assertEqual((about["cpu"], about["gpu"]),
                         ("AMD Ryzen 7 7800X3D", "Radeon RX 7900 XTX"))

    def test_the_notice_says_whether_it_has_permissions(self):
        # The 7800X3D's dump was made without them.
        # In Spanish whatever the report's language: the notice was «Permisos:
        # no; 6 data that need them are missing».
        for language, expected in (("es", "Permisos: no; faltan "),
                                   ("en", "Permisos: no; faltan ")):
            with self.subTest(language=language):
                self.posts.clear()
                self.post(report(language=language).encode())
                _content_type, body = self.wait_for_posts()[0]
                self.assertIn(expected.encode(), body)

    def test_the_notice_shows_the_report_s_words_as_words(self):
        # A field of someone's report: a masked link, a heading, a mention,
        # a character that turns the text around, and far too long.
        evil = ("[gana](https://discord.gg/x) **gratis** @everyone <@123> # t ‮"
                + "x" * 300)
        sent = report().replace("AMD Ryzen 7 7800X3D", evil, 1).encode()
        ident = self.post(sent)[1]["id"]
        _content_type, body = self.wait_for_posts()[0]
        payload = json.loads(body.split(b"\r\n\r\n", 1)[1].split(b"\r\n--", 1)[0])
        self.assertEqual(payload["allowed_mentions"], {"parse": []})
        self.assertEqual(payload["flags"], 4)
        cpu = next(line for line in payload["content"].splitlines() if line.startswith("CPU: "))
        self.assertIn(r"\[gana\]\(https", cpu)
        self.assertIn(r"\*\*gratis\*\*", cpu)
        self.assertIn(r"\@everyone \<\@123\>", cpu)
        self.assertNotIn("‮", cpu)
        self.assertLess(len(cpu), 5 + 2 * service.FIELD_CHARS)
        # And the .json the fetching script prints in a terminal, plain.
        about = json.loads(next(self.folder.rglob(f"{ident}.json")).read_text())
        self.assertNotIn("‮", about["cpu"])
        self.assertLessEqual(len(about["cpu"]), service.FIELD_CHARS)

    def test_a_notice_that_fails_keeps_the_report(self):
        self.server.RequestHandlerClass.webhook = "http://127.0.0.1:9/nobody"
        with mock.patch("sys.stderr", new_callable=io.StringIO) as said:
            status, answer, _headers = self.post(report().encode())
            time.sleep(0.5)
        self.assertEqual(status, 201)
        self.assertTrue((self.folder / "2026-11-29" / f"{answer['id']}.md").exists())
        self.assertIn(f"notice for {answer['id']} not sent", said.getvalue())

    def test_a_failed_notice_never_writes_the_webhook(self):
        """The webhook carries the channel's token. Mistyped in the unit's
        environment file, without its «https://», urllib refused it with
        the whole address in its message, outside the notice's `try`, and
        the thread's traceback took it to the journal."""
        token = "SECRET-TOKEN-0123456789"
        for n, webhook in enumerate((f"discord.com/api/webhooks/1/{token}",
                                     f"htps://discord.com/api/webhooks/1/{token}",
                                     f"http://127.0.0.1:9/api/webhooks/1/{token}")):
            with self.subTest(webhook=webhook):
                self.server.RequestHandlerClass.webhook = webhook

                def journal(args):
                    # What an uncaught error in the notice's thread writes.
                    print(f"{args.exc_type.__name__}: {args.exc_value}", file=sys.stderr)

                with mock.patch("sys.stderr", new_callable=io.StringIO) as said, \
                        mock.patch("threading.excepthook", journal):
                    # A different report each: the same one again gets no notice.
                    status, answer, _headers = self.post(variant(n))
                    time.sleep(0.5)
                self.assertEqual(status, 201)
                self.assertIn(f"notice for {answer['id']} not sent", said.getvalue())
                self.assertNotIn(token, said.getvalue())
                self.assertNotIn("discord.com", said.getvalue())


class TestNothingAboutWhoSentIt(ServiceTest):

    def test_the_address_is_written_nowhere(self):
        address = "198.51.100.77"
        with mock.patch("sys.stderr", new_callable=io.StringIO) as said:
            for n in range(3):
                self.post(variant(n), address=address)
            self.post(b"no report", address=address)
            self.wait_for_posts(3)
        # Not a line per request: whatever it wrote would carry who called,
        # and Nginx is the only caller anyone should see.
        self.assertEqual(said.getvalue(), "")
        for path in self.folder.rglob("*"):
            if path.is_file():
                self.assertNotIn(address.encode(), path.read_bytes(), path)
        for _content_type, body in self.posts:
            self.assertNotIn(address.encode(), body)


class TestWithoutItsAnnex(ServiceTest):
    """A report Silux couldn't add its annex to says why at its end: kept,
    and nothing that only looks like it."""

    def test_not_what_only_looks_like_one(self):
        text = report("ryzen5-5500", "es", "refused")
        head, why = text.split("\n## Anexo: los datos en crudo\n", 1)
        self.assertTrue(why.lstrip("\n").startswith("No se han podido añadir: "))
        reason = "No se han podido añadir: took more than 90 s\n"
        section = "\n## Anexo: los datos en crudo\n\n"
        cases = {
            "its title and why, nothing else": text.splitlines()[0] + "\n" + section + reason,
            "without Diagnosis": head.replace("\n## Diagnóstico\n", "\n") + section + reason,
            "without Home": head.replace("\n## Inicio\n", "\n") + section + reason,
            "no reason": head + section + "No se han podido añadir: \n",
            "a reason of two lines": head + section + reason + "y otra línea\n",
            "something after it": head + section + reason + "\n## Otra cosa\n\ntexto\n",
            "still preparing": head + section + "Preparando los datos en crudo…\n",
            "two languages": head.replace("## Diagnóstico", "## Diagnosis")
            + "\n## Appendix: the raw data\n\nThey could not be added: x\n",
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                self.assertEqual(self.post(body.encode())[0], 400)
        self.assertEqual(list(self.folder.rglob("*.md")), [])


def short_report(folder: pathlib.Path, language: str = "es", block: bool = True) -> str:
    """The short report the terminal makes without Qt (`report.build`), with
    the annex of `folder` at its end, as `--send` will send it."""
    from silux import report as short

    before = i18n.current()
    i18n.set_language(language)
    try:
        text = short.build(shared_snapshot(folder), anonymous=True)
        annexed = annex.section(annex.to_text(folder) if block else None,
                                None if block else "took more than 90 s")
        return text.rstrip("\n") + "\n" + annexed
    finally:
        i18n.set_language(before)


class TestThePermissionsInSpanish(unittest.TestCase):
    """The notice is read in Spanish: what each report says of its
    permissions, in its own language, comes out in one."""

    def test_every_shape_the_report_writes(self):
        for language in ("es", "en"):
            with self.subTest(language=language), i18n.speaking(language):
                for key, n, expected in (
                        ("report.head.permissions.yes", None, "sí"),
                        ("report.head.permissions.unneeded", None, "no; ningún dato los necesita"),
                        ("report.head.permissions.no.one", None, "no; falta 1 dato que los necesita"),
                        ("report.head.permissions.no", 6, "no; faltan 6 datos que los necesitan")):
                    said = i18n._(key).format(n=n) if n else i18n._(key)
                    self.assertEqual(service.permissions_in_spanish(said), expected)

    def test_a_shape_it_doesnt_know_is_shown_as_it_came(self):
        self.assertEqual(service.permissions_in_spanish("ja"), "ja")


class TestTheShortOne(unittest.TestCase):
    """Without Qt the terminal makes the short report, with its annex: the
    server took a report only by the full one's first and last pages, and
    refused it (seguridad-servidores.md 3.5). It takes it now by its own,
    with the annex still asked of it, and nothing less."""

    def test_its_annex_or_why_and_nothing_less(self):
        folder = EQUIPOS / "7800x3d"
        self.assertTrue(service.read_report(short_report(folder, block=False).encode(), ""))
        text = short_report(folder)
        head = text.split("\n## Anexo: los datos en crudo\n")[0]
        for name, body in {"without its annex": head,
                           "without Diagnosis": text.replace("\n## Diagnóstico\n", "\n"),
                           "without the processor": text.replace("\n## Procesador\n", "\n")
                           }.items():
            with self.subTest(case=name), self.assertRaises(service.Refused):
                service.read_report(body.encode(), "")

    def test_its_notice_says_its_processor_and_graphics_too(self):
        # Its notice said only the distribution and the permissions: the
        # short report writes the processor in bold and each card as a
        # heading of its own, not the full one's «### Procesador».
        for dump, cpu, gpu in (("7800x3d", "AMD Ryzen 7 7800X3D 8-Core Processor",
                                "Radeon RX 7900 XTX"),
                               ("i7-12700", "12th Gen Intel(R) Core(TM) i7-12700", None)):
            with self.subTest(dump=dump):
                about = service.summary(short_report(EQUIPOS / dump))
                self.assertEqual(about["cpu"], cpu)
                if gpu:
                    self.assertEqual(about["gpu"], gpu)
                else:
                    self.assertTrue(about["gpu"])
                self.assertTrue(about["distribution"] and about["permissions"])


def _a_short_report_is_taken(self, folder):
    """The short report of every dump, in both languages, with its annex."""
    for language in ("es", "en"):
        with self.subTest(language=language):
            text = short_report(folder, language)
            self.assertEqual(service.read_report(gzip.compress(text.encode()), "gzip"), text)


per_dump(TestTheShortOne, "a_short_report_is_taken", _a_short_report_is_taken)


class TestWhatIsRefused(ServiceTest):

    def test_what_is_not_a_silux_report(self):
        self.assertEqual(self.post(b"hello")[0], 400)
        cut_in_its_annex = report().split("\nsilux-annex ")[0].encode()
        self.assertEqual(self.post(cut_in_its_annex)[0], 400)
        self.assertEqual(self.post(b"\x1f\x8b not gzip", gzipped=False,
                                   headers={"Content-Encoding": "gzip"})[0], 400)
        self.assertEqual(list(self.folder.rglob("*.md")), [])

    def test_two_lines_are_no_report(self):
        # A title and the annex's mark passed for one, and were kept 90 days
        # and announced on Discord.
        for body in (b"# Informe de Silux x\nsilux-annex 1\n",
                     report().encode() + b"\n## Otra cosa\n\nalgo\n",
                     report().replace("\n## Inicio\n", "\n").encode()):
            with self.subTest(body=body[:40]):
                self.assertEqual(self.post(body)[0], 400)
        self.assertEqual(list(self.folder.rglob("*.md")), [])

    def test_a_fence_inside_the_annex(self):
        text = report()
        start = text.index("\nsilux-annex ")
        broken = text[:start] + "\n```\n" + text[start:]
        self.assertEqual(self.post(broken.encode())[0], 400)

    def test_a_gzip_cut_short_or_with_more_after_it(self):
        whole = gzip.compress(report().encode())
        for body in (whole[:-8], whole + b"more"):
            with self.subTest(size=len(body)):
                self.assertEqual(self.post(body, gzipped=False,
                                           headers={"Content-Encoding": "gzip"})[0], 400)

    def test_a_length_that_is_no_number(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1],
                                                timeout=10)
        connection.putrequest("POST", service.PATH)
        connection.putheader("X-Real-IP", "198.51.100.7")
        connection.putheader("Content-Length", "²")
        connection.endheaders()
        answer = connection.getresponse()
        answer.read()
        connection.close()
        self.assertEqual(answer.status, 411)

    def test_too_big_unpacked(self):
        # Within the size Nginx lets through, and past the limit once inflated.
        huge = report().encode() + b"x" * MAX_INFLATED
        self.assertEqual(self.post(huge)[0], 413)

    def test_too_big_as_sent(self):
        """Refused by the length it declares, before a byte of it is read.
        Sending the body too raced the service's answer and its closing
        with the client still writing: under load, a broken pipe."""
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1],
                                                timeout=10)
        connection.putrequest("POST", service.PATH)
        connection.putheader("Content-Type", "text/markdown; charset=utf-8")
        connection.putheader("X-Real-IP", "198.51.100.7")
        connection.putheader("Content-Length", str(MAX_AS_SENT + 1))
        connection.endheaders()
        answer = connection.getresponse()
        answer.read()
        connection.close()
        self.assertEqual(answer.status, 413)

    def test_other_paths_and_methods(self):
        self.assertEqual(self.post(b"", path="/")[0], 404)
        status, _answer, headers = self.post(b"", method="GET")
        self.assertEqual((status, headers.get("Allow")), (405, "POST"))


class TestTheCaps(ServiceTest):

    def test_five_an_hour_for_one_person(self):
        for n in range(PER_HOUR):
            self.assertEqual(self.post(variant(n))[0], 201)
        status, _answer, headers = self.post(variant(10))
        self.assertEqual(status, 429)
        self.assertEqual(int(headers["Retry-After"]), 3601)
        # Someone else, meanwhile, can.
        self.assertEqual(self.post(variant(11), address="203.0.113.9")[0], 201)
        self.clock.now += 3601
        self.assertEqual(self.post(variant(12))[0], 201)

    def test_twenty_a_day_for_one_person(self):
        # One an hour, so the hourly cap never stops them.
        self.clock.now = DAY_START + 60
        limits = service.Limits(self.clock)
        for _n in range(PER_DAY):
            limits.take("198.51.100.7")
            self.clock.now += 3601
        with self.assertRaises(service.Refused) as refused:
            limits.take("198.51.100.7")
        self.assertEqual(refused.exception.status, 429)
        self.assertEqual(refused.exception.retry_after,
                         int(DAY_START + 86400 - self.clock.now) + 1)

    def test_a_new_day_starts_over_with_a_new_key(self):
        limits = service.Limits(self.clock)
        for _n in range(PER_HOUR):
            limits.take("198.51.100.7")
        key = limits._key
        self.clock.now += 86400
        limits.take("198.51.100.7")
        self.assertNotEqual(limits._key, key)

    def test_two_hundred_a_day_in_all(self):
        limits = service.Limits(self.clock)
        # As many senders, from a range kept for documentation.
        for n in range(ALL_PER_DAY):
            limits.take(f"192.0.2.{n}")
        with self.assertRaises(service.Refused):
            limits.take("203.0.113.99")

    def test_an_ipv6_address_is_a_person_by_its_slash_64(self):
        # One machine is given 2^64 addresses: each wasn't a new person.
        limits = service.Limits(self.clock)
        for n in range(PER_HOUR):
            limits.take(f"2001:db8:1:2::{n + 1:x}")
        with self.assertRaises(service.Refused):
            limits.take("2001:db8:1:2:ffff::9")
        limits.take("2001:db8:1:3::1")

    def test_requests_are_counted_before_they_are_read(self):
        limits = service.Limits(self.clock)
        for _n in range(ATTEMPTS_PER_HOUR):
            limits.attempt("198.51.100.7")
        with self.assertRaises(service.Refused) as refused:
            limits.attempt("198.51.100.7")
        self.assertEqual(refused.exception.status, 429)
        self.assertLessEqual(refused.exception.retry_after, 3601)


class TestWithoutTheAddress(ServiceTest):
    """Nginx misconfigured: every sender would be one person."""

    def test_says_so_and_keeps_nothing(self):
        for address in (None, ""):
            with self.subTest(address=address):
                with mock.patch("sys.stderr", new_callable=io.StringIO) as said:
                    status, _answer, _headers = self.post(report().encode(), address=address)
                self.assertEqual(status, 500)
                self.assertIn("X-Real-IP", said.getvalue())
        self.assertEqual(list(self.folder.rglob("*.md")), [])
        time.sleep(0.3)
        self.assertEqual(self.posts, [])


class TestTheSameReportAgain(ServiceTest):

    def test_gets_the_first_number_and_nothing_more(self):
        sent = report().encode()
        first = self.post(sent)[1]["id"]
        self.wait_for_posts()
        # Sent again, unzipped this time, and from elsewhere.
        status, answer, _headers = self.post(sent, gzipped=False, address="203.0.113.9")
        self.assertEqual((status, answer["id"]), (201, first))
        time.sleep(0.3)
        self.assertEqual(len(self.posts), 1)
        self.assertEqual([p.name for p in self.folder.rglob("*.md")], [f"{first}.md"])

    def test_a_day_later_it_is_a_new_one(self):
        first = self.post(report().encode())[1]["id"]
        self.clock.now += 24 * 3600
        second = self.post(report().encode())[1]["id"]
        self.assertNotEqual(first, second)
        self.assertEqual(len(list(self.folder.rglob("*.md"))), 2)

    def test_does_not_count_against_the_cap(self):
        sent = report().encode()
        for _n in range(PER_HOUR + 2):
            self.assertEqual(self.post(sent)[0], 201)
        for n in range(PER_HOUR - 1):
            self.assertEqual(self.post(variant(n))[0], 201)

    def test_its_fingerprint_is_written_nowhere(self):
        sent = report().encode()
        digest = hashlib.sha256(sent)
        self.post(sent)
        self.post(sent)
        for path in self.folder.rglob("*"):
            if path.is_file() and path.suffix != ".md":
                data = path.read_bytes()
                self.assertNotIn(digest.hexdigest().encode(), data, path)
                self.assertNotIn(digest.digest(), data, path)


class TestTheDisk(ServiceTest):

    def test_full_says_so(self):
        full = mock.patch.object(service.shutil, "disk_usage",
                                 return_value=mock.Mock(free=service.MIN_FREE - 1))
        with full:
            self.assertEqual(self.post(report().encode())[0], 503)

    def test_the_folder_has_a_cap_of_its_own(self):
        # It is on the system's disk: 2 GB of reports and no more.
        with mock.patch.object(service.Store, "_used", return_value=MAX_FOLDER):
            self.assertEqual(self.post(report().encode())[0], 503)

    def test_a_number_is_new_on_every_day_kept(self):
        # «traer informes» goes by the number: one taken on another day
        # would never be fetched.
        taken = self.folder / "2026-11-01" / "ABCD.md"
        taken.parent.mkdir()
        taken.write_text("x")
        draws = iter("ABCD" + "EFGH")
        with mock.patch.object(service.secrets, "choice", lambda _alphabet: next(draws)):
            self.assertEqual(self.post(report().encode())[1]["id"], "EFGH")

    def test_the_old_days_go_with_no_report_arriving(self):
        old = self.folder / "2026-08-01"
        old.mkdir()
        (old / "ABCD.md").write_text("x")
        stop = service.threading.Event()
        stop.set()
        service.sweeping(self.server.RequestHandlerClass.store, stop)
        self.assertFalse(old.exists())

    def test_a_request_has_a_time_to_end(self):
        self.assertEqual(self.server.RequestHandlerClass.timeout, 30)

    def test_older_than_ninety_days_go(self):
        old = self.folder / "2026-08-01"
        fetched = self.folder / "traidos" / "2026-08-02"
        recent = self.folder / "2026-11-01"
        for folder in (old, fetched, recent):
            folder.mkdir(parents=True)
            (folder / "ABCD.md").write_text("x")
        self.assertEqual(self.post(report().encode())[0], 201)
        self.assertFalse(old.exists())
        self.assertFalse(fetched.exists())
        self.assertTrue(recent.exists())


if __name__ == "__main__":
    unittest.main()
