"""`--send` from the terminal (`silux.report_send`, `cli.send`), as
seguridad-servidores.md 3.1 to 3.7 asks: what goes is what was written and
shown, a file of the person's is checked whole before anything of it is
shown or sent, only a «y» or «yes» at a terminal sends, and the upload's
child starts from `/` with a clean environment."""

import gzip
import io
import os
import pathlib
import pty
import stat
import tempfile
import unittest
from unittest import mock

from silux import annex, cli, report, report_send, report_upload
from silux.i18n import _
from silux.report_send import SendError
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_report_server import service, short_report

DUMP = EQUIPOS / "7800x3d"


def _server_takes(text: str) -> bool:
    try:
        service.read_report(gzip.compress(text.encode()), "gzip")
    except service.Refused:
        return False
    return True


class TestTheSameReportsAsTheServer(unittest.TestCase):
    """What the client checks before sending is what the server takes: a
    report it refuses never leaves, and one it takes isn't held back."""

    def test_what_is_not_a_whole_report(self):
        text = short_report(DUMP)
        for name, broken in (
                ("no title", text.replace("# Informe de Silux", "# Informe", 1)),
                ("no annex", text[:text.rindex("\n## Anexo")] + "\n"),
                ("cut", text[:len(text) // 2]),
                ("no last page", text.replace("\n## Diagnóstico\n", "\n## Otra\n")),
                ("something after the annex", text + "\nmás\n"),
                ("anything", "# Informe de Silux 2026.12.16\n\nhola\n")):
            with self.subTest(name=name):
                self.assertFalse(report_send.is_report(broken))
                self.assertFalse(_server_takes(broken))


def _the_server_and_the_client_agree(self, folder):
    """Every dump's short report, in both languages, with its annex and
    with the line saying why it has none."""
    for language in ("es", "en"):
        for block in (True, False):
            with self.subTest(language=language, block=block):
                text = short_report(folder, language, block)
                self.assertTrue(_server_takes(text))
                self.assertTrue(report_send.is_report(text))


per_dump(TestTheSameReportsAsTheServer, "the_server_and_the_client_agree",
         _the_server_and_the_client_agree)


class TestAFileOfTheirs(unittest.TestCase):
    """`--send FILE`: checked whole before anything of it goes out."""

    def test_a_report_made_with_identifiers_is_not_sent(self):
        with_names = report.build(shared_snapshot(DUMP), anonymous=False)
        with_names = with_names.rstrip("\n") + "\n" + annex.section(annex.to_text(DUMP), None)
        self.assertIn("silux-pc", with_names)
        with self.assertRaises(SendError) as refused:
            report_send.check(with_names.encode(), identifiers={})
        self.assertEqual(refused.exception.code, "notanonymous")

    def test_what_identifies_this_machine_is_not_sent(self):
        # The anonymous report of a machine someone named after its board:
        # this machine's names are looked for in the whole text.
        text = short_report(DUMP)
        name = shared_snapshot(DUMP).board.name
        self.assertIn(name, text)
        with self.assertRaises(SendError) as refused:
            report_send.check(text.encode(), identifiers={name: "el nombre de este equipo"})
        self.assertEqual(refused.exception.code, "identifiers")
        self.assertEqual(report_send.check(text.encode(), identifiers={}), text)

    def test_too_big_or_not_text(self):
        for data, code in ((b"x" * (report_send.MAX_BYTES + 1), "toolarge"),
                           (b"# Informe de Silux \xff\xfe", "notutf8"),
                           (b"root:x:0:0:root:/root:/bin/bash\n", "notreport")):
            with self.subTest(code=code), self.assertRaises(SendError) as refused:
                report_send.check(data, identifiers={})
            self.assertEqual(refused.exception.code, code)

    def test_only_a_regular_file_is_read(self):
        fifo = pathlib.Path(tempfile.mkdtemp(prefix="silux-send-")) / "fifo"
        self.addCleanup(_remove, fifo.parent)
        os.mkfifo(fifo)
        for path in (pathlib.Path("/dev/zero"), fifo):
            with self.subTest(path=path.name), self.assertRaises(SendError) as refused:
                report_send.read(path)
            self.assertEqual(refused.exception.code, "notreport")

    def test_a_full_report_says_it_is_anonymous(self):
        from silux.ui import full_report
        from tests.test_report_server import report as full

        self.assertTrue(report_send.check(full().encode(), identifiers={}))
        named = full_report.build(shared_snapshot(DUMP), anonymous=False)
        named = named.rstrip("\n") + "\n" + annex.section(annex.to_text(DUMP), None)
        with self.assertRaises(SendError) as refused:
            report_send.check(named.encode(), identifiers={})
        self.assertEqual(refused.exception.code, "notanonymous")

    def test_what_it_checks_is_what_the_server_checks(self):
        self.assertEqual(report_send.MAX_BYTES, service.MAX_REPORT)
        for name in ("TITLES", "SECTIONS", "ANNEX_HEADINGS", "ANNEX_OPENS"):
            with self.subTest(name=name):
                self.assertEqual(getattr(report_send, name), getattr(service, name))
        for name in ("ANNEX_CLOSES", "ANNEX_MISSING"):
            with self.subTest(name=name):
                self.assertEqual(getattr(report_send, name).pattern,
                                 getattr(service, name).pattern)


class TestTheFileItWrites(unittest.TestCase):

    def setUp(self):
        self.cache = tempfile.mkdtemp(prefix="silux-send-")
        self.addCleanup(_remove, self.cache)

    def test_private_and_a_new_name_each_time(self):
        folder = report_send.private_folder(self.cache)
        self.assertEqual(stat.S_IMODE(os.stat(folder).st_mode), 0o700)
        first, data = report_send.write("uno", folder)
        second, _data = report_send.write("uno", folder)
        self.assertNotEqual(first, second)
        self.assertEqual(stat.S_IMODE(os.stat(first).st_mode), 0o600)
        self.assertEqual(first.read_bytes(), data)

    def test_a_folder_others_can_enter_or_a_link_is_refused(self):
        (pathlib.Path(self.cache) / "silux").mkdir()
        open_one = pathlib.Path(self.cache) / "silux" / "send"
        open_one.mkdir(mode=0o755)
        os.chmod(open_one, 0o755)
        with self.assertRaises(SendError):
            report_send.private_folder(self.cache)
        open_one.rmdir()
        elsewhere = tempfile.mkdtemp(prefix="silux-send-elsewhere-")
        self.addCleanup(_remove, elsewhere)
        os.chmod(elsewhere, 0o700)
        open_one.symlink_to(elsewhere)
        with self.assertRaises(SendError):
            report_send.private_folder(self.cache)

    @unittest.skipIf(os.geteuid() == 0, "root writes anywhere")
    def test_a_folder_it_cant_write_says_so(self):
        folder = report_send.private_folder(self.cache)
        os.chmod(folder, 0o500)
        self.addCleanup(os.chmod, folder, 0o700)
        with self.assertRaises(SendError) as refused:
            report_send.write("uno", folder)
        self.assertEqual(refused.exception.code, "write")

    def test_a_relative_cache_folder_is_ignored(self):
        home = tempfile.mkdtemp(prefix="silux-send-home-")
        self.addCleanup(_remove, home)
        with mock.patch.dict(os.environ, {"HOME": home, "XDG_CACHE_HOME": "relativa"}):
            self.assertEqual(report_send.private_folder(),
                             pathlib.Path(home) / ".cache" / "silux" / "send")

    def test_changed_after_it_was_shown(self):
        path, data = report_send.write("el informe", report_send.private_folder(self.cache))
        self.assertTrue(report_send.unchanged(path, data))
        path.write_text("el informe, retocado")
        self.assertFalse(report_send.unchanged(path, data))


class TestTheQuestion(unittest.TestCase):
    """Only «y» or «yes» at a terminal send."""

    def _answer(self, typed: bytes) -> tuple[bool, str]:
        main, side = pty.openpty()
        self.addCleanup(os.close, main)
        stdin = os.fdopen(side, "r")
        self.addCleanup(stdin.close)
        if not typed.endswith(b"\n"):
            # The end of the input, as Ctrl+D gives it.
            typed += b"\x04"
        errors = io.StringIO()
        done = _answer_when_asked(main, typed, errors, "¿Enviarlo? [y/N] ")
        self.addCleanup(done.set)
        return report_send.ask("¿Enviarlo? [y/N] ", stdin, errors), errors.getvalue()

    def test_yes_and_only_yes(self):
        for typed, sends in ((b"y\n", True), (b"yes\n", True), (b"YES\n", True),
                             (b"\n", False), (b"n\n", False), (b"si\n", False),
                             (b"yy\n", False), (b"", False)):
            with self.subTest(typed=typed):
                sent, asked = self._answer(typed)
                self.assertIs(sent, sends)
                self.assertEqual(asked, "¿Enviarlo? [y/N] ")

    def test_without_a_terminal_it_doesnt_ask(self):
        reading, writing = os.pipe()
        os.write(writing, b"y\n")
        os.close(writing)
        with os.fdopen(reading, "r") as piped:
            errors = io.StringIO()
            self.assertFalse(report_send.ask("¿Enviarlo? [y/N] ", piped, errors))
        self.assertEqual(errors.getvalue(), "")

    def test_what_was_typed_before_the_question_doesnt_answer_it(self):
        """A «y» typed while the report was being made, meant for
        something else, would send it unseen."""
        import threading

        main, side = pty.openpty()
        self.addCleanup(os.close, main)
        stdin = os.fdopen(side, "r")
        self.addCleanup(stdin.close)
        os.write(main, b"y\n")
        # After the question, the end of the input.
        threading.Timer(0.5, os.write, (main, b"\x04")).start()
        self.assertFalse(report_send.ask("¿Enviarlo? [y/N] ", stdin, io.StringIO()))

    def test_ctrl_c_or_bytes_that_arent_text_say_no(self):
        class Interrupted(io.StringIO):
            def isatty(self):
                return True

            def readline(self, *_args):
                raise KeyboardInterrupt

        self.assertFalse(report_send.ask("¿Enviarlo? [y/N] ", Interrupted(), io.StringIO()))
        sent, _asked = self._answer(b"\xff\n")
        self.assertFalse(sent)


class _Collector:
    def __init__(self):
        self.elevated = False

    def request_elevation(self):
        self.elevated = True

    def sample(self):
        return shared_snapshot(DUMP)


class TestSendFromTheTerminal(unittest.TestCase):

    def setUp(self):
        self.cache = tempfile.mkdtemp(prefix="silux-send-")
        self.addCleanup(_remove, self.cache)
        for patch in (mock.patch.dict(os.environ, {"XDG_CACHE_HOME": self.cache}),
                      mock.patch.object(annex, "of_this_machine",
                                        return_value=(annex.to_text(DUMP), None)),
                      mock.patch("silux.privacidad.of_this_machine", return_value={})):
            patch.start()
            self.addCleanup(patch.stop)
        self.sent: list[str] = []

    def _upload(self, text: str) -> str:
        self.sent.append(text)
        return "7F3K"

    def _run(self, argv, typed=b"y\n", upload=None):
        main, side = pty.openpty()
        stdin = os.fdopen(side, "r")
        out, errors = io.StringIO(), io.StringIO()
        done = _answer_when_asked(main, typed, errors, _("cli.send.question"))
        try:
            with mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", out), \
                    mock.patch("sys.stderr", errors):
                code = cli.send(cli.build_parser().parse_args(argv), _Collector,
                                upload or self._upload)
        finally:
            done.set()
            stdin.close()
            os.close(main)
        return code, out.getvalue(), errors.getvalue()

    def _written(self) -> list:
        return sorted((pathlib.Path(self.cache) / "silux" / "send").glob("report-*.md"))

    def test_what_was_written_is_what_goes_and_then_it_goes(self):
        written = []
        real_write = report_send.write

        def write(text, folder):
            written.append(real_write(text, folder))
            return written[-1]

        with mock.patch.object(report_send, "write", write):
            code, out, errors = self._run(["--send", "--short"])
        self.assertEqual(code, 0, errors)
        path, data = written[0]
        self.assertEqual([text.encode() for text in self.sent], [data])
        self.assertTrue(_server_takes(self.sent[0]))
        self.assertIn(_("cli.send.sent").format(id="7F3K"), out)
        self.assertIn(path.name, errors)
        # Sent, Silux's own copy goes.
        self.assertEqual(self._written(), [])

    def test_no_means_nothing_goes_and_the_file_stays(self):
        code, _out, errors = self._run(["--send", "--short"], typed=b"n\n")
        self.assertEqual((code, self.sent), (1, []))
        self.assertEqual(len(self._written()), 1)
        self.assertIn(self._written()[0].name, errors)

    def test_changed_after_it_was_shown_nothing_goes(self):
        real_ask = report_send.ask

        def ask(question, stdin, stderr):
            self._written()[0].write_text("retocado")
            return real_ask(question, stdin, stderr)

        with mock.patch.object(report_send, "ask", ask):
            code, _out, errors = self._run(["--send", "--short"])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn("--send ", errors)

    def test_without_a_terminal_nothing_is_made(self):
        made = []
        with mock.patch("sys.stdin", io.StringIO("y\n")), mock.patch("sys.stderr", io.StringIO()):
            code = cli.send(cli.build_parser().parse_args(["--send"]),
                            lambda: made.append(1), self._upload)
        self.assertEqual((code, made, self.sent), (1, [], []))

    def test_as_root_only_from_a_folder_of_root_s(self):
        # It refused as root until the environment was Silux's own. Now it
        # goes as for the user, and the folder the report is written to must
        # be root's: this one, the test's user's, isn't.
        with mock.patch("os.geteuid", return_value=0):
            code, _out, errors = self._run(["--send", "--short"])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn(_("cli.send.err.folder").split("(")[0], errors)

    def test_with_a_pipe_for_input_nothing_is_made(self):
        reading, writing = os.pipe()
        os.write(writing, b"y\n")
        os.close(writing)
        made = []
        with os.fdopen(reading, "r") as piped, mock.patch("sys.stdin", piped), \
                mock.patch("sys.stderr", io.StringIO()) as errors:
            code = cli.send(cli.build_parser().parse_args(["--send"]),
                            lambda: made.append(1), self._upload)
        self.assertEqual((code, made, self.sent), (1, [], []))
        self.assertIn(_("cli.send.noterminal"), errors.getvalue())

    def test_ctrl_c_while_sending_says_it_may_have_arrived_and_keeps_it(self):
        def interrupted(_text):
            raise KeyboardInterrupt

        code, _out, errors = self._run(["--send", "--short"], upload=interrupted)
        self.assertEqual(code, 130)
        self.assertEqual(len(self._written()), 1)
        self.assertIn("--send ", errors)

    def test_what_the_server_would_refuse_again_isnt_offered_again(self):
        from silux.updates import UpdateError

        def refused(_text):
            raise UpdateError("rejected", "400")

        code, _out, errors = self._run(["--send", "--short"], upload=refused)
        self.assertEqual(code, 1)
        self.assertNotIn("--send ", errors)
        self.assertEqual(len(self._written()), 1)

    def test_a_report_of_theirs_with_identifiers_is_refused(self):
        theirs = pathlib.Path(self.cache) / "with-names.md"
        named = report.build(shared_snapshot(DUMP), anonymous=False)
        theirs.write_text(named.rstrip("\n") + "\n" + annex.section(annex.to_text(DUMP), None))
        code, out, errors = self._run(["--send", str(theirs)])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn(_("cli.send.err.notanonymous"), errors)
        self.assertNotIn("silux-pc", out + errors)

    def test_its_own_report_with_something_of_this_machine_goes_nowhere(self):
        board = shared_snapshot(DUMP).board.name
        with mock.patch("silux.privacidad.of_this_machine", return_value={board: "x"}):
            code, _out, errors = self._run(["--send", "--short"])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn(_("cli.send.err.leak"), errors)
        self.assertEqual(self._written(), [])

    def test_its_own_report_that_isnt_one_says_so_and_not_that_file(self):
        # The dumper's last line, too long for the line saying why there's
        # no annex: the server would refuse it.
        with mock.patch.object(annex, "of_this_machine", return_value=(None, "x" * 3000)):
            code, _out, errors = self._run(["--send", "--short"])
        self.assertEqual((code, self.sent), (1, []))
        self.assertIn(_("cli.send.err.own").format(code="notreport"), errors)
        self.assertEqual(self._written(), [])

    def test_it_goes_alone(self):
        for other in (["--json"], ["--report", "x.md"], ["--with-identifiers"], ["--watch"]):
            with self.subTest(other=other):
                code, _out, errors = self._run(["--send", *other])
                self.assertEqual((code, self.sent), (2, []))
                self.assertIn(other[0], errors)

    def test_a_file_that_isnt_a_report_shows_nothing_of_itself(self):
        secret = pathlib.Path(self.cache) / "secret.txt"
        secret.write_text("root:$6$salt$hash:19000::::::\n")
        code, out, errors = self._run(["--send", str(secret)])
        self.assertEqual((code, self.sent), (1, []))
        self.assertNotIn("$6$", out + errors)
        self.assertIn(_("cli.send.err.notreport"), errors)

    def test_a_file_of_theirs_goes_as_it_is_and_stays(self):
        theirs = pathlib.Path(self.cache) / "mine.md"
        theirs.write_text(short_report(DUMP))
        code, _out, errors = self._run(["--send", str(theirs)])
        self.assertEqual(code, 0, errors)
        self.assertEqual(self.sent, [theirs.read_text()])
        self.assertTrue(theirs.exists())

    def test_a_failure_says_only_why_and_keeps_it(self):
        from silux.updates import UpdateError

        def fails(_text):
            raise UpdateError("http", "\x1b]0;owned\x07 the server's words", status=502)

        code, out, errors = self._run(["--send", "--short"], upload=fails)
        self.assertEqual(code, 1)
        self.assertNotIn("owned", out + errors)
        self.assertIn("502", errors)
        self.assertEqual(len(self._written()), 1)

    def test_sent_says_its_number_is_for_discord(self):
        # As the window's «Enviar» does: the number is what to mention on
        # Discord, so the terminal says so too.
        from silux import i18n

        before = i18n.current()
        i18n.set_language("en")
        try:
            for key in ("cli.send.sent", "cli.send.sent.file"):
                with self.subTest(key=key):
                    said = _(key).format(id="7F3K")
                    self.assertIn("report number is 7F3K", said)
                    self.assertIn("Discord", said)
        finally:
            i18n.set_language(before)


class TestTheUploadsChild(unittest.TestCase):
    """It opens the network: from `/`, and with nothing of the caller's
    environment but what `childrun.CLEAN_KEEPS` names."""

    def test_from_the_root_with_a_clean_environment(self):
        from silux import childrun

        seen = {}

        class Child:
            def __init__(self, command, **kwargs):
                seen.update(kwargs)
                raise OSError("not started")

        caller = {"PYTHONPATH": "/tmp/evil", "LD_PRELOAD": "/tmp/evil.so",
                  "SSLKEYLOGFILE": "/tmp/keys", "PATH": "/usr/bin", "LANG": "es_ES.UTF-8"}
        with mock.patch.dict(os.environ, caller), mock.patch("subprocess.Popen", Child):
            with self.assertRaises(Exception):
                report_upload.upload_in_child("# Informe de Silux")
        self.assertEqual(seen["cwd"], "/")
        self.assertNotIn("LD_PRELOAD", seen["env"])
        self.assertNotIn("SSLKEYLOGFILE", seen["env"])
        self.assertNotIn("/tmp/evil", seen["env"]["PYTHONPATH"])
        self.assertEqual(seen["env"]["LANG"], "es_ES.UTF-8")
        self.assertTrue(set(seen["env"]) <= set(childrun.CLEAN_KEEPS) | {"PYTHONPATH",
                                                                          "PYTHON_COLORS"})


def _answer_when_asked(main: int, typed: bytes, errors: io.StringIO, question: str):
    """Types `typed` on the terminal once `question` is on the standard
    error, as a person answers: what was typed before it doesn't count.
    Gives up when the returned event is set (nothing was asked)."""
    import threading
    import time

    done = threading.Event()

    def answer():
        deadline = time.monotonic() + 60
        while not done.is_set() and time.monotonic() < deadline:
            if question in errors.getvalue():
                os.write(main, typed)
                return
            time.sleep(0.01)

    threading.Thread(target=answer, daemon=True).start()
    return done


def _remove(folder):
    import shutil

    shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
