"""Every page's notices in one place, at the top, and never more than three.

Each page put its notices where it built them: CPU's and Memory's at the
very bottom, Graphics' after its tiles, Storage's after its figures,
Board's and System's at the end. Now what permissions would bring is a line
of the header card, and every other notice is in a block right under it,
none between cards or tables (the author's review of the 1.5).

A page with many notices pushed its data down: at most three in sight,
those that ask for something first (a module to load, a drive to watch),
the rest under «y N avisos más». The report tells them all.

The cases: every page of every dump at 1280 × 800; the page with the most
notices (fx-8150's CPU, five; since the 1.6, with its notes as an old
kernel's, `_most_notices`), capped, unfolded and told; a page with three or
fewer, nothing folded.
"""

import unittest

from silux import render
from silux.i18n import _
from tests import geometry, pantalla, qt
from tests.per_dump import per_dump
from tests.test_equipos import EQUIPOS, shared_snapshot

MOST = "fx-8150"


def _most_notices():
    """fx-8150's CPU page had five notices; since the 1.6 those that only
    say a datum can't be read go to the «—»'s tooltip, and no dump's page has
    more than three left. The same five as a kernel's (an old kernel's, which
    asks for an update) stay notices: five again."""
    import dataclasses

    from silux.model import Need

    snapshot = shared_snapshot(EQUIPOS / MOST)
    notes = tuple(dataclasses.replace(n, need=Need.KERNEL)
                  if n.path.startswith("cpu.") and n.need in (Need.HARDWARE, Need.DATABASE)
                  else n for n in snapshot.notes)
    return dataclasses.replace(snapshot, notes=notes)


def _where(notice, page):
    """«header», «block», or what it is under elsewhere."""
    from silux.ui.widgets import Card, NoticeBlock

    widget = notice.parentWidget()
    while widget is not None and widget is not page:
        if isinstance(widget, NoticeBlock):
            return "block"
        if isinstance(widget, Card):
            return "header" if widget is _header(page) else f"card {widget.objectName()}"
        widget = widget.parentWidget()
    return "page"


def _header(page):
    """The page's first card: its header."""
    from silux.ui.widgets import Card

    cards = [c for c in page.findChildren(Card) if c.isVisibleTo(page)]
    return min(cards, key=lambda c: c.mapTo(page, c.rect().topLeft()).y()) if cards else None


class TestAllAtTheTop(unittest.TestCase):

    def _every_dump(self, folder):
        from silux.ui.pages.graphics import GpuSection
        from silux.ui.widgets import FoldingNotice

        with pantalla.Ventana(shared_snapshot(folder)) as window:
            window.resize(1280, 800)
            for key, page in pantalla.recorrer(window):
                geometry.settle(qt.app())
                # Graphics is a header and its notices per card.
                scopes = page.findChildren(GpuSection) or [page]
                for scope in scopes:
                    for notice in scope.findChildren(FoldingNotice):
                        if not notice.isVisibleTo(scope):
                            continue
                        with self.subTest(dump=folder.name, page=key,
                                          line=notice.line.text()[:60]):
                            self.assertIn(_where(notice, scope), ("header", "block"))


per_dump(TestAllAtTheTop, "every_dump", TestAllAtTheTop._every_dump)


class TestAtMostThree(unittest.TestCase):

    def _cpu(self, window):
        window.select_section("CPU")
        geometry.settle(qt.app())
        return window.cpu_page.notices

    def test_the_page_with_the_most_notices(self):
        from silux.ui import full_report
        from silux.ui.widgets import NoticeBlock

        snapshot = _most_notices()
        with pantalla.Ventana(snapshot) as window:
            block = self._cpu(window)
            every = block._walk(block._column)
            wanted = [n for n in every if n.isVisibleTo(block) or n.property("capped")]
            self.assertGreater(len(wanted), NoticeBlock.SHOWN)
            shown = [n for n in wanted if n.isVisibleTo(block)]
            self.assertEqual(len(shown), NoticeBlock.SHOWN)
            # Those that ask for something first: none folded while one that
            # asks nothing is in sight.
            asks = lambda n: n.property("tone") in NoticeBlock.ASKING
            folded = [n for n in wanted if n not in shown]
            if any(asks(n) for n in folded):
                self.assertTrue(all(asks(n) for n in shown))
            rest = len(wanted) - NoticeBlock.SHOWN
            self.assertTrue(block.more.isVisibleTo(block))
            self.assertEqual(block.more.text(), render.counted("notice.block.more", rest))
            # The report tells them all, folded or not.
            report = full_report.build(snapshot, sections=["cpu"], anonymous=True)
            for notice in wanted:
                self.assertIn(notice.line.text(), report)
            # Unfolded at a click, and folded again.
            block.more.click()
            self.assertEqual([n for n in wanted if n.isVisibleTo(block)], wanted)
            self.assertEqual(block.more.text(), _("notice.block.less"))
            block.more.click()
            self.assertEqual(len([n for n in wanted if n.isVisibleTo(block)]),
                             NoticeBlock.SHOWN)

    def test_three_or_fewer_nothing_folded(self):
        with pantalla.Ventana(shared_snapshot(EQUIPOS / "5800x3d")) as window:
            block = self._cpu(window)
            self.assertFalse(block.more.isVisibleTo(block))
            self.assertFalse([n for n in block._walk(block._column) if n.property("capped")])


if __name__ == "__main__":
    unittest.main()
