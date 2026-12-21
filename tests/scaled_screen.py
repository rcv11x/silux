"""Every page of some dumps in a window of one size, for a process started
with `QT_SCALE_FACTOR` (`test_anchura.TestEveryScreen`):

    QT_SCALE_FACTOR=1.25 python -m tests.scaled_screen 1536 788 5800x3d

Exits with 1 if something runs off a page, or is cut.
"""

import sys
import unittest


def main(width: int, height: int, dumps: list[str]) -> int:
    from silux.ui.theme import letter_size
    from tests import qt
    from tests.test_anchura import _EveryPageAt
    from tests.test_equipos import EQUIPOS

    class AtThisScale(_EveryPageAt, unittest.TestCase):
        def runTest(self):  # noqa: N802
            for dump in dumps:
                self._check(EQUIPOS / dump, scale=letter_size("auto", width, height),
                            width=width, height=height, whole_lines=True)

    print(f"scale {qt.app().devicePixelRatio():g}")
    suite = unittest.TestSuite([AtThisScale()])
    result = unittest.TextTestRunner(stream=sys.stdout).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:]))
