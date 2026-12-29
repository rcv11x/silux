"""Command line help in the interface language.

Shared by the terminal (`cli.py`) and the window (`ui/app.py`). Options are
in English only, one way to say each thing, and everything `--help` prints
comes from `db/lang`, including the parts
argparse writes in English on its own («usage», «options», «show this help
message and exit»).

There is one help, the window's and the terminal's (`help_text`). No Qt
here: it must work without a display, PySide6, or a CPU Qt can start on.
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from typing import Iterable, Optional

from .i18n import _

# The window's options. Written here, not read from `ui/app.py`'s parser,
# because that module loads Qt as it is imported, and choosing between the
# window and the terminal must not need Qt. A test checks them against the
# window's parser.
WINDOW_OPTIONS = frozenset((
    "--interval", "--dark", "--light", "--compact", "--accent", "--font-scale", "--size",
    "--anonymous", "--verbose", "--screenshot", "--samples", "--page", "--tab", "--welcome"))
# What every `Parser` has, the window's and the terminal's.
HELP_OPTIONS = frozenset(("-h", "--help"))
# The widest the help gets, however wide the terminal: longer lines read
# badly.
HELP_MAX_WIDTH = 100


def help_width() -> int:
    """Where all of the help breaks, its options and its paragraphs alike:
    the terminal's width, up to `HELP_MAX_WIDTH`, one column short of it
    as argparse leaves."""
    import shutil

    # On a console that doesn't know its size, Python 3.10 says 0.
    return min(shutil.get_terminal_size().columns or 80, HELP_MAX_WIDTH) - 1
# The font sizes `--font-scale` takes, in English like the options, and the
# value the preferences keep for each.
FONT_SCALES = {"auto": "auto", "normal": "normal", "large": "grande", "larger": "mayor", "largest": "máximo"}
# The Performance tabs `--tab` opens: the keys of `ui.pages.benchmarks.TABS`,
# written here because that module loads Qt. A test keeps them equal.
BENCHMARK_TABS = ("cpu", "memory", "disk")
# The pages `--page` opens, by their key in the window's menu without its
# «nav.»: the sections `--only` takes, Settings and About. Tests keep them equal.
PAGES = ("home", "cpu", "caches", "board", "memory", "graphics", "storage", "network",
         "devices", "battery", "system", "benchmark", "sensors", "settings", "about")


class _Format(argparse.RawDescriptionHelpFormatter):
    """argparse's formatter, with «usage:» translated, the epilog kept as
    written, and the help's width (`help_width`) for the options too."""

    def __init__(self, prog, *args, **kwargs):
        kwargs["width"] = help_width()
        super().__init__(prog, *args, **kwargs)

    def add_usage(self, usage, actions, groups, prefix=None):  # noqa: D401
        return super().add_usage(usage, actions, groups, prefix=_("cli.usage"))

    def _format_action_invocation(self, action):
        # «-r, --report [FILE]», as Python 3.13 writes it; up to 3.12 it was
        # «-r [FILE], --report [FILE]», and the compat AppImage runs 3.10.
        if not action.option_strings or action.nargs == 0:
            return super()._format_action_invocation(action)
        value = self._format_args(action, self._get_default_metavar_for_optional(action))
        return f"{', '.join(action.option_strings)} {value}"


class Parser(argparse.ArgumentParser):
    """An `ArgumentParser` that speaks the interface language, and whose
    `--help` is the one help (`help_text`), the window's and the terminal's
    alike."""

    def __init__(self, prog: str) -> None:
        super().__init__(prog=prog, formatter_class=_Format, add_help=False)
        # HELP_OPTIONS.
        self.add_argument("-h", "--help", action="help", help=_("cli.help"))

    def format_help(self) -> str:
        return help_text()

    def error(self, message: str):  # noqa: D401
        """argparse's error with its prefix translated; the message itself
        stays as argparse wrote it."""
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: {_('cli.error')}: {message}\n")


def add_window_options(everyday, testers) -> None:
    """The window's options: what anyone uses in `everyday`, what only
    screenshots use in `testers`. Both are the parser itself, or two groups
    of the help."""
    from .settings import ACCENTS

    everyday.add_argument("--interval", type=float, metavar=_("cli.metavar.seconds"),
                          help=_("gui.opt.interval"))
    everyday.add_argument("--dark", action="store_true", help=_("gui.opt.dark"))
    everyday.add_argument("--light", action="store_true", help=_("gui.opt.light"))
    everyday.add_argument("--compact", action="store_true", help=_("gui.opt.compact"))
    everyday.add_argument("--accent", choices=ACCENTS, help=_("gui.opt.accent"))
    everyday.add_argument("--font-scale", metavar=_("gui.metavar.size"),
                          choices=tuple(FONT_SCALES), help=_("gui.opt.fontscale"))
    everyday.add_argument("--size", metavar=_("gui.metavar.window"), help=_("gui.opt.size"))
    everyday.add_argument("--screenshot", metavar=_("cli.metavar.file"),
                          help=_("gui.opt.screenshot"))
    everyday.add_argument("--page", metavar=_("gui.metavar.page"),
                          help=_("gui.opt.page").format(pages=", ".join(PAGES)))
    everyday.add_argument("--tab", choices=BENCHMARK_TABS, help=_("gui.opt.tab"))
    testers.add_argument("--samples", type=int, metavar="N", help=_("gui.opt.samples"))
    testers.add_argument("--welcome", type=int, choices=(1, 2, 3), metavar="N",
                         help=_("gui.opt.welcome"))


def add_both_options(target) -> None:
    """What the window and the terminal both take."""
    target.add_argument("--anonymous", action="store_true", help=_("gui.opt.anonymous"))
    target.add_argument("--verbose", action="store_true", help=_("gui.opt.verbose"))


def window_parser() -> Parser:
    """The window's options, in English only.

    Here and not in `ui/app.py` so they can be read without Qt. The texts
    are in the language the caller set.
    """
    window, _terminal = how_to_call()
    parser = Parser(prog=window)
    add_window_options(parser, parser)
    add_both_options(parser)
    return parser


def help_text() -> str:
    """The one help: how to open the window and how to use the terminal,
    their options, the testers' at the end, examples and exit codes."""
    return whole_parser().format_help()


def whole_parser() -> argparse.ArgumentParser:
    """Every option, the window's and the terminal's, in the help's groups:
    what `help_text` writes and `tools/gen_completions.py` completes.

    It loads no Qt, so `--help` works on a server with no graphics
    libraries, with a display or without one.
    """
    from .cli import add_terminal_options, add_version

    window, terminal = how_to_call()
    option = _("help.metavar.option")
    usage = f"{window} [{option}]..."
    description = _("help.description")
    if terminal != window:
        # Two commands (pip, the source): each says what it opens.
        usage += "\n" + " " * len(_("cli.usage")) + f"{terminal} [{option}]..."
        description = _("help.description.two").format(window=window, terminal=terminal)
    parser = argparse.ArgumentParser(prog=window, usage=usage, add_help=False,
                                     description=_paragraph(description),
                                     epilog=_help_epilog(), formatter_class=_Format)
    window_group = parser.add_argument_group(_("help.window"))
    everyday = parser.add_argument_group(_("help.terminal"))
    both = parser.add_argument_group(_("help.both"))
    testers = parser.add_argument_group(_("help.testers"))
    add_terminal_options(everyday, testers)
    add_version(everyday)
    add_window_options(window_group, testers)
    add_both_options(both)
    both.add_argument("-h", "--help", action="store_true", help=_("cli.help"))
    return parser


def terminal_options() -> frozenset[str]:
    """The terminal's options, from its parser."""
    from .cli import build_parser

    return frozenset(s for action in build_parser()._actions for s in action.option_strings)


def _named(name: str, known: Iterable[str]) -> bool:
    """Whether `name` is one of `known` as argparse reads it: the whole name,
    or a prefix only one of them starts with."""
    known = tuple(known)
    return name in known or sum(option.startswith(name) for option in known) == 1


def sides(argv: Iterable[str]) -> tuple[list[str], list[str]]:
    """The options in `argv` only the window has and those only the
    terminal has, each as it was written (without its `=value`). One both
    have, `--help`, is neither; after `--`, nothing is an option."""
    terminal = terminal_options() - HELP_OPTIONS
    window_only, terminal_only = WINDOW_OPTIONS - terminal, terminal - WINDOW_OPTIONS
    for_window: list[str] = []
    for_terminal: list[str] = []
    for token in argv:
        if token == "--":
            break
        if token.startswith("--"):
            name = token.split("=", 1)[0]
        elif token.startswith("-") and len(token) > 1:
            # A one-letter option, maybe with others or its value after it
            # («-sw», «-w2»): the first letter is the option.
            name = token[:2]
        else:
            continue
        in_window, in_terminal = _named(name, window_only), _named(name, terminal_only)
        if in_window and not in_terminal:
            for_window.append(name)
        elif in_terminal and not in_window:
            for_terminal.append(name)
    return for_window, for_terminal


def window_clash(args) -> Optional[str]:
    """Why the window's options given don't go together, or None."""
    if args.dark and args.light:
        return _("gui.clash.theme")
    for dest, name in (("samples", "--samples"), ("welcome", "--welcome")):
        if getattr(args, dest) is not None and not args.screenshot:
            return _("cli.clash.needs").format(option=name, needed="--screenshot")
    # Only a screenshot is covered: the window itself reads the disks to test
    # and keeps its history by their real names. It opened with everything in
    # view and said nothing.
    if args.anonymous and not args.screenshot:
        return _("gui.clash.anonymous")
    return None


def mixed(window: list[str], terminal: list[str]) -> Optional[str]:
    """What to say when the window's options and the terminal's come
    together, or None. Nothing is run then: neither does half of it."""
    if not (window and terminal):
        return None
    return _("launch.mixed").format(window=", ".join(dict.fromkeys(window)),
                                    terminal=", ".join(dict.fromkeys(terminal)))


def how_to_call() -> tuple[str, str]:
    """How to run the window and the terminal from wherever Silux runs.

    The AppImage file and `--cli`; with pip, the package's two commands; from
    a checkout, the two modules. The help's examples use them so they can be
    copied as they are.
    """
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        file_name = "./" + os.path.basename(appimage)
        return file_name, file_name
    program = os.path.basename(sys.argv[0] if sys.argv else "")
    if program in ("silux", "silux-gui"):
        return "silux-gui", "silux"
    return "python3 -m silux.ui.app", "python3 -m silux.cli"


def _examples(rows: list[tuple[str, str]]) -> str:
    """Commands and what they do, in two aligned columns whatever the
    command's length (`python3 -m silux.cli` or an AppImage renamed to
    something long), what they do wrapped within the help's width."""
    width = max(len(order) for order, _text in rows) + 3
    total = help_width()
    if total - 2 - width < 24:
        # Too long a command for a column beside it: what it does, below.
        return "\n".join(f"  {order}\n" + textwrap.fill(text, total, initial_indent=" " * 6,
                                                        subsequent_indent=" " * 6)
                         for order, text in rows)
    indent = " " * (2 + width)
    room = total - len(indent)
    lines = []
    for order, text in rows:
        wrapped = textwrap.wrap(text, room) or [""]
        lines.append(f"  {order.ljust(width)}{wrapped[0]}")
        lines.extend(indent + more for more in wrapped[1:])
    return "\n".join(lines)


def _paragraph(text: str) -> str:
    """A paragraph of the help within its width, a link never cut."""
    return textwrap.fill(text, help_width(), break_long_words=False, break_on_hyphens=False)


def _help_epilog() -> str:
    """The help's examples, its exit codes and what the report leaves out.
    Every terminal example has something that chooses the terminal: in the
    AppImage the window and the terminal are the same file."""
    window, terminal = how_to_call()
    everything = f"{terminal} --cli" if terminal == window else terminal
    rows = [(window, _("cli.example.window")),
            (everything, _("cli.example.all")),
            (f"{terminal} -r {_('cli.example.reportfile')}", _("cli.example.report")),
            (f"{terminal} -s -w", _("cli.example.sensors")),
            (f"{terminal} -j", _("cli.example.json")),
            (f"{terminal} --get board.name", _("cli.example.get")),
            (f"{terminal} --send", _("cli.example.send"))]
    return "\n\n".join([_("cli.epilog.title") + "\n" + _examples(rows),
                        _paragraph(_("help.exit")),
                        _paragraph(_("cli.epilog.report")) + "\n" + _paragraph(_("help.bugs"))])
