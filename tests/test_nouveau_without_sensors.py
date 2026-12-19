"""A GeForce RTX 3070 with nouveau, from Linux Mint run from a USB stick
(from a report): nouveau registers no hwmon for it, so there is
no temperature either. The notice said «with nouveau you're left with the
temperature», and Graphics showed «Temperature: —». The card has its
sensor: what is missing is the driver's, and every page says so, never that
the card has none. An older card on nouveau keeps its temperature and its
notice."""

import unittest

from silux import render
from silux.i18n import _
from tests import geometry, pantalla, qt
from tests.test_equipos import EQUIPOS, shared_snapshot
from tests.test_interface_language import visible_texts


def nouveau_card(dump):
    snapshot = shared_snapshot(EQUIPOS / dump)
    return snapshot, next(g for g in snapshot.gpus if g.driver == "nouveau")


class TestNouveauWithoutSensors(unittest.TestCase):
    def test_the_3070_says_nouveau_publishes_none(self):
        snapshot, gpu = nouveau_card("ryzen7-5800x-nouveau")
        note = next(n for n in snapshot.notes if n.key == "prov.drm.nouveau")
        self.assertEqual(note.hint, _("prov.drm.nouveau.hint.nosensor"))
        app = qt.app()
        has_none = _("gpu.na.notemp")
        with pantalla.Ventana(snapshot) as window:
            seen = {}
            for page in ("Inicio", "Gráficos", "Sensores"):
                window.select_section(page)
                geometry.settle(app)
                seen[page] = "\n".join(visible_texts(window.stack.currentWidget()))
                with self.subTest(page=page):
                    self.assertNotIn(has_none, seen[page])
                    self.assertNotIn(_("sensors.absent.gputemp").format(
                        nombre=render.gpu_name(gpu)), seen[page])
            from silux.ui.pages.graphics import GpuSection
            section = window.graphics_page.findChildren(GpuSection)[0]
            self.assertFalse(section.tile_temp.isVisibleTo(window.graphics_page))
        # Home says why in the graphics card's own card (the next test), not
        # again under the temperatures as Sensores does.
        why = _("sensors.absent.gputemp.driver").format(
            nombre=render.gpu_name(gpu), driver="nouveau")
        self.assertNotIn(why, seen["Inicio"])
        self.assertIn(why, seen["Sensores"])
        self.assertTrue(gpu.temperature_unpublished)
        self.assertFalse(gpu.no_temperature_sensor)

    def test_home_says_why_the_card_has_no_figure(self):
        """Home showed the 3070 with its name and nothing else: no usage,
        clock, temperature or power, and no word on why."""
        snapshot, _gpu = nouveau_card("ryzen7-5800x-nouveau")
        app = qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Inicio")
            geometry.settle(app)
            card = window.home_page.gpu
            self.assertFalse(card.cifras.isVisibleTo(card))
            self.assertIn(_("prov.drm.nouveau"), card.pie.text())
            self.assertTrue(card.pie.isVisibleTo(card))

    def test_a_card_with_a_figure_keeps_its_foot_as_it_was(self):
        snapshot, _gpu = nouveau_card("core2-p8400")
        app = qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Inicio")
            geometry.settle(app)
            self.assertNotIn(_("prov.drm.nouveau"), window.home_page.gpu.pie.text())

    def test_the_notice_promises_only_what_every_card_shows(self):
        """«With nouveau you get the temperature, the PCIe link and the
        memory», and four older cards showed no memory: it comes from Vulkan,
        which NVK doesn't give before Kepler. The notice is written before
        it's known, so it names only what the driver itself gave."""
        import json
        import pathlib

        from tests.test_equipos import volcados

        lang = pathlib.Path(__file__).resolve().parent.parent / "silux" / "db" / "lang"
        hints = {code: json.loads((lang / f"{code}.json").read_text(encoding="utf-8"))
                 ["prov.drm.nouveau.hint"] for code in ("es", "en")}
        self.assertNotIn("memoria", hints["es"])
        self.assertNotIn("memory", hints["en"])
        for folder in volcados():
            snapshot = shared_snapshot(folder)
            for gpu in snapshot.gpus:
                notes = [n for n in snapshot.notes if n.key == "prov.drm.nouveau"]
                if gpu.driver != "nouveau" or not notes:
                    continue
                with self.subTest(folder.name):
                    if notes[0].hint == _("prov.drm.nouveau.hint"):
                        self.assertIsNotNone(gpu.temp_c)
                        self.assertIsNotNone(gpu.link.current_width)

    def test_an_older_card_keeps_its_temperature(self):
        snapshot, gpu = nouveau_card("core2-p8400")
        self.assertFalse(gpu.temperature_unpublished)
        self.assertIsNotNone(gpu.temp_c)
        note = next(n for n in snapshot.notes if n.key == "prov.drm.nouveau")
        self.assertEqual(note.hint, _("prov.drm.nouveau.hint"))



class TestTheOpenDriversNotice(unittest.TestCase):
    """The notice read «Falta un driver» over a card that has one: nouveau,
    the open driver."""

    def test_titled_by_the_driver_it_has(self):
        app = qt.app()
        snapshot, _gpu = nouveau_card("ryzen7-5800x-nouveau")
        note = next(n for n in snapshot.notes if n.key == "prov.drm.nouveau")
        self.assertEqual(note.title, _("prov.drm.nouveau.title"))
        from silux.ui.widgets import Notice

        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            geometry.settle(app)
            page = window.stack.currentWidget()
            # The title may be folded under «More information»: what each
            # notice says, folded or not.
            texts = "\n".join([*visible_texts(page),
                               *(label.text() for notice in page.findChildren(Notice)
                                 if notice.isVisibleTo(page) for label in notice.told())])
        self.assertIn(_("prov.drm.nouveau.title"), texts)
        self.assertNotIn(_("note.needsdriver"), texts)


if __name__ == "__main__":
    unittest.main()
