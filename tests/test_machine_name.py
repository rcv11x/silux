"""The machine's name: never a version, never a platform code.

Some makers leave the BIOS version in the system's version and Intel's
platform code («BDW») in its family, and write the commercial name in the
product name instead.
"""

import unittest

from silux.model import Board, clean_dmi
from tests.test_equipos import foto, shared_snapshot, volcados


def foto_name(dump: str) -> str:
    from tests.test_equipos import EQUIPOS

    return shared_snapshot(EQUIPOS / dump).board.display_name or ""


class TestTheName(unittest.TestCase):

    def test_a_version_and_a_platform_code_name_nothing(self):
        board = Board(vendor="Acer", name="Robin_BH", version="V1.13", bios_version="V1.13",
                      system_vendor="Acer", system_name="Aspire E5-473",
                      system_version="V1.13", system_family="BDW")
        self.assertEqual(board.display_name, "Acer Aspire E5-473")

    def test_a_series_letter_is_not_a_name(self):
        board = Board(vendor="ASUSTeK COMPUTER INC.", name="X550JK", version="1.0",
                      system_vendor="ASUSTeK COMPUTER INC.", system_name="X550JK",
                      system_version="1.0", system_family="X")
        self.assertEqual(board.display_name, "ASUS X550JK")
        # A branded machine, not a loose board.
        self.assertEqual(board.system_display_name, "X550JK")

    def test_a_part_code_is_not_a_name(self):
        board = Board(vendor="LENOVO", name="LNVNB161216", system_vendor="LENOVO",
                      system_name="81HL", system_version="1.0", system_family="BDW")
        self.assertEqual(board.display_name, "Lenovo LNVNB161216")

    def test_a_part_code_as_the_version_is_not_a_name(self):
        """Some makers write a factory part code as the system's version, in
        capitals and digits; the name is the board's, under its brand."""
        board = Board(vendor="Sony Corporation", name="VAIO", version="N/A",
                      system_vendor="Sony Corporation", system_name="VPCM120AL",
                      system_version="C6X02YN2", system_family="VAIO")
        self.assertIsNone(board.system_display_name)
        self.assertEqual(board.display_name, "Sony VAIO")
        self.assertEqual(foto_name("atom-n470"), "Sony VAIO")

    def test_hps_fillers_name_nothing(self):
        # Its consumer laptops leave the template's field in the version and
        # a platform code in the family; the name is in the product name.
        board = Board(vendor="HP", name="881D", version="50.34", bios_version="F.64",
                      system_vendor="HP", system_name="HP Laptop 15-dw3xxx",
                      system_version="Type1ProductConfigId",
                      system_family="103C_5335KV HP Notebook")
        self.assertEqual(board.display_name, "HP Laptop 15-dw3xxx")
        for filler in ("Type1ProductConfigId", "103C_5335KV HP Notebook"):
            self.assertNotIn(filler, foto_name("i3-1115g4"))

    def test_an_oem_machine_is_not_named_after_its_board(self):
        from tests.test_equipos import EQUIPOS

        board = shared_snapshot(EQUIPOS / "core2-p8400").board
        self.assertEqual((board.name, board.display_name), ("0TN284", "Dell Latitude E6400"))

    def test_a_brand_on_a_board_another_maker_made(self):
        # An HP all-in-one on a board Pegatron made for it: HP signs the
        # system and writes its model as a code, «100-5010la». A board sold
        # on its own is signed by its own maker, or by a filler.
        from tests.test_equipos import EQUIPOS

        board = shared_snapshot(EQUIPOS / "athlon-ii-x2-250u").board
        self.assertEqual(board.system_display_name, "100-5010la")
        self.assertEqual(board.display_name, "HP 100-5010la")

    def test_a_loose_board_signed_by_its_own_maker_stays_one(self):
        board = Board(vendor="Micro-Star International Co., Ltd.", name="H510M PRO-E (MS-7D23)",
                      system_vendor="Micro-Star International Co., Ltd.", system_name="MS-7D23",
                      system_version="1.0")
        self.assertIsNone(board.system_display_name)

    def test_a_steam_deck_by_the_name_it_is_sold_under(self):
        """Its firmware gives two codenames, «Jupiter» and «Aerith»: the
        title was «Valve Aerith». The other one in the DMI is the OLED."""
        for dump in ("custom-apu-0405", "custom-apu-0405-steamos"):
            with self.subTest(dump=dump):
                self.assertEqual(foto_name(dump), "Steam Deck")
        deck = Board(vendor="Valve", name="Galileo", system_vendor="Valve",
                     system_name="Galileo", system_version="1", system_family="Sephiroth",
                     chassis="chassis.laptop")
        self.assertEqual(deck.display_name, "Steam Deck OLED")
        self.assertEqual((deck.system_display_name, deck.named_vendor),
                         ("Steam Deck OLED", "Valve"))

    def test_another_machine_of_valve_s_or_another_jupiter_keeps_its_own(self):
        for vendor, name, wanted in (("Valve", "Fremont", "Valve Fremont"),
                                     ("Acer", "Jupiter", "Acer Jupiter"),
                                     # AZW is Beelink's owner and Trigkey's:
                                     # only the model that was checked.
                                     ("AZW", "EQ", "AZW EQ"), ("ACME", "SER8", "ACME SER8")):
            with self.subTest(vendor=vendor, name=name):
                board = Board(vendor=vendor, name=name, system_vendor=vendor, system_name=name,
                              system_version="1")
                self.assertEqual(board.display_name, wanted)

    def test_a_mini_pc_by_its_brand_and_its_maker_on_motherboard(self):
        """The firmware only says «AZW», the company; nobody bought an AZW."""
        from tests.screens import section

        self.assertEqual(foto_name("ryzen7-8745hs"), "Beelink SER8")
        board = section("ryzen7-8745hs", "Placa base")
        self.assertIn("- Fabricante: AZW", board)
        self.assertNotIn("- Fabricante: Beelink", board)

    def test_the_dmi_s_names_stay_on_motherboard(self):
        from tests import pantalla
        from tests.test_equipos import EQUIPOS

        with pantalla.Ventana(shared_snapshot(EQUIPOS / "custom-apu-0405")) as window:
            window.select_section("Placa base")
            page = window.stack.currentWidget()
            self.assertEqual(page.title.text(), "Steam Deck")
            self.assertEqual(page.brand.shown, "valve")
            self.assertEqual(page.board.value_label("Modelo").full_text(), "Jupiter")
            self.assertTrue(page.system_card.isVisibleTo(page))
            self.assertEqual([page.system.value_label(name).full_text()
                              for name in ("Fabricante", "Modelo", "Familia")],
                             ["Valve", "Jupiter", "Aerith"])

    def test_the_maker_once_when_the_name_already_has_it(self):
        # Lenovo writes «Lenovo B50-45» as the product, and as the board's
        # name too: the board's branch put the maker in front again.
        board = Board(vendor="LENOVO", name="Lenovo B50-45",
                      system_vendor="LENOVO", system_name="20388",
                      system_version="Lenovo B50-45")
        self.assertEqual(board.display_name, "Lenovo B50-45")
        self.assertEqual(Board(vendor="Gigabyte Technology Co., Ltd.",
                               name="B560M DS3H").display_name, "Gigabyte B560M DS3H")

    def test_no_dump_is_named_after_a_version(self):
        for folder in volcados():
            board = shared_snapshot(folder).board
            title = board.display_name or ""
            versions = {clean_dmi(board.bios_version), clean_dmi(board.version),
                        clean_dmi(board.system_version) if board.system_version
                        and board.system_version == board.bios_version else None} - {None}
            # A mini PC whose firmware says «Default string» everywhere has
            # no name to give, and none is made up.
            named = any(clean_dmi(v) for v in (board.name, board.vendor, board.system_name,
                                               board.system_vendor))
            with self.subTest(folder.name, title=title):
                self.assertEqual(bool(title), named)
                for version in versions:
                    self.assertNotIn(version, title.split())


if __name__ == "__main__":
    unittest.main()
