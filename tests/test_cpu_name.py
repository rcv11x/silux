"""One name for a processor on every page, and in the CPU test's comparison.

A T14 read «11th Gen Intel Core i5-1135G7» in the comparison and on every
page beside «Intel Core i5-10400» (December 2026): the generation in front
of Intel's name says what the model number already does. AMD's brand
strings carry their integrated graphics and core counts in other words too.
"""

import json
import pathlib
import unittest

from silux import render

EQUIPOS = pathlib.Path(__file__).parent / "fixtures" / "equipos"
TABLE = pathlib.Path(render.__file__).parent / "db" / "cpu_ranking.json"

EXPECTED = {
    "11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz": "Intel Core i5-1135G7",
    "12th Gen Intel(R) Core(TM) i5-12450H": "Intel Core i5-12450H",
    "13th Gen Intel(R) Core(TM) i5-1340P": "Intel Core i5-1340P",
    "AMD A8-6410 APU with AMD Radeon R5 Graphics": "AMD A8-6410",
    "AMD Athlon 3000G with Radeon Vega Graphics": "AMD Athlon 3000G",
    "AMD Ryzen 5 5600G with Radeon Graphics": "AMD Ryzen 5 5600G",
    "AMD FX(tm)-8150 Eight-Core Processor": "AMD FX-8150",
    "AMD Ryzen AI 9 HX 370 w/ Radeon 890M": "AMD Ryzen AI 9 HX 370",
    "AMD Ryzen 7 8745HS w/ Radeon 780M Graphics": "AMD Ryzen 7 8745HS",
    "AMD Custom APU 0405": "AMD Custom APU 0405",
    "Intel(R) Core(TM) i5-10400 CPU @ 2.90GHz": "Intel Core i5-10400",
    "QEMU Virtual CPU version 2.5+": "QEMU Virtual CPU version 2.5+",
}


class TestTheShortName(unittest.TestCase):

    def test_each(self):
        for brand, name in EXPECTED.items():
            with self.subTest(brand=brand):
                self.assertEqual(render.cpu_short_name(brand), name)

    def test_no_generation_nor_graphics_left_anywhere(self):
        """Every brand of the dumps and of the comparison's table."""
        brands = {json.loads(m.read_text(encoding="utf-8")).get("cpu")
                  for m in EQUIPOS.glob("*/manifiesto.json")}
        brands |= {e["brand"] for e in json.loads(TABLE.read_text(encoding="utf-8"))["entries"]}
        for brand in sorted(filter(None, brands)):
            with self.subTest(brand=brand):
                name = render.cpu_short_name(brand)
                for chaff in ("Gen ", "Graphics", "Radeon", "-Core", "(R)", "(TM)", "GHz"):
                    self.assertNotIn(chaff, name)


if __name__ == "__main__":
    unittest.main()
