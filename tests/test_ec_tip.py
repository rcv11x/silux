"""An embedded controller in Sensors says what an EC is and what this one
publishes here, from its own branches: nothing about what it controls, which
depends on each machine (decided by the author, December 2026)."""

import unittest

from silux import i18n, render
from tests.test_equipos import EQUIPOS, foto


def _ec_tips(dump: str) -> list[str]:
    """The tooltip of each EC device in the dump's sensor tree, in the
    language set when it is called; the tree is collected once per call."""
    snapshot, touched = foto(EQUIPOS / dump)
    tips = [render.ec_tip(categories) for categories in snapshot.sensor_tree().values()]
    return [tip for tip in tips if tip]


class TestEcTip(unittest.TestCase):

    def tearDown(self):
        i18n.set_language("es")

    def test_a_chromebook_s_ec_in_both_languages(self):
        self.assertEqual(_ec_tips("celeron-n3060"), [
            "EC (controlador embebido): un chip aparte del procesador. Aquí publica: "
            "3 temperaturas y 4 ventiladores. Silux lee lo que él publica."])
        i18n.set_language("en")
        self.assertEqual(_ec_tips("celeron-n3060"), [
            "EC (embedded controller): a chip separate from the processor. Here it "
            "publishes: 3 temperatures and 4 fans. Silux reads what it publishes."])

    def test_a_steam_deck_s_ec_one_of_each_in_both_languages(self):
        self.assertEqual(_ec_tips("custom-apu-0405"), [
            "EC (controlador embebido): un chip aparte del procesador. Aquí publica: "
            "1 temperatura, 1 ventilador, 1 voltaje y 1 corriente. Silux lee lo que él "
            "publica."])
        i18n.set_language("en")
        self.assertEqual(_ec_tips("custom-apu-0405"), [
            "EC (embedded controller): a chip separate from the processor. Here it "
            "publishes: 1 temperature, 1 fan, 1 voltage and 1 current. Silux reads what "
            "it publishes."])

    def test_no_other_device_has_it(self):
        # The board's Super I/O, a power supply and the rest: not an EC.
        self.assertEqual(_ec_tips("ryzen9-7950x"), [])


if __name__ == "__main__":
    unittest.main()
