"""What each version brought, from the CHANGELOG that ships inside Silux.

The Spanish one is the CHANGELOG itself; the English one, `CHANGELOG.en.md`,
the English part of each version's release notes. Both are linked from
`db/` into the package. Only the versions named by their day count: «Sin
publicar» and the pruebas before the dates are left out.
"""

from __future__ import annotations

import datetime
import pathlib
import re
from dataclasses import dataclass
from typing import Optional, Sequence

from . import updates

FOLDER = pathlib.Path(__file__).resolve().parent / "db"
FILES = {"es": "CHANGELOG.md", "en": "CHANGELOG.en.md"}
# How many versions «What's new» shows when opened from the sidebar: this
# one and the five before it.
RECENT = 6
# Every version's heading, «## 2026.12.5 (2026-12-04)»: its number and the day
# it came out, with a big one's code name between them («Thompson», or
# "Thompson" in the English file). The pruebas' and «Sin publicar» are
# headings too: each version's notes end at the next heading of any kind.
_HEADING = re.compile(r'^## (\S+)(?: [«"][^«»"]+[»"])?(?: \((\d{4}-\d{2}-\d{2})\))?.*$',
                      re.MULTILINE)


@dataclass(frozen=True)
class Entry:
    version: str
    # The day it came out, from its heading; without one, its number's.
    day: datetime.date
    # Its Markdown, without its heading.
    body: str


def load(language: str, folder: Optional[pathlib.Path] = None) -> list[Entry]:
    """The versions of the CHANGELOG in `language`, newest first; none if
    it is missing or can't be read."""
    name = FILES.get(language, FILES["es"])
    try:
        text = ((folder or FOLDER) / name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return parse(text)


def parse(text: str) -> list[Entry]:
    headings = list(_HEADING.finditer(text))
    entries = []
    for heading, following in zip(headings, headings[1:] + [None]):
        numbers = updates.parse_version(heading.group(1))
        if numbers is None or len(numbers) < 3 or numbers[0] < 2000:
            continue
        try:
            day = (datetime.date.fromisoformat(heading.group(2)) if heading.group(2)
                   else datetime.date(*numbers[:3]))
        except ValueError:
            continue
        end = following.start() if following is not None else len(text)
        body = text[heading.end():end].strip()
        # The rule that closes the CHANGELOG's introduction isn't the version's.
        body = re.sub(r"\n-{3,}\s*$", "", body).strip()
        entries.append(Entry(heading.group(1), day, body))
    return sorted(entries, key=lambda entry: updates.version_order(entry.version), reverse=True)


def since(entries: Sequence[Entry], previous: str, current: str) -> list[Entry]:
    """What came after `previous`, up to `current`: what an update to
    `current` skipped over, newest first."""
    after, up_to = updates.version_order(previous), updates.version_order(current)
    if after is None or up_to is None:
        return []
    return [entry for entry in entries
            if after < updates.version_order(entry.version) <= up_to]


def recent(entries: Sequence[Entry], current: str, count: int = RECENT) -> list[Entry]:
    """`current` and the versions before it, `count` in all."""
    up_to = updates.version_order(current)
    if up_to is None:
        return []
    return [entry for entry in entries if updates.version_order(entry.version) <= up_to][:count]
