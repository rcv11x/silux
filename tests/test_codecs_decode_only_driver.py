"""NVIDIA's VA-API driver decodes only: its table says nothing of encoding.

The codecs table comes from VA-API. On an NVIDIA card it is answered by
nvidia-vaapi-driver, which uses NVDEC and, as its README says, does
«Hardware decoding only, encoding is not supported» (v0.0.19). Every codec
said «Encodes ✗», «No acceleration: the processor does it», on a card that
encodes AV1, HEVC and H.264 with NVENC. With that driver the column says
nothing, and a note says why. A Mesa driver's ✗ is still a datum.
"""

import unittest

from silux.i18n import _
from tests.screens import section


def codec_rows(dump: str) -> list[list[str]]:
    """The codecs table's rows on Graphics, cell by cell."""
    text = section(dump, "Gráficos")
    start = text.index("Códecs de vídeo por hardware")
    rows = []
    for line in text[start:].splitlines()[1:]:
        if line.startswith("#"):
            break
        if line.startswith("| ") and not line.startswith("| Códec") and "---" not in line:
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


class TestNvidiasDriver(unittest.TestCase):

    def test_no_encoding_claimed(self):
        rows = codec_rows("ryzen5-5500-nvml")
        self.assertTrue(rows)
        self.assertEqual({row[1] for row in rows}, {"✓"})
        self.assertEqual({row[2] for row in rows}, {"—"})

    def test_the_note_says_why(self):
        self.assertIn(_("gpu.codec.decode_only.nvdec"), section("ryzen5-5500-nvml", "Gráficos"))


class TestMesasDriver(unittest.TestCase):

    def test_a_codec_it_does_not_encode_still_says_so(self):
        rows = codec_rows("5800x3d")
        self.assertIn("✗", {row[2] for row in rows})
        self.assertNotIn(_("gpu.codec.decode_only.nvdec"), section("5800x3d", "Gráficos"))


if __name__ == "__main__":
    unittest.main()
