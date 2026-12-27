"""The icon before the title of a section inside a page.

It says what the section is about: one subject has the same icon on every
page, and none of these pages has a title without one. On a page, no
two are taken for each other at the size they are drawn. An icon only takes
room from its title's line: what is under it stays where it was, and it is
drawn in the theme's grey.
"""

import dataclasses
import itertools
import re
import unittest

from PySide6.QtWidgets import QApplication

from silux.i18n import _
from silux.ui import icons, theme
from silux.ui.widgets import Card
from tests import pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

# Every title of these pages by its subject. «What it is doing now» is one
# subject, the card's and the system's.
TITLES = {
    "nav.cpu": {
        "cpu.card.cores": "topic.cores", "cpu.card.energy": "topic.power",
        "cpu.card.heat": "topic.power",
        "cpu.card.processor": "nav.cpu", "cpu.card.clocks": "topic.clocks",
        "cpu.card.cache": "nav.caches", "cpu.card.features": "topic.instructions"},
    "nav.caches": {
        "caches.card.map": "topic.shared", "caches.card.detail": "nav.caches"},
    "nav.board": {
        "nav.board": "nav.board", "board.card.pci": "topic.pcie",
        "storage.field.firmware": "topic.firmware", "board.field.chipset": "topic.chipset",
        "board.card.system": "topic.machine", "board.card.platform": "topic.platform"},
    "nav.memory": {
        "memory.module.n": "nav.memory", "memory.card.timings": "topic.timings",
        "memory.card.lasttest": "nav.benchmark", "memory.card.traffic": "topic.traffic"},
    "nav.graphics": {
        "gpu.card.now": "nav.sensors", "gpu.card.card": "dev.gpu",
        "gpu.card.vram": "nav.memory", "gpu.card.clocks": "topic.clocks",
        "gpu.card.sensors": "topic.power", "gpu.card.codecs": "dev.video",
        "gpu.card.apis": "topic.3d", "gpu.card.displays": "dev.monitor",
        "gpu.card.engines": "topic.engines"},
    "nav.storage": {
        "storage.card.disks": "nav.storage", "storage.card.parts": "topic.partitions"},
    "nav.network": {"net.card.traffic": "topic.traffic", "net.card.virtual": "topic.virtual"},
    "nav.system": {
        "sys.card.os": "nav.system", "sys.card.kernel": "topic.kernel",
        "sys.card.activity": "nav.sensors", "sys.card.kernelerrors": "topic.errors",
        "sys.card.security": "topic.security", "sys.card.swap": "topic.swap",
        "sys.card.kernelharmless": "topic.kernel", "sys.card.boot": "topic.boot"},
    "nav.devices": {
        "dev.card.usb": "dev.usb", "dev.card.sound": "dev.sound",
        "dev.card.cameras": "dev.camera", "dev.card.bluetooth": "dev.bluetooth",
        "dev.card.nodriver": "topic.nodriver"},
}
# What the rows of a page's tables carry, under those titles.
ROWS = {
    "nav.board": ("dev.gpu", "drive.nvme", "dev.storage", "net.ethernet", "net.wired",
                  "net.wifi", "dev.usb", "dev.sound"),
    "nav.graphics": ("dev.panel",),
    "nav.storage": ("drive.nvme", "drive.ssd", "drive.hdd"),
    "nav.network": ("net.ethernet", "net.wired", "net.wifi"),
}


def _titled(page) -> list:
    """The page's titled sections, those not in sight too."""
    return [card for card in page.findChildren(Card) if card._title_label is not None]


def _things(section: str, page) -> set:
    """The cards called as a drive or an interface, not as a subject."""
    if section == "nav.storage":
        return set(page._cards.values())
    if section == "nav.network":
        return {card for group in page._groups.values() for card in group.values()}
    return set()


def _mark(card):
    return card.kind_mark.kind if card.kind_mark is not None else None


def _ink(kind: str, side: int) -> list:
    """How much of each pixel the icon paints."""
    image = icons.kind_image(kind, "#ffffff", side)
    return [image.pixelColor(x, y).alpha() for y in range(side) for x in range(side)]


def _difference(one: list, other: list) -> float:
    """From 0, the same drawing, to 1, no pixel in common."""
    return (sum(abs(a - b) for a, b in zip(one, other))
            / sum(max(a, b) for a, b in zip(one, other)))


class TestTitleIcons(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        qt.app()

    def test_each_title_has_its_subject_s(self):
        """A desktop with a dedicated card and kernel errors, and a branded
        laptop with its modules, its memory's traffic and its engines read."""
        seen = set()
        for dump in ("5800x3d", "core-ultra5-225h"):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / dump)) as window:
                for section, titles in TITLES.items():
                    self.assertTrue(window.select_section(section))
                    QApplication.processEvents()
                    page = window.stack.currentWidget()
                    patterns = {key: re.escape(_(key)).replace(re.escape("{n}"), r"\d+")
                                for key in titles}
                    things = _things(section, page)
                    for card in _titled(page):
                        if card in things:
                            continue
                        text = card._title_label.text()
                        key = next((k for k, p in patterns.items() if re.fullmatch(p, text)), None)
                        with self.subTest(dump=dump, section=section, title=text):
                            self.assertIsNotNone(key, "a title with no subject decided")
                            self.assertEqual(_mark(card), titles[key])
                            seen.add((section, key))
        self.assertEqual(seen, {(section, key) for section, titles in TITLES.items()
                                for key in titles})

    def test_none_is_taken_for_another_on_its_page(self):
        """At 16 pixels, about a title's size in the normal letter. A graphics
        card without its fan (0.31) and a square in a square beside the
        board's (0.33) were."""
        for section, titles in TITLES.items():
            kinds = sorted(set(titles.values()))
            pairs = [*itertools.combinations(kinds, 2),
                     *((kind, row) for kind in kinds for row in ROWS.get(section, ()))]
            for one, other in pairs:
                # The same drawing under another name says the same.
                if icons.KINDS[one] == icons.KINDS[other]:
                    continue
                with self.subTest(section=section, one=one, other=other):
                    self.assertGreater(_difference(_ink(one, 16), _ink(other, 16)), 0.38)

    def test_what_is_under_a_title_doesnt_move(self):
        """No subject's title takes one more line for its icon, nor a taller
        one: the largest letter in the narrowest window, in both languages
        and in the normal and the roomiest layout."""
        checked = 0
        for language, density in itertools.product(("es", "en"), ("normal", "spacious")):
            with pantalla.Ventana(shared_snapshot(EQUIPOS / "core-ultra5-225h")) as window:
                window._on_preferences(dataclasses.replace(
                    window.prefs, language=language, density=density, font_scale="máximo"))
                window.resize(640, 680)
                for section in TITLES:
                    window.select_section(section)
                    for _round in range(3):
                        QApplication.processEvents()
                    page = window.stack.currentWidget()
                    things = _things(section, page)
                    for card in _titled(page):
                        if card in things or not card.isVisible():
                            continue
                        label, mark = card._title_label, card.kind_mark
                        whole = card.width() - 2 * theme.METRICS.card_pad_h
                        with self.subTest(language=language, density=density, title=label.text()):
                            self.assertLess(label.width(), whole)
                            self.assertEqual(label.heightForWidth(label.width()),
                                             label.heightForWidth(whole))
                            self.assertLessEqual(mark.height(), label.height())
                            checked += 1
        self.assertGreater(checked, 80)

    def test_it_follows_the_theme(self):
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            window.select_section("nav.cpu")
            painted = {}
            for name in ("dark", "light", "dark"):
                window._on_preferences(dataclasses.replace(window.prefs, theme=name))
                for _round in range(3):
                    QApplication.processEvents()
                grey = window._palette.q("muted")
                card = window.stack.currentWidget().energy_card
                shown = card.kind_mark.grab().toImage()
                pixels = {shown.pixelColor(x, y).rgb()
                          for y in range(shown.height()) for x in range(shown.width())}
                with self.subTest(theme=name):
                    self.assertIn(grey.rgb(), pixels)
                painted[name] = grey.rgb()
            self.assertNotEqual(painted["dark"], painted["light"])


def _each_dump(self, folder):
    """No title in sight without its icon, whatever the machine has: a pen
    drive, a modem, a virtual machine's card, the virtual interfaces."""
    with pantalla.Ventana(shared_snapshot(folder)) as window:
        for section in TITLES:
            self.assertTrue(window.select_section(section))
            page = window.stack.currentWidget()
            if section == "nav.network" and page._virtuales:
                page.virtual_toggle.click()
                self.assertTrue(page._virtuales_abiertas)
            QApplication.processEvents()
            for card in _titled(page):
                if card.isVisible():
                    with self.subTest(section=section, title=card._title_label.text()):
                        self.assertIn(_mark(card), icons.KINDS)
                        self.assertTrue(card.kind_mark.isVisible())


per_dump(TestTitleIcons, "no_title_without_one", _each_dump)


if __name__ == "__main__":
    unittest.main()
