"""Every dump's sensor keys stay as they are, unless a commit says otherwise.

Pinned sensors and folded branches are kept in the settings by key
(`sensor_pinned`, `sensor_collapsed`, `sensor_expanded`), and a key that
changes loses them, or hands them to another part. The references don't show
keys, so a change went unseen: telling USB boards apart by a path that also
matched an I2C device's name («0-0050») would have rekeyed a board's
repeated `lm75`. Here are each dump's sensor keys, its devices' keys and what
tells each repeated chip apart (`repeated_as`). A change meant to happen
rewrites them in the same commit, so its diff shows which keys moved:

    python3 -m tests.test_sensor_keys --write
"""

import json
import pathlib
import sys
import unittest

from tests.per_dump import per_dump
from tests.test_equipos import _herramienta, shared_snapshot, volcados

KEYS = pathlib.Path(__file__).resolve().parent / "fixtures" / "sensor_keys.json"


def repeated_chips(folder: pathlib.Path) -> list[list[str]]:
    """[chip, repeated_as] for each chip of a driver with more than one."""
    from silux.providers import hwmon

    with _herramienta().mounted(folder):
        provider = hwmon.HwmonSensors()
        provider._naming = ("cpu", "board", ())
        chips = provider._find_chips()
    return sorted([chip.chip, chip.repeated_as] for chip in chips
                  if chip.repeated_as is not None)


def keys_of(folder: pathlib.Path) -> dict:
    sensors = shared_snapshot(folder).sensors
    return {"sensors": sorted({s.key for s in sensors}),
            "devices": sorted({s.device_key for s in sensors}),
            "repeated": repeated_chips(folder)}


def _check(self, folder):
    """A dump's sensor keys are the ones kept in `fixtures/sensor_keys.json`."""
    kept = json.loads(KEYS.read_text(encoding="utf-8"))
    self.assertIn(folder.name, kept, "a new dump: write its keys (--write)")
    self.assertEqual(keys_of(folder), kept[folder.name])


class TestSensorKeys(unittest.TestCase):
    maxDiff = None

    def test_every_dump_is_kept(self):
        kept = json.loads(KEYS.read_text(encoding="utf-8"))
        self.assertEqual(sorted(kept), sorted(f.name for f in volcados()))


per_dump(TestSensorKeys, "keys", _check)


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        KEYS.write_text(json.dumps({f.name: keys_of(f) for f in volcados()},
                                   indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"escritas las claves de {len(volcados())} volcados en {KEYS}")
    else:
        unittest.main()
