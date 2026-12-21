"""User preferences, saved on disk.

A dataclass and a JSON file where XDG says. A corrupt file, or one from a
newer version, falls back to the defaults instead of breaking startup.
"""

from __future__ import annotations

import json
import os
import pathlib
from dataclasses import asdict, dataclass, field, fields, replace
from typing import Any, Mapping, Optional


def config_dir() -> pathlib.Path:
    base = os.environ.get("XDG_CONFIG_HOME") or (pathlib.Path.home() / ".config")
    return pathlib.Path(base) / "silux"


def config_path() -> pathlib.Path:
    return config_dir() / "settings.json"


def system_language(environ: Optional[Mapping[str, str]] = None) -> str:
    """Spanish when the system is in Spanish, English otherwise.

    Reads the same variables as gettext, in its order: LANGUAGE (a list, the
    first wins), LC_ALL, LC_MESSAGES and LANG.
    """
    env = os.environ if environ is None else environ
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = (env.get(variable) or "").split(":")[0].strip().lower()
        if value:
            return "es" if value.startswith("es") else "en"
    return "en"


# The accent colours, the first by default; their tones are in `ui/theme.py`.
ACCENTS = ("amber", "blue", "green", "raspberry", "purple")


@dataclass(frozen=True)
class Preferences:
    interval_s: float = 1.0
    # Charts glide between samples instead of jumping, and the sidebar's and
    # tabs' marks slide. Nothing more is read, the four visible charts just
    # repaint more often (about 2 % of a desktop core).
    fluid_charts: bool = True
    theme: str = "system"                 # system | light | dark
    temperature_unit: str = "c"           # c | f
    density: str = "normal"               # spacious | normal | compact
    # «auto» suits the window's size (`theme.letter_size`).
    font_scale: str = "auto"              # auto | normal | grande | mayor | máximo
    # Set once a size saved with the old steps has been put in the new ones
    # (`_in_the_new_steps`): chosen after that, it stays as chosen.
    font_scale_migrated: bool = True
    # One of ACCENTS. They once had Spanish names: an old «azul» is no
    # choice, and gives the default. «red» became «raspberry», the same choice
    # in a tone apart from what is red for a fault.
    accent: str = "amber"
    # Link speeds are quoted in bits and download speeds in bytes; people
    # checking against a speed test want bits.
    network_unit: str = "bytes"           # bytes | bits
    show_all_features: bool = False
    # Asks GitHub for the latest version on opening, sending nothing about
    # the machine (docs/arquitectura.md#el-actualizador).
    check_updates: bool = True
    # Set once check_updates has been switched on for files from before it
    # was on by default: switched off after that, it stays off.
    check_updates_migrated: bool = True
    # Empty follows the system's language (`system_language`).
    language: str = field(default_factory=lambda: system_language())
    # One width per sensor tree column; empty sizes them to their content.
    sensor_columns: tuple[int, ...] = ()
    # Sensor tree branches the user folded. Folded ones are stored because
    # most branches are open, so an empty list means «leave it as it was».
    sensor_collapsed: tuple[str, ...] = ()
    # Branches the user opened among those that start folded (long ones,
    # idle ones). Anything in neither list follows the default rule, which
    # can change between versions without overriding the user's choice.
    sensor_expanded: tuple[str, ...] = ()
    window_width: int = 900
    window_height: int = 680
    # The Home notice about data missing for lack of permissions, dismissed
    # with «Don't show again». The status bar link stays.
    permission_notice_dismissed: bool = False
    # The welcome of the first time, seen (or skipped).
    welcome_shown: bool = False
    # The sidebar folded to its icons.
    nav_folded: bool = False
    # The drive Storage's tiles show: its model and size (and its name
    # between two alike); empty for every drive.
    storage_disk: str = ""
    # The sensors pinned on top of the tree, by key, in their order.
    sensor_pinned: tuple[str, ...] = ()
    # Each sensor's last-minute curve in Sensores («Curvas»).
    sensor_curves: bool = True
    # The version that last opened, and the one whose report the sidebar asks
    # for after an update (empty once sent or dismissed).
    last_run_version: str = ""
    report_pending: str = ""
    # Whether the charts' history is kept on disk at all (decided by the
    # author on 16 December: on by default). Off, the charts aren't saved
    # and show only the points they hold in memory, as before it.
    history_on: bool = True
    # How long the charts' history keeps each tier (`history_store.TIERS`):
    # decided by the author on 13 December, 6 hours of seconds, 7 days of
    # minutes and a year of hours. The hours can keep nothing.
    history_seconds_hours: int = 6
    history_minutes_days: int = 7
    history_hours_days: int = 365

    # -- validation ---------------------------------------------------------

    def normalized(self) -> "Preferences":
        from .i18n import available

        return replace(
            self,
            interval_s=min(10.0, max(0.2, float(self.interval_s))),
            fluid_charts=_yes_or_no(self.fluid_charts, True),
            theme=self.theme if self.theme in ("system", "light", "dark") else "system",
            accent=("raspberry" if self.accent == "red"
                    else self.accent if self.accent in ACCENTS else ACCENTS[0]),
            temperature_unit="f" if self.temperature_unit == "f" else "c",
            density=self.density if self.density in ("spacious", "normal", "compact") else "normal",
            font_scale=(self.font_scale
                        if self.font_scale in ("normal", "grande", "mayor", "máximo")
                        else "auto"),
            font_scale_migrated=_yes_or_no(self.font_scale_migrated, True),
            network_unit="bits" if self.network_unit == "bits" else "bytes",
            show_all_features=_yes_or_no(self.show_all_features, False),
            check_updates=_yes_or_no(self.check_updates, True),
            check_updates_migrated=_yes_or_no(self.check_updates_migrated, True),
            language=(str(self.language).lower()
                      if str(self.language).lower() in available() else system_language()),
            sensor_columns=tuple(min(900, max(30, int(w))) for w in (self.sensor_columns or ())),
            sensor_collapsed=tuple(str(c) for c in (self.sensor_collapsed or ()))[:400],
            sensor_expanded=tuple(str(c) for c in (self.sensor_expanded or ()))[:400],
            # Only a rough clamp here; the window sets the real floor, knowing
            # which density is active.
            window_width=min(3840, max(380, int(self.window_width))),
            window_height=min(2160, max(320, int(self.window_height))),
            permission_notice_dismissed=_yes_or_no(self.permission_notice_dismissed, False),
            welcome_shown=_yes_or_no(self.welcome_shown, False),
            nav_folded=_yes_or_no(self.nav_folded, False),
            storage_disk=str(self.storage_disk or "")[:300],
            sensor_pinned=tuple(str(k) for k in (self.sensor_pinned or ()))[:100],
            sensor_curves=_yes_or_no(self.sensor_curves, True),
            last_run_version=str(self.last_run_version or "")[:40],
            report_pending=str(self.report_pending or "")[:40],
            history_on=_yes_or_no(self.history_on, True),
            history_seconds_hours=_one_of(self.history_seconds_hours, HISTORY_SECONDS_HOURS, 6),
            history_minutes_days=_one_of(self.history_minutes_days, HISTORY_MINUTES_DAYS, 7),
            history_hours_days=_one_of(self.history_hours_days, HISTORY_HOURS_DAYS, 365),
        )

    @property
    def history_keeps(self) -> dict[str, int]:
        """What the history keeps of each tier, in seconds, by its table."""
        return {"seconds": self.history_seconds_hours * 3600,
                "minutes": self.history_minutes_days * 86400,
                "hours": self.history_hours_days * 86400}

    @property
    def fahrenheit(self) -> bool:
        return self.temperature_unit == "f"

    @property
    def interval_ms(self) -> int:
        return int(round(self.interval_s * 1000))


# The spans Settings offers for each tier of the charts' history: none longer
# than the decided ones for seconds and minutes, which for 29 series already
# take most of the 64 MB cap (24 hours of seconds alone would be 107 MB; 30
# days of minutes, 54).
HISTORY_SECONDS_HOURS = (1, 6)
HISTORY_MINUTES_DAYS = (1, 7)
HISTORY_HOURS_DAYS = (0, 30, 90, 365)


def _one_of(setting_value: Any, allowed: tuple[int, ...], default: int) -> int:
    """One of the choices offered: the default for what isn't a number or
    is below zero, and for a number not offered, the next one up (the
    longest past them all). A hand-edited 12 hours, or a choice of a later
    Silux, isn't shortened into deleting what it kept; a damaged -1 isn't
    taken for «none», which deleted a year of hours."""
    if isinstance(setting_value, bool):
        return default
    try:
        value = int(setting_value)
    except (TypeError, ValueError, OverflowError):
        return default
    if value < 0:
        return default
    return next((choice for choice in sorted(allowed) if choice >= value), max(allowed))


def _yes_or_no(setting_value: Any, default: bool) -> bool:
    """A yes or a no, without taking any non-empty value for a yes.

    `bool("false")` is True: a hand-edited `"fluid_charts": "false"` used to
    turn smooth motion on.
    """
    if isinstance(setting_value, bool):
        return setting_value
    if isinstance(setting_value, (int, float)) and setting_value in (0, 1):
        return bool(setting_value)
    if isinstance(setting_value, str) and setting_value.strip().lower() in ("true", "false"):
        return setting_value.strip().lower() == "true"
    return default


def load() -> Preferences:
    """The saved preferences, field by field.

    An unreadable file, or one that isn't a JSON object, gives the defaults;
    a bad field keeps its default without spoiling the rest, and one no longer
    kept (the update channel, before the rolling release) is left out.
    """
    try:
        raw: Any = json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Preferences()
    if not isinstance(raw, dict):
        return Preferences()
    base = Preferences()
    valid: dict[str, Any] = {}
    for pref_field in fields(Preferences):
        if pref_field.name not in raw:
            continue
        try:
            replace(base, **{pref_field.name: raw[pref_field.name]}).normalized()
        except (TypeError, ValueError, OverflowError):
            continue
        valid[pref_field.name] = raw[pref_field.name]
    # Saved preferences from before the welcome existed: not the first time.
    valid.setdefault("welcome_shown", True)
    if "check_updates_migrated" not in raw:
        # Saved when checking was off by default: on, this once.
        valid.update(check_updates=True, check_updates_migrated=True)
    if "font_scale_migrated" not in raw:
        valid.update(font_scale=_in_the_new_steps(valid.get("font_scale")),
                     font_scale_migrated=True)
    return Preferences(**valid).normalized()


def _in_the_new_steps(saved) -> str:
    """A letter size saved when «normal» was a 13 % smaller than now. The
    old default, «grande», was saved along with any other setting, so it
    tells nothing of what anyone chose: it is the new default, which in a
    usual window is that same size. The next one up keeps its size under the
    name it has now. The smallest grows: it read too small."""
    if not isinstance(saved, str):
        return "auto"
    return {"grande": "auto", "mayor": "grande"}.get(saved, saved)


def save(preferences: Preferences) -> bool:
    """Save and say whether it worked. Failing is not fatal."""
    try:
        config_dir().mkdir(parents=True, exist_ok=True)
        # Write and rename, so a power cut can't leave half a JSON.
        temporary = config_path().with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(asdict(preferences.normalized()), indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(config_path())
        return True
    except OSError:
        return False
