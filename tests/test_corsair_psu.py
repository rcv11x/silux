"""A Corsair power supply's sensors, named and rounded as one reads them.

corsair-psu labels its channels in its own shorthand («v_in», «v_out +12v»,
«curr +5v», «power total», «vrm temp»: the strings of drivers/hwmon/
corsair-psu.c, as the module of Linux 7.3.8 carries them), and every voltage
took three decimals: «v_in · 230.000 V». The mains input reads in whole
volts and the outputs in hundredths.
"""

import re
import unittest

from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = EQUIPOS / "ryzen9-7950x"


def psu_lines() -> list[str]:
    """The power supply's branch in Sensors, as the reference has it."""
    sensors = section(DUMP, "Sensores")
    branch = sensors.split("\n- Corsair RM1000i\n", 1)[1]
    return [line.strip() for line in branch.split("\n- ", 1)[0].splitlines()]


class TestCorsairPsu(unittest.TestCase):

    def test_its_labels_in_words(self):
        labels = {s.label for s in shared_snapshot(DUMP).sensors if s.chip == "corsairpsu"}
        self.assertEqual(labels, {
            "Voltaje de entrada", "Salida +12 V", "Salida +5 V", "Salida +3.3 V",
            "Corriente +12 V", "Corriente +5 V", "Corriente +3.3 V",
            "Potencia total", "Potencia +12 V", "Potencia +5 V", "Potencia +3.3 V",
            "Reguladores (VRM)", "Caja de la fuente", "Ventilador"})

    def test_the_mains_in_whole_volts_and_the_outputs_in_hundredths(self):
        lines = psu_lines()
        self.assertIn("- Voltaje de entrada · 230 V", lines)
        outputs = [line for line in lines if line.startswith("- Salida")]
        self.assertEqual(len(outputs), 3)
        for line in outputs:
            with self.subTest(line=line):
                self.assertRegex(line, r" · \d+\.\d\d V$")

    def test_no_shorthand_is_left(self):
        self.assertFalse([line for line in psu_lines()
                          if re.search(r"\b(v_in|v_out|curr|psu fan|vrm temp|case temp)\b",
                                       line)])


if __name__ == "__main__":
    unittest.main()
