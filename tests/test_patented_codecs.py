"""A Mesa built without the patented codecs says so under the codecs.

Fedora's and openSUSE's Mesa leave out H.264, HEVC and VC-1, and the table
of an RX 7800 XT said only AV1, VP9 and JPEG, as if the card couldn't
decode H.264. On Fedora, mesa-va-drivers-freeworld from RPM Fusion adds
them: a Fedora with it (an RX 7600) lists them and says nothing.
"""

import unittest

from silux.i18n import _
from tests import qt
from tests.test_equipos import EQUIPOS, shared_snapshot


def _notes(dump: str) -> dict[str, str]:
    """Each GPU's vendor and what its codec card says under the table."""
    from silux.settings import Preferences
    from silux.ui import theme
    from silux.ui.pages.graphics import GraphicsPage

    app = qt.app()
    snapshot = shared_snapshot(EQUIPOS / dump)
    page = GraphicsPage(theme.palette_for(app, "dark"), Preferences().normalized())
    try:
        page.apply(snapshot)
        app.processEvents()
        return {f"{gpu.vendor}:{index}": (section.codecs_note.text()
                                          if not section.codecs_note.isHidden() else "")
                for index, (gpu, section) in enumerate(zip(snapshot.gpus, page._sections))}
    finally:
        page.deleteLater()


class TestUnderTheCodecs(unittest.TestCase):

    def test_fedora_names_the_package(self):
        for dump in ("ryzen7-5700x", "ryzen3-4100", "a8-6410"):
            with self.subTest(dump=dump):
                self.assertEqual(_notes(dump)["AMD:0"], _("gpu.codec.patents.fedora"))

    def test_another_system_says_it_without_a_package(self):
        notes = _notes("core-ultra5-245k")
        amd = next(text for key, text in notes.items() if key.startswith("AMD"))
        self.assertEqual(amd, _("gpu.codec.patents"))
        self.assertNotIn("freeworld", amd)

    def test_nothing_where_they_are(self):
        for dump in ("i7-6700k", "5800x3d", "ryzen9-7900", "athlon-ii-x2-250u",
                     "i3-1115g4", "i5-1135g7"):
            with self.subTest(dump=dump):
                self.assertEqual(set(_notes(dump).values()), {""})

    def test_the_rule(self):
        from silux.model import Gpu, System, VideoCodec

        av1 = (VideoCodec(name="AV1", decode=True),)
        mesa = "Mesa Gallium driver 26.2.7 for AMD Radeon RX 7800 XT (radeonsi, navi32)"
        self.assertTrue(Gpu(vendor="AMD", codecs=av1, codecs_driver=mesa)
                        .patented_codecs_left_out)
        # Another maker's driver, or no codecs at all, says nothing.
        self.assertFalse(Gpu(vendor="AMD", codecs=(), codecs_driver=mesa)
                         .patented_codecs_left_out)
        self.assertFalse(Gpu(vendor="Intel", codecs=av1, codecs_driver="Intel iHD driver")
                         .patented_codecs_left_out)
        self.assertFalse(Gpu(vendor="AMD", codecs=av1 + (VideoCodec(name="H.264"),),
                             codecs_driver=mesa).patented_codecs_left_out)
        # A Fedora derivative says it in ID_LIKE.
        self.assertTrue(System(distribution_id="nobara",
                               distribution_like=("fedora",)).fedora_family)
        self.assertFalse(System(distribution_id="opensuse-tumbleweed",
                                distribution_like=("opensuse", "suse")).fedora_family)


if __name__ == "__main__":
    unittest.main()
