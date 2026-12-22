"""Home on a laptop's 1366x768: its five cards in sight without scrolling.

The processor's and the graphics card's charts took a third of the screen and
left the network's card below it. They are lower, by a share of the window,
and still tall enough for their guides at every size.
"""

import dataclasses
import unittest

from silux.ui import theme
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot

# A desktop with six drives, two graphics cards, an Intel hybrid, many
# threads, a Steam Deck, an Atom and a virtual machine.
DUMPS = ("5800x3d", "ryzen5-5600g-rx5500xt", "core-ultra9-285k", "ryzen9-7950x",
         "custom-apu-0405", "atom-n470", "qemu-kvm")


def busy(snapshot, second: int):
    """The snapshot with what a standing dump never gives: a usage and the
    rates of a drive and of the network."""
    from silux.ui.pages.network import main_interface

    disks = list(snapshot.disks)
    if disks:
        disks[0] = dataclasses.replace(disks[0], io=dataclasses.replace(
            disks[0].io, read_rate_bps=63.5e6, write_rate_bps=21.4e6))
    main, _every = main_interface(snapshot.network)
    network = tuple(dataclasses.replace(card, traffic=dataclasses.replace(
        card.traffic, rx_rate_bps=4.2e6, tx_rate_bps=716.7e3)) if card is main else card
        for card in snapshot.network)
    return dataclasses.replace(
        snapshot, first_reading=False, monotonic_ns=snapshot.monotonic_ns + second * 10**9,
        disks=tuple(disks), network=network,
        cpu=dataclasses.replace(snapshot.cpu, usage_percent=37.4))


class TestALaptopsScreen(unittest.TestCase):
    def setUp(self):
        # As the program opens there: its style sheet and its letter.
        self.addCleanup(qt.reset_theme)
        theme.apply(qt.app(), "dark", "normal", theme.letter_size("auto", 1366, 768))

    def test_every_card_in_sight(self):
        for dump in DUMPS:
            with self.subTest(dump=dump):
                snapshot = shared_snapshot(EQUIPOS / dump)
                with pantalla.Ventana(snapshot) as window:
                    window.resize(1366, 768)
                    home = window.home_page
                    # The permissions' notice, put aside: it goes for good.
                    home.permission_notice.snooze_button.click()
                    for second in (1, 2, 3):
                        window._on_sample(busy(snapshot, second))
                    geometry.settle(qt.app(), 8)
                    self.assertEqual(home.verticalScrollBar().maximum(), 0)

    def test_the_two_charts_grow_with_the_window_and_never_to_what_they_were(self):
        """They were 0.18 of the page."""
        snapshot = shared_snapshot(EQUIPOS / "5800x3d")
        with pantalla.Ventana(snapshot) as window:
            home = window.home_page
            for size in ((900, 680), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160)):
                least, most = 0.35 * 0.18 * size[1], 0.75 * 0.18 * size[1]
                with self.subTest(size=size):
                    window.resize(*size)
                    for second in (1, 2):
                        window._on_sample(busy(snapshot, second))
                    geometry.settle(qt.app(), 8)
                    for card in (home.cpu, home.gpu):
                        self.assertTrue(least <= card.grafica.height() <= most,
                                        card.grafica.height())
                        self.assertEqual(len(card.grafica._guides_of(card.grafica._base())), 3)


if __name__ == "__main__":
    unittest.main()
