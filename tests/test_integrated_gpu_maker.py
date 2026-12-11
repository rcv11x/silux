"""An integrated GPU has no card maker.

Its PCI subsystem names whoever made the machine or the board: an HP
all-in-one's RS880 in the chipset said «Ensamblada por: HP», and so did
every APU and Intel integrated GPU, in its card and in its subtitle. A
dedicated card keeps it, a laptop's too: there it is the card's maker.
"""

import unittest

from silux import cli, render
from silux.i18n import _
from tests import qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot


def _sections(snapshot, text=None) -> list[tuple[object, str]]:
    """Each GPU with its part of the Graphics page, as the full report has it:
    built, or `text` if given (a dump's reference, `tests/screens.py`)."""
    from silux.ui import full_report

    if text is None:
        qt.app()
        text = full_report.build(snapshot, sections=["graficos"])
    parts = text.split("\n### ")[1:]
    gpus = list(snapshot.gpus)
    if len(parts) != len(gpus):
        raise AssertionError(f"{len(gpus)} GPUs and {len(parts)} sections")
    # By its heading, the card's name: the page puts first the card that
    # draws the screen, not the first of the list.
    pairs, left = [], list(parts)
    for gpu in gpus:
        part = next(p for p in left if p.split("\n", 1)[0] == render.gpu_name(gpu))
        left.remove(part)
        pairs.append((gpu, part))
    return pairs


def _subtitle(section: str) -> list[str]:
    lines = section.split("\n")
    return next(line for line in lines[1:] if line.strip()).split(" · ")


class TestOnEveryDump(unittest.TestCase):

    def check(self, folder):
        """The maker row and the subtitle's maker go only on an integrated GPU."""
        from tests.screens import section as reference

        row = f"- {_('gpu.field.subsystem')}: "
        snapshot = shared_snapshot(folder)
        for gpu, section in _sections(snapshot, reference(folder, "Gráficos")):
            maker = render.maker(gpu.subsystem_name)
            with self.subTest(gpu=render.gpu_name(gpu)):
                if gpu.built_in is not None:
                    self.assertNotIn(row, section)
                    if maker:
                        self.assertNotIn(maker, _subtitle(section))
                elif maker and not gpu.suspended:
                    # Not when it repeats the chip's maker (a Virtio GPU:
                    # Red Hat and Red Hat), which already says it.
                    if maker == gpu.vendor:
                        self.assertNotIn(row, section)
                    else:
                        self.assertIn(row + maker, section)
                    self.assertEqual(_subtitle(section)[0], maker)


per_dump(TestOnEveryDump, "maker_only_on_cards", TestOnEveryDump.check)


class TestWhichOnes(unittest.TestCase):

    def test_in_the_chipset_and_in_the_processor(self):
        for dump in ("athlon-ii-x2-250u", "athlon-3000g", "i3-1115g4"):
            with self.subTest(dump=dump):
                (gpu, section), = _sections(shared_snapshot(EQUIPOS / dump))
                self.assertIsNotNone(gpu.built_in)
                self.assertTrue(gpu.subsystem_name)
                self.assertNotIn(f"- {_('gpu.field.subsystem')}: ", section)

    def test_a_laptops_card_keeps_it(self):
        sections = dict((gpu.built_in, section) for gpu, section
                        in _sections(shared_snapshot(EQUIPOS / "i7-4710hq")))
        self.assertIn(f"- {_('gpu.field.subsystem')}: ASUS", sections[None])
        self.assertNotIn(f"- {_('gpu.field.subsystem')}: ", sections["cpu"])

    def test_the_terminal(self):
        style = cli.Style(enabled=False)
        self.assertNotIn("Ensamblada por",
                         cli.dump(shared_snapshot(EQUIPOS / "athlon-ii-x2-250u"), style))
        self.assertIn("Ensamblada por",
                      cli.dump(shared_snapshot(EQUIPOS / "7800x3d"), style))


if __name__ == "__main__":
    unittest.main()
