"""A USB flash drive doesn't ask for permissions it has nothing for.

Without permissions, a pen drive's card said «● With permissions» and four
rows «(needs permissions)»: temperature, hours, written and life. With them,
the same report said «A USB flash drive reports no temperature or
diagnosis» (a Verbatim STORE N GO, December 2026). Silux asks for
permissions only for a datum that needs them: a flash drive's card says it
keeps none, with or without them.
"""

import re
import unittest

from silux.i18n import _
from tests.screens import screen, section

# Dumps with a flash drive (USB, removable) and no permissions.
FLASH = ("7800x3d", "i7-12700kf", "i5-3330")


def _flash_cards(dump: str) -> list[str]:
    """Each flash drive's card on Storage, from its title to the next one."""
    storage = section(dump, "Almacenamiento")
    cards = re.split(r"(?m)^### ", storage)
    kind = f"- {_('gpu.vram.type')}: {_('storage.kind.flash')}"
    return [card for card in cards if kind in card]


class TestAFlashDriveAsksNothing(unittest.TestCase):

    def test_no_padlock_and_it_says_why(self):
        for dump in FLASH:
            cards = _flash_cards(dump)
            self.assertTrue(cards, dump)
            for card in cards:
                with self.subTest(dump=dump, card=card.splitlines()[0]):
                    self.assertNotIn(_("disk.health.locked"), card)
                    self.assertNotIn(f"({_('report.locked')})", card)
                    self.assertIn(_("storage.na.flash"), card)

    def test_a_disk_beside_it_still_asks(self):
        # The 7800X3D's NVMe keeps a diagnosis: its padlock stays.
        self.assertIn(_("disk.health.locked"), screen("7800x3d"))


if __name__ == "__main__":
    unittest.main()
