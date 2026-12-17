#!/usr/bin/env python3
"""Make the shells' completion scripts from Silux's options.

    python3 tools/gen_completions.py            # write silux/completions/silux.*
    python3 tools/gen_completions.py --check    # fail if any of them is behind

The options are those of `--help` (`options.whole_parser`), with their help in
English, the terminal's language. shtab <https://github.com/tqdm/shtab>, in the
`dev` group, writes the scripts; Silux itself never imports it. Run it after
changing an option, its values or its help; a test compares.

shtab completes one value an option. `--only` takes several, comma-separated,
so each shell gets a function of its own for it.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux import cli, i18n, options  # noqa: E402
from silux.completions import COMMANDS, SHELLS, ZSH_EVAL, ZSH_FPATH  # noqa: E402

FOLDER = ROOT / "silux" / "completions"
FILES = ("--report", "--send", "--screenshot")

# The part of `--only` before its last comma stays; after it, the sections
# not written yet.
SECTIONS = {
    "bash": """\
_silux_sections() {
  local before="" section
  [[ $1 == *,* ]] && before="${1%,*},"
  for section in @SECTIONS@; do
    [[ ,$before == *",$section,"* ]] && continue
    [[ $before$section == "$1"* ]] && echo "$before$section"
  done
}""",
    "zsh": """\
_silux_sections() {
  _values -s , section @SECTIONS@
}""",
    "fish": """\
function _silux_sections
  set -l before (string replace -r '[^,]*$' '' -- (commandline -ct))
  for section in @SECTIONS@
    string match -q -- "*,$section,*" ",$before"; or echo "$before$section"
  end
end""",
}


def parser() -> argparse.ArgumentParser:
    """The help's parser, with what completes each value."""
    import shtab

    found = options.whole_parser()
    found.prog = "silux"
    for action in found._actions:
        if set(FILES) & set(action.option_strings):
            action.complete = shtab.FILE
        elif "--page" in action.option_strings:
            # Its help lists them, and the window checks them.
            action.choices = options.PAGES
        elif "--only" in action.option_strings:
            action.complete = {"bash": "_silux_sections", "zsh": "_silux_sections",
                               "fish": "(_silux_sections)"}
    return found


def make(shell: str) -> str:
    import shtab

    with i18n.speaking(i18n.TERMINAL):
        preamble = SECTIONS[shell].replace("@SECTIONS@", " ".join(cli.SECTIONS))
        text = shtab.complete(parser(), shell, preamble={shell: preamble})
    # `silux-gui`, a package's other command, takes the same options.
    other = COMMANDS[1]
    if shell == "bash":
        text += f"\ncomplete -o bashdefault -F _shtab_silux {other}"
    elif shell == "zsh":
        # In a folder of `fpath` the first line says for which commands; with
        # `eval`, shtab registers only its own.
        text = text.replace("#compdef silux\n", f"{ZSH_FPATH}\n", 1)
        text = text.replace("\ntypeset -A opt_args\n", f"""
if [[ $zsh_eval_context[-1] == eval ]] && (( $+functions[compdef] )); then
{ZSH_EVAL}
fi

typeset -A opt_args
""", 1)
    else:
        text += f"\ncomplete -c {other} -w silux"
    return "\n".join(line.rstrip() for line in text.splitlines()).strip("\n") + "\n"


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--check", action="store_true", help="write nothing; fail if one is behind")
    check = args.parse_args().check
    behind = []
    for shell in SHELLS:
        path, text = FOLDER / f"silux.{shell}", make(shell)
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        behind.append(path.name)
        if not check:
            path.write_text(text, encoding="utf-8")
    print(("behind: " if check else "written: ") + ", ".join(behind) if behind
          else "up to date")
    return 1 if check and behind else 0


if __name__ == "__main__":
    sys.exit(main())
