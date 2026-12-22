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
                # Sensors says it in its folded grey line.
                if page == "Sensores":
                    seen[page] += "\n" + window.monitor_page.absent.text()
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
            self.assertEqual(card.nombre.text(), render.DASH)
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

    def test_folded_in_the_grey_line_not_a_notice(self):
        # It only says what the open driver doesn't give: the folded grey
        # line under the header (the author's decision), not a
        # notice, and never under the generic «needs a driver».
        app = qt.app()
        snapshot, _gpu = nouveau_card("ryzen7-5800x-nouveau")
        note = next(n for n in snapshot.notes if n.key == "prov.drm.nouveau")
        self.assertEqual(note.title, _("prov.drm.nouveau.title"))
        from PySide6.QtWidgets import QLabel
        from silux.ui.widgets import Notice, Plegable

        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            geometry.settle(app)
            page = window.stack.currentWidget()
            notices = "\n".join(label.text() for notice in page.findChildren(Notice)
                                if notice.isVisibleTo(page) for label in notice.told())
            line = next(p for p in page.findChildren(Plegable)
                        if p.objectName() == "UnreadLine" and p.isVisibleTo(page))
            folded = " ".join(label.text() for label in line.findChildren(QLabel))
            texts = "\n".join(visible_texts(page))
        self.assertIn(note.message, folded)
        self.assertNotIn(note.message, notices)
        self.assertNotIn(_("note.needsdriver"), texts + notices)


class TestWhatEveryDedicatedCardHas(unittest.TestCase):
    """nouveau gives no clock: «Núcleo» and «Memoria» hid, and read as parts
    the card doesn't have. Every dedicated card has them: «—», and why on
    hover (the author's decision). An integrated GPU's memory
    isn't its own: there they stay hidden."""

    @staticmethod
    def _clocks(snapshot):
        from silux.ui.pages.graphics import GpuSection

        app = qt.app()
        with pantalla.Ventana(snapshot) as window:
            window.select_section("Gráficos")
            geometry.settle(app)
            section = window.stack.currentWidget().findChildren(GpuSection)[0]
            return {key: (not section.clocks._values[_(key)].isHidden(),
                          section.clocks._values[_(key)].full_text(),
                          section.clocks._values[_(key)].explanation())
                    for key in ("gpu.clock.core", "gpu.clock.memory")}

    def test_on_nouveau_they_are_dashes_with_why(self):
        snapshot, _gpu = nouveau_card("ryzen7-5800x-nouveau")
        why = _("gpu.na.dedicated").format(driver="nouveau")
        for key, (shown, text, tip) in self._clocks(snapshot).items():
            with self.subTest(key=key):
                self.assertTrue(shown)
                self.assertEqual(text, render.DASH)
                self.assertIn(why, tip)

    def test_only_the_clocks_claim_it(self):
        # «Toda gráfica dedicada lo tiene» only where it is true of any card:
        # its two clocks. Not its memory's type or bus (a chipset GPU
        # nouveau drives passes for dedicated and has no memory of its
        # own), its temperature (radeon has no sensor on R100-R500), its
        # shader engines (AMD's count) or its ROPs.
        from silux.ui.pages.graphics import GpuSection

        clocks = {"gpu.clock.core", "gpu.clock.memory"}
        app = qt.app()
        # The sentence's own words, before the driver's name.
        claim = _("gpu.na.dedicated").split("{")[0]
        for dump in ("core2-e7400", "core2-p8400", "fx-8150", "i7-6700k",
                     "ryzen7-5800x-arc-a770", "i5-12450h-no-driver"):
            snapshot = shared_snapshot(EQUIPOS / dump)
            with self.subTest(dump), pantalla.Ventana(snapshot) as window:
                window.select_section("Gráficos")
                geometry.settle(app)
                for section in window.stack.currentWidget().findChildren(GpuSection):
                    claimed = {
                        key for grid in (section.card, section.memory, section.clocks,
                                         section.sensors)
                        for key in clocks | {
                            "gpu.vram.type", "gpu.vram.bus", "gpu.field.shaders",
                            "gpu.field.rops", "gpu.sensor.temp", "gpu.sensor.voltage"}
                        if _(key) in grid._values
                        and claim in grid._values[_(key)].explanation()}
                    self.assertLessEqual(claimed, clocks)

    def test_not_on_a_sleeping_virtual_or_unclassified_card(self):
        # A sleeping card's rows wait for it to wake (i7-3517u's radeon,
        # i7-4710hq's nouveau); one whose kind isn't known claims nothing
        # (i7-9700t's amdgpu, asleep too); an emulated one has no silicon
        # (qemu-kvm, qemu-kvm-virtio). None says «Toda gráfica dedicada».
        app = qt.app()
        claim = _("gpu.na.dedicated").split("{")[0]
        for dump in ("i7-3517u", "i7-4710hq", "i7-9700t", "qemu-kvm", "qemu-kvm-virtio"):
            snapshot = shared_snapshot(EQUIPOS / dump)
            self.assertTrue(any(g.resting or g.virtual or g.integrated is None
                                for g in snapshot.gpus), dump)
            with self.subTest(dump), pantalla.Ventana(snapshot) as window:
                window.select_section("Gráficos")
                geometry.settle(app)
                # The page's sections, in the cards' order.
                for section, gpu in zip(window.graphics_page._sections, snapshot.gpus):
                    if not (gpu.resting or gpu.virtual or gpu.integrated is None):
                        continue
                    claimed = [key for grid in (section.card, section.memory, section.clocks,
                                                section.sensors)
                               for key, label in grid._values.items()
                               if claim in label.explanation()]
                    self.assertEqual(claimed, [], gpu.name)

    def test_on_an_integrated_gpu_they_stay_hidden(self):
        snapshot = shared_snapshot(EQUIPOS / "i5-10400")
        self.assertTrue(snapshot.gpus[0].integrated)
        for key, (shown, text, _tip) in self._clocks(snapshot).items():
            with self.subTest(key=key):
                self.assertFalse(shown and text == render.DASH)


if __name__ == "__main__":
    unittest.main()
