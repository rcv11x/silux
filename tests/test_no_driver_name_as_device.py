"""No device in Sensors is headed by its driver's name.

Three were, with the `name` of their hwmon as it is: «corsairpsu» (a Corsair
power supply), «cros_ec» (a Chromebook's embedded controller) and
«steamdeck_hwmon» (a Steam Deck's). `test_nada_en_bruto` looks for shapes in
a text, and a driver's bare name has none: this looks at where it shows, a
device's header, against the dump's own hwmon names.
"""

import re
import unittest

from silux import render
from tests import screens
from tests.per_dump import per_dump


def _hwmon_names(folder) -> set[str]:
    """Every hwmon name the dump publishes, as it is and without the address
    `render.chip_name` strips from it."""
    names = set()
    for entry in (folder / "sys" / "class" / "hwmon").glob("hwmon*"):
        try:
            name = (entry / "name").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        names |= {name, render._CHIP_ADDRESS.sub("", name)}
    return names


class TestNoDriverNameAsADevice(unittest.TestCase):
    pass


def _check(self, folder):
    """No device header in Sensors is one of the dump's hwmon names."""
    headers = re.findall(r"(?m)^- (.+)$", screens.section(folder, "Sensores"))
    raw = sorted(set(headers) & _hwmon_names(folder))
    self.assertEqual(raw, [], f"devices headed by their driver's name: {raw}")


per_dump(TestNoDriverNameAsADevice, "no_driver_name_as_device", _check)


if __name__ == "__main__":
    unittest.main()
