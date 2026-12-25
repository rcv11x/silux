"""smartmontools' drive database, `drivedb.h`: what each family of SATA
disks keeps in its SMART attributes.

A SATA disk's attributes are numbered, and each maker decides what goes
under each number: a WD Blue keeps the gigabytes its flash wrote in 233,
where an Intel keeps the life it has left. The numbers alone can't tell, so
what a disk means by them is looked up by its family, as `smartctl` does:
the first entry whose model pattern (and firmware pattern, when it has one)
matches the whole of the disk's.

Silux carries a table made from one version of the file
(`tools/gen_smart_units.py` writes `silux/db/smart_units.json`). smartmontools
installs its own copy, and `update-smart-drivedb` keeps it up to date, often
ahead of Silux: when the system's is newer, that one is read instead, and
which one was used is said.

drivedb.h is GPL-2.0-or-later (`silux/db/THIRD_PARTY_NOTICES.md`). This
reads it; nothing of it is copied here.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import pathlib
import re
from typing import Iterator, Optional

TABLE = pathlib.Path(__file__).resolve().parent / "db" / "smart_units.json"

# Where distributions keep it. Debian and Ubuntu put the copy
# update-smart-drivedb downloads under /var/lib (smartmontools' configure,
# --with-drivedbdir; not checked on a Debian machine); the others, in the
# package's data folder (Arch, Fedora).
SYSTEM_PATHS = (
    "/var/lib/smartmontools/drivedb/drivedb.h",
    "/usr/share/smartmontools/drivedb.h",
    "/usr/local/share/smartmontools/drivedb.h",
)
# The version line is the first entry, a few dozen lines in.
HEAD_BYTES = 16 * 1024

# How the first entry says which version it is. Since the drivedb branches
# moved to git: «VERSION: 8.0/6293 2026-09-09 11:17:15 +0000 76e88dac82ba».
# Before, Subversion's keyword: «VERSION: 7.5 $Id: drivedb.h 5706 2025-04-27
# 16:54:06Z chrfranke $». The revision number goes on from one to the other.
_VERSION_LINES = (
    re.compile(r"VERSION: [\d.]+/(\d+) (\d{4}-\d\d-\d\d)"),
    re.compile(r"\$Id: drivedb\.h (\d+) (\d{4}-\d\d-\d\d)"),
)

# The counters Silux reads in some unit: written (241, and 246 on Crucial
# and Micron) and read (242, 247).
UNIT_ATTRIBUTES = (241, 242, 246, 247)
MIB = 1024 ** 2
GIB = 1024 ** 3
# How the end of an attribute's name says its unit. What counts the flash
# instead of the host (NAND programs, sectors written to NAND) is not what
# the computer wrote: `None`, so Silux shows nothing rather than that.
UNITS = (
    (re.compile(r"_32MiB$"), 32 * MIB),
    (re.compile(r"_MiB$"), MIB),
    (re.compile(r"_GiB$"), GIB),
    (re.compile(r"_GB$"), 1000 ** 3),
    (re.compile(r"LBAs?_(Written|Read)$"), 512),
    (re.compile(r"NAND|Nand", re.I), None),
)

# The names drivedb.h gives an attribute that holds a drive's life, every
# one it uses in r6366 (the version Silux carries). Whether the name says
# what is left or what is used, the normalized half goes from 100 down as
# the drive wears. What the raw half holds depends on the attribute and is
# checked against it (`silux.smart`). A name not here is anything else:
# Silux shows no life from it.
LIFE_NAMES = frozenset({
    "SSD_Life_Left", "SSD_Life_Left_Perc", "Percent_Lifetime_Remain",
    "Perc_Rated_Life_Remain", "Lifetime_Left", "Life_Remaining_Percent",
    "Remaining_Lifetime_Perc", "Lifetime_Remaining", "DriveLife_Remaining",
    "Media_Wearout_Indicator", "Wear_Leveling_Count",
    "Percent_Lifetime_Used", "Perc_Rated_Life_Used",
})
# The life names that say the life used: the raw half counts it, in percent,
# and the normalized one is what is left, so the two add up to 100.
USED_NAMES = frozenset({"Percent_Lifetime_Used", "Perc_Rated_Life_Used"})
# Families whose drivedb.h line says the raw half counts the life used though
# the name says what is left. r6366, «Crucial/Micron Client SSDs»: «-v
# 202,raw48,Percent_Lifetime_Remain // norm = max(100-raw,0); raw =
# percent_lifetime_used», from Micron's TN-FD-22, which the family cites.
RAW_COUNTS_USED = {"Crucial/Micron Client SSDs": (202,)}
# Named as a life, and still not one: 230, a WD Blue's «Media_Wearout_Indicator».
# Its normalized value reads 1 on drives almost new with some firmware
# (smartmontools ticket #1620), drivedb.h printed its raw value as a bit field
# (hex48, r5706) and now as one word (raw16, r6293), and the raw of a WD Blue
# with 112 of its 200 TB written is three words, 5199, 3910 and 5199, beside a
# normalized 20. What it holds isn't known; a raw value printed in hex is a bit
# field too, not a figure.
UNCLEAR_LIFE = (230,)
# The attributes Silux takes for a fault on any disk: sectors replaced,
# errors not corrected, sectors pending and unreadable, and transfers that
# arrived wrong.
FAULT_ATTRIBUTES = (5, 187, 197, 198, 199)
# The names drivedb.h gives them, in r6366, on the families that keep
# something there that is no fault: what the computer read and wrote,
# nothing, or what smartmontools itself doesn't know (JMicron's 187). An OCZ
# Vertex 460 in good health had «18 432 sectors it couldn't read», which were
# the GiB read from it. Its other names for them do count faults
# («Uncor_Read_Error_Ct», «Read_Failure_Blk_Ct»), and a name not here is taken
# for one: not to hide a fault for its name.
NO_FAULT_NAMES = frozenset({
    "Host_Reads_GiB", "Host_Writes_GiB", "Read_Sectors_Tot_Ct", "Write_Sectors_Tot_Ct",
    "Not_In_Use", "Unknown_JMF_Attribute",
})
# The order a family's life attributes are tried in when it names several:
# the ones Silux has read the longest first, then the rest by number.
LIFE_ORDER = (231, 233, 177, 202, 169)

# «-v ID,FORMAT,NAME» or «-v ID,FORMAT,NAME,HDD»: the last says the name is
# for that kind of drive only (in DEFAULT).
PRESET = re.compile(r"-v\s+(\d+),([^,\s]+),([^,\s]+)(?:,(\w+))?")


def tokens(source: str) -> Iterator[tuple[str, str]]:
    """The C tokens that matter: string literals, braces and commas.

    Comments are skipped only outside strings, because the warnings carry
    URLs with «//» inside.
    """
    i, n = 0, len(source)
    while i < n:
        c = source[i]
        if source.startswith("//", i):
            i = source.find("\n", i)
            i = n if i < 0 else i
        elif source.startswith("/*", i):
            end = source.find("*/", i)
            i = n if end < 0 else end + 2
        elif c == '"':
            j, out = i + 1, []
            while j < n and source[j] != '"':
                if source[j] == "\\" and j + 1 < n:
                    out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(
                        source[j + 1], source[j + 1]))
                    j += 2
                else:
                    out.append(source[j])
                    j += 1
            yield ("str", "".join(out))
            i = j + 1
        elif c in "{},":
            yield (c, c)
            i += 1
        else:
            i += 1


def entries(source: str) -> list[list[str]]:
    """Each `{ family, model, firmware, warning, presets }`, strings joined.

    The innermost braces: the file in smartmontools' drivedb branches is the
    bare list, without the array declaration that wraps it in its source.
    """
    found, current, field = [], None, None
    for kind, value in tokens(source):
        if kind == "{":
            current, field = [], ""
        elif kind == "}":
            if current is not None:
                current.append(field)
                found.append(current)
                current = None
        elif kind == "," and current is not None:
            current.append(field)
            field = ""
        elif kind == "str" and current is not None:
            field += value
    return [e for e in found if len(e) == 5]


def version(text: str) -> Optional[tuple[int, str]]:
    """(revision, date) from the file's version line; None without one."""
    for pattern in _VERSION_LINES:
        if match := pattern.search(text):
            return int(match.group(1)), match.group(2)
    return None


def unit_of(name: str) -> tuple[bool, Optional[int]]:
    """Whether an attribute's name says its unit, and the unit."""
    for pattern, unit in UNITS:
        if pattern.search(name):
            return True, unit
    return False, None


def _ordered(attributes) -> list[int]:
    return sorted(set(attributes), key=lambda a: (LIFE_ORDER.index(a) if a in LIFE_ORDER
                                                    else len(LIFE_ORDER), a))


def table(source: str) -> list[dict]:
    """Every family of disks: its patterns, the unit of its counters and its
    life attributes, in the order they're tried.

    A family's own names come first. An attribute it doesn't name keeps the
    one DEFAULT gives SSDs (177 «Wear_Leveling_Count» and 233
    «Media_Wearout_Indicator»): drivedb.h writes those lines commented out in
    a family that uses them, so that smartctl gives them the default.
    """
    found = entries(source)
    default_life = []
    for family, _model, _firmware, _warning, presets in found:
        if family == "DEFAULT":
            default_life = [int(attr) for attr, _fmt, name, kind in PRESET.findall(presets)
                            if name in LIFE_NAMES and kind in ("", "SSD")]
    rows = []
    for family, model, firmware, _warning, presets in found:
        # «$» disables an entry, «USB:» describes a bridge, and DEFAULT and
        # the version line are not drives.
        if (not model or family.startswith(("$", "USB:", "VERSION"))
                or family == "DEFAULT"):
            continue
        units, own, named, used = {}, [], set(), set(RAW_COUNTS_USED.get(family, ()))
        no_fault = set()
        for attribute, raw_format, name, _kind in PRESET.findall(presets):
            number = int(attribute)
            named.add(number)
            if number in FAULT_ATTRIBUTES and name in NO_FAULT_NAMES:
                no_fault.add(number)
            if (name in LIFE_NAMES and raw_format.startswith("raw")
                    and number not in UNCLEAR_LIFE):
                own.append(number)
                if name in USED_NAMES:
                    used.add(number)
            if number in UNIT_ATTRIBUTES and raw_format.startswith("raw"):
                known, unit = unit_of(name)
                if known:
                    units[attribute] = unit
        life = _ordered(own) + _ordered(a for a in default_life if a not in named)
        row = {"family": family, "model": model, "firmware": firmware,
               "units": units, "life": life}
        if used := sorted(a for a in used if a in own):
            row["used"] = used
        if no_fault:
            row["no_fault"] = sorted(no_fault)
        rows.append(row)
    return rows


# Compared by identity (`eq=False`): a family carries a dict, and the cache of
# `_match` keys on the database.
@dataclasses.dataclass(frozen=True, eq=False)
class Family:
    name: str
    model: re.Pattern
    firmware: Optional[re.Pattern]
    # Bytes per unit of 241, 242, 246 and 247, where its names say it.
    units: dict[int, Optional[int]]
    # The attributes that hold its life, in the order they're tried.
    life: tuple[int, ...]
    # Those of them whose raw half counts the life used (`USED_NAMES`,
    # `RAW_COUNTS_USED`): the normalized one has to be 100 minus it.
    raw_used: tuple[int, ...] = ()
    # Of `FAULT_ATTRIBUTES`, those it keeps something else in.
    no_fault: tuple[int, ...] = ()

    def matches(self, model: str, firmware: Optional[str]) -> bool:
        return bool(self.model.fullmatch(model)) and (
            self.firmware is None or bool(firmware and self.firmware.fullmatch(firmware)))


@dataclasses.dataclass(frozen=True, eq=False)
class Database:
    # "silux" for the table Silux carries, "system" for smartmontools' copy.
    origin: str
    revision: Optional[int]
    families: tuple[Family, ...]

    def family(self, model: Optional[str], firmware: Optional[str]) -> Optional[Family]:
        """The first family that matches, as smartctl takes it; None for a
        disk drivedb.h doesn't know."""
        if not model:
            return None
        return _match(self, model, firmware)


@functools.lru_cache(maxsize=64)
def _match(database: Database, model: str, firmware: Optional[str]) -> Optional[Family]:
    return next((f for f in database.families if f.matches(model, firmware)), None)


def _compiled(rows: list[dict]) -> tuple[Family, ...]:
    """The rows with their patterns compiled. drivedb.h writes POSIX
    extended expressions; one Python's `re` won't take is left out, and its
    disks are taken as unknown."""
    families = []
    for row in rows:
        try:
            model = re.compile(row["model"])
            firmware = re.compile(row["firmware"]) if row.get("firmware") else None
        except re.error:
            continue
        families.append(Family(row["family"], model, firmware,
                               {int(k): v for k, v in row["units"].items()},
                               tuple(row.get("life", ())), tuple(row.get("used", ())),
                               tuple(row.get("no_fault", ()))))
    return tuple(families)


def _system_copy() -> Optional[tuple[int, pathlib.Path]]:
    """The newest of the system's copies that says its version."""
    newest = None
    for name in SYSTEM_PATHS:
        path = pathlib.Path(name)
        try:
            with path.open("rb") as file:
                head = file.read(HEAD_BYTES).decode("utf-8", "replace")
        except OSError:
            continue
        said = version(head)
        if said and (newest is None or said[0] > newest[0]):
            newest = (said[0], path)
    return newest


@functools.lru_cache(maxsize=1)
def database() -> Database:
    """The newer of the two: the table Silux carries, or the system's
    drivedb.h when its revision is higher. A copy without a version line is
    never taken over Silux's."""
    try:
        carried = json.loads(TABLE.read_text(encoding="utf-8"))
        ours = Database("silux", carried.get("revision"), _compiled(carried["drives"]))
    except (OSError, ValueError, KeyError):
        ours = Database("silux", None, ())
    system = _system_copy()
    if system is not None and (ours.revision is None or system[0] > ours.revision):
        try:
            rows = table(system[1].read_text(encoding="utf-8", errors="replace"))
        except OSError:
            rows = []
        if rows:
            return Database("system", system[0], _compiled(rows))
    return ours
