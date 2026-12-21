"""How the CI splits the suite between its jobs (`tests/conftest.py`).

The width tests check every page of every dump at every font size: the
longest of the suite. The CI runs them with the normal package's Python and
PySide6 only. Each pair's job goes in two halves that, together, run every
test once.

The halves are shared out by time, from what each test took in a whole run
(`DURATIONS`, written by `pytest --save-durations`): by name, the slower half
took up to 2.2 times the other.
"""

import json
import pathlib

# Classes whose tests are width tests, as they appear in a test's node id.
WIDTH_CLASSES = ("TestEveryFontAt720", "TestEveryScreen", "TestTheLargestFontInANarrowWindow")

# What each test took, in seconds, by node id: `pytest --save-durations`.
DURATIONS = pathlib.Path(__file__).resolve().parent / "fixtures" / "test_durations.json"

# What a test the table doesn't know is taken to last: about what the
# quick ones it leaves out take.
UNKNOWN_S = 0.02


def is_width_test(nodeid: str) -> bool:
    return any(f"::{name}::" in nodeid for name in WIDTH_CLASSES)


def durations() -> dict:
    """The table, or nothing if it is missing or unreadable: the parts are
    then made by name."""
    try:
        table = json.loads(DURATIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return table if isinstance(table, dict) else {}


def part_of(nodeids, spec: str, seconds=None) -> set:
    """The node ids of part «N/M».

    With `seconds` (node id to seconds), by time: the longest first, each
    to the part with the least so far, so that the parts last about the
    same. A test it doesn't know counts `UNKNOWN_S`. Without it, every M-th
    from the N-th, in name order, so that a dump's long tests are shared
    out.

    Either way it depends only on the node ids, not on their order: every
    xdist worker and every job agree.
    """
    number, total = (int(n) for n in spec.split("/"))
    if not 1 <= number <= total:
        raise ValueError(f"no part {spec}")
    names = sorted(set(nodeids))
    if not seconds:
        return set(names[number - 1::total])
    load = [0.0] * total
    parts: list = [set() for _ in range(total)]
    for nodeid in sorted(names, key=lambda n: (-seconds.get(n, UNKNOWN_S), n)):
        emptiest = min(range(total), key=lambda i: (load[i], i))
        parts[emptiest].add(nodeid)
        load[emptiest] += seconds.get(nodeid, UNKNOWN_S)
    return parts[number - 1]
