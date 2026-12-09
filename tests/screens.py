"""What each dump shows, read from `tests/fixtures/screens/`.

Each file is the full report of its dump, anonymous and in Spanish, without
its header and with the boot time covered (`tools/update_screen_references`),
and `test_screen_references` holds it equal to what the window builds now.
A test that only reads what a page says can read it here: building it again
cost about a second per dump and test, eight times per dump in the suite.
"""

import pathlib
import re

SCREENS = pathlib.Path(__file__).resolve().parent / "fixtures" / "screens"


def screen(dump) -> str:
    """The dump's whole reference."""
    return (SCREENS / f"{pathlib.Path(dump).name}.md").read_text(encoding="utf-8")


def section(dump, title: str) -> str:
    """The part of the reference under «## title», up to the next page."""
    text = screen(dump)
    start = re.search(rf"(?m)^## {re.escape(title)}$", text)
    if start is None:
        return ""
    end = re.search(r"(?m)^## ", text[start.end():])
    return text[start.start():start.end() + end.start() if end else None]
