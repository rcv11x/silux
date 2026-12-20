"""`--sensors` writes each reading as the whole dump does.

In `--sensors --watch` the fans came with a decimal («882.0 RPM») while
the dump and the report gave «917 RPM»: the two had their own formatting,
and `--sensors`'s gave every kind but voltages one decimal.
"""

import re
import unittest

from silux import cli
from silux.i18n import _
from tests.per_dump import per_dump
from tests.test_equipos import shared_snapshot


def readings(text: str, indent: int) -> list[tuple[str, str]]:
    """(label, value) of each sensor line: those at `indent` spaces. A name
    wider than its column (`cli._label_cell`) has its line, and its value
    the next one, deeper."""
    found = []
    pending = None
    for line in text.splitlines():
        if line.startswith(" " * indent) and not line.startswith(" " * (indent + 1)):
            parts = re.split(r"\s{2,}", line.strip())
            pending = parts[0] if len(parts) == 1 else None
            if len(parts) >= 2:
                found.append((parts[0], parts[-1]))
        elif pending is not None and line.startswith(" " * (indent + 1)) and line.strip():
            found.append((pending, line.strip()))
            pending = None
    return found


def sensor_section(dump: str) -> str:
    """The dump's sensors block, up to the next one, in the language the dump
    was written in: «├─ Sensores» matched nothing in English."""
    heading = f"├─ {_('nav.sensors')}"
    lines, inside = [], False
    for line in dump.splitlines():
        if line.startswith(("┌─", "├─", "└─")):
            inside = line.rstrip() == heading
        elif inside:
            lines.append(line)
    return "\n".join(lines)


class TestTheSensorsAsTheDump(unittest.TestCase):

    def _same(self, folder):
        snapshot = shared_snapshot(folder)
        style = cli.Style(enabled=False)
        # The sensors alone: the whole dump leaves each thread's use and
        # clock to «Per core».
        whole = readings(sensor_section(cli.dump(snapshot, style, ["sensors"])), 6)
        alone = readings(cli.sensors_text(snapshot, style), 4)
        self.assertEqual(alone, whole)


per_dump(TestTheSensorsAsTheDump, "sensors", TestTheSensorsAsTheDump._same)


if __name__ == "__main__":
    unittest.main()
