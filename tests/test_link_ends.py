"""Why a wired link is slower than its card: what each end of the cable
offers, in the window, the terminal, the JSON and the report."""

import dataclasses
import unittest

from silux import cli, render, report
from silux.i18n import _, in_spanish
from tests import pantalla, qt, screens
from tests.test_equipos import EQUIPOS, shared_snapshot

# (link, card, this end, other end, twisted pair) and what holds it back.
CASES = (
    ((1000, 2500, 2500, 1000, True), "partner"),
    ((100, 1000, 1000, 100, True), "partner"),
    # Both held at the same speed: raising this end's alone changes nothing.
    ((1000, 2500, 1000, 1000, True), "partner"),
    ((1000, 2500, 1000, 2500, True), "local"),
    ((100, 1000, 100, None, True), "local"),
    ((100, 1000, 1000, 1000, True), "cable"),
    ((1000, 10000, 10000, 2500, True), "cable"),
    # Over fibre no cable is to be blamed.
    ((1000, 10000, 10000, 10000, False), None),
    # At full speed there is nothing to explain, nor without the other end.
    ((2500, 2500, 2500, 2500, True), None),
    ((100, 1000, 1000, None, True), None),
    ((None, None, None, None, False), None),
)


def interface(case):
    speed, card, offered, partner, twisted = case
    base = next(i for i in shared_snapshot(EQUIPOS / "5800x3d").network if i.name == "enp6s0")
    return dataclasses.replace(base, speed_mbps=speed, card_max_mbps=card,
                               offered_max_mbps=offered, partner_max_mbps=partner,
                               twisted_pair=twisted)


def snapshot(case):
    base = shared_snapshot(EQUIPOS / "5800x3d")
    return dataclasses.replace(base, network=tuple(
        interface(case) if i.name == "enp6s0" else i for i in base.network))


class TestWhy(unittest.TestCase):

    def test_what_holds_it_back(self):
        for case, why in CASES:
            with self.subTest(case=case):
                self.assertEqual(interface(case).slowed_by, why)
                self.assertEqual(render.link_slowed(interface(case)) is None, why is None)

    def test_the_speeds_it_names(self):
        said = render.link_slowed(interface((1000, 10000, 10000, 2500, True)), in_spanish)
        self.assertIn("ofrecen 2.5 Gb/s, pero el enlace va a 1 Gb/s", said)


class TestWhereItIsSaid(unittest.TestCase):

    def test_the_reference_of_a_machine_at_full_speed(self):
        page = screens.section("5800x3d", "Red")
        self.assertIn("- Máximo de la tarjeta: 2.5 Gb/s", page)
        self.assertIn("- Máximo del router o switch: 2.5 Gb/s", page)
        self.assertNotIn("otro lado del cable", page)

    def test_a_dump_without_the_answer_has_no_rows(self):
        self.assertNotIn("Máximo de la tarjeta", screens.section("7800x3d", "Red"))

    def test_in_the_window_and_gone_with_its_reason(self):
        slow, full = (snapshot((1000, 2500, 2500, 1000, True)),
                      snapshot((2500, 2500, 2500, 2500, True)))
        with pantalla.Ventana(slow) as window:
            window.select_section("nav.network")
            qt.app().processEvents()
            card = window.network_page.card("enp6s0")
            self.assertEqual(card.slow.text(), render.link_slowed(interface(CASES[0][0])))
            self.assertTrue(card.slow.isVisible())
            self.assertEqual(card.grid._values[_("net.field.partnermax")].full_text(), "1 Gb/s")
            window.network_page.apply(full)
            self.assertFalse(card.slow.isVisible())

    def test_terminal_and_report(self):
        slow = snapshot((1000, 2500, 2500, 1000, True))
        why = render.link_slowed(interface(CASES[0][0]))
        terminal = cli.dump(slow, cli.Style(False), ["network"])
        self.assertIn(why, terminal)
        self.assertRegex(terminal, rf"{_('net.field.cardmax')}\s+2.5 Gb/s")
        text = report.build(slow)
        self.assertIn("  - Máximo de la tarjeta: 2.5 Gb/s · Máximo del router o switch: 1 Gb/s", text)
        self.assertIn(why, text)


if __name__ == "__main__":
    unittest.main()
