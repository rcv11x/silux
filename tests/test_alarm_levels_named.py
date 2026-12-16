"""The alarm levels are written once, in `thermal` (OK, HIGH, CRITICAL), and
named everywhere else: a level spelled by hand next to its constant is one
typo away from never matching."""

import ast
import pathlib
import unittest

from silux import thermal

SILUX = pathlib.Path(__file__).resolve().parent.parent / "silux"


class TestAlarmLevelsAreNamed(unittest.TestCase):

    def test_no_level_is_spelled_by_hand_outside_thermal(self):
        levels = {thermal.HIGH, thermal.CRITICAL}
        found = []
        for path in sorted(SILUX.rglob("*.py")):
            if path.name == "thermal.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Constant) and node.value in levels:
                    found.append(f"{path.relative_to(SILUX)}:{node.lineno}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
