"""The terminal's dump has the window's pages: board, memory, storage,
network, devices, battery and system, as well as the processor, caches,
graphics and sensors.

It had four, and the help promised «all the hardware» and `--only` for any
section (`silux --only cpu,memory` said memory isn't shown). Each section
shows what its page shows, with the window's words; what the machine
doesn't have isn't a row of dashes or a Python value.
"""

import re
import unittest

from silux import cli, i18n
from silux.i18n import _
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

PLAIN = cli.Style(enabled=False)
# A value written as Python would: a tuple, a None, a bare object.
PYTHON = re.compile(r"\(\s*'|\bNone\b|<[a-z_.]+ object")


class TestTheSections(unittest.TestCase):

    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.current())
        i18n.set_language(i18n.TERMINAL)

    def test_the_dump_has_the_window_s_pages(self):
        # All but Home, which sums up the rest, and the benchmarks, which
        # aren't in a reading.
        self.assertEqual(set(cli.DUMP_SECTIONS),
                         set(cli.SECTIONS) - {"home", "benchmark"})

    def test_each_with_the_window_s_words(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-8350u")
        for section, words in (
                ("board", (_("storage.field.firmware"), _("board.field.chipset"))),
                ("memory", (_("sys.mem.available"),)),
                ("storage", (_("storage.field.trim"),)),
                ("network", (_("net.field.mac"), _("net.card.virtual"))),
                ("devices", (_("dev.card.usb"), _("dev.card.sound"))),
                ("battery", (_("bat.health"),)),
                ("system", (_("sys.kernel.name"), _("sys.field.uptime")))):
            text = cli.dump(snapshot, PLAIN, [section])
            for word in words:
                with self.subTest(section=section, word=word):
                    self.assertIn(word, text)

    def test_a_section_the_machine_has_nothing_for_is_empty(self):
        # A desktop: no battery, and nothing said for it.
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        self.assertFalse(snapshot.batteries)
        self.assertEqual(cli.dump(snapshot, PLAIN, ["battery"]).strip(), "")


def _every_section(self, folder):
    """Every section on this dump: no row without a value, and no value as
    Python writes it."""
    i18n.set_language(i18n.TERMINAL)
    snapshot = shared_snapshot(folder)
    for section in cli.DUMP_SECTIONS:
        text = cli.dump(snapshot, PLAIN, [section])
        with self.subTest(section=section):
            self.assertIsNone(PYTHON.search(text), text)
            if section in ("cpu", "caches", "graphics", "sensors"):
                # Graphics' «Codecs» heads its list with no value of its own.
                continue
            for line in text.splitlines():
                # A label with nothing after it.
                self.assertFalse(re.fullmatch(r"  \S.*?\s{2,}", line), repr(line))


class TestOnEveryDump(unittest.TestCase):
    def tearDown(self):
        i18n.set_language(i18n.TERMINAL)


per_dump(TestOnEveryDump, "every_section", _every_section)


if __name__ == "__main__":
    unittest.main()
