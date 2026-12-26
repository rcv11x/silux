#!/usr/bin/env python3
"""The names and the comments of the code that are still in Spanish.

New code is in English (AGENTS.md). What was written before that rule is
listed in `tests/fixtures/spanish_code.json`, file by file, and the list can
only get shorter: `tests/test_code_language.py` fails with a name or a comment
that isn't on it, and with one that is and is gone.

    python3 tools/code_language.py            # what isn't on the list
    python3 tools/code_language.py --write    # takes off it what is gone
    python3 tools/code_language.py --pending  # how much is left, by files

Moving old code to another file is the only thing that adds to a file's part:
`--write` takes it, as long as no name is more times in the whole than before.
"""

from __future__ import annotations

import argparse
import ast
import collections
import io
import json
import pathlib
import re
import sys
import tokenize
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDERS = ("silux", "tests", "tools", "server", "native")
LIST = ROOT / "tests" / "fixtures" / "spanish_code.json"
WORDS = ROOT / "tests" / "fixtures" / "spanish_words.txt"
# What a file has: how many times each name is given, and its comments and
# docstrings in Spanish, counted together.
PROSE = "comments"

_PARTS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
# The commonest words of each, that tell a comment's language.
_SPANISH = frozenset(
    "que los las una con por para del como pero esta este sin mas cuando porque hay sus son tiene solo "
    "donde cada aqui asi todo toda otra otro nada segun sobre entre desde hasta antes tambien muy ese esa "
    "esto eso unos unas ya se la el lo de en un al si es no ni su y o".split())
_ENGLISH = frozenset(
    "the and that with for from this which are not its when one what only of to is it as by or be an if so "
    "has have where than they a in on at no".split())
_QUOTED = re.compile(r"«[^»]*»|`[^`]*`|\"[^\"]*\"")

Found = dict[str, dict[str, int]]


def _plain(text: str) -> str:
    return "".join(letter for letter in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(letter))


def spanish_words() -> frozenset[str]:
    return frozenset(line for line in WORDS.read_text(encoding="utf-8").splitlines()
                     if line and not line.startswith("#"))


def is_spanish_name(name: str, words: frozenset[str]) -> bool:
    """One with a letter English hasn't, or with any word on the list."""
    return not name.isascii() or any(part.lower() in words for part in _PARTS.findall(name))


def is_spanish_prose(text: str) -> bool:
    """What it quotes doesn't count: a text of the interface, a name."""
    text = _QUOTED.sub(" ", text)
    words = re.findall(r"[a-z]+", _plain(text).lower())
    spanish = sum(word in _SPANISH for word in words)
    return spanish > sum(word in _ENGLISH for word in words)


def names(tree: ast.AST):
    """Every name the code gives, once for each time: not where it is used."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node.name
        elif isinstance(node, ast.arg):
            yield node.arg
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            yield node.id
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            yield node.attr
        elif isinstance(node, (ast.ExceptHandler, ast.alias)):
            yield (node.name if isinstance(node, ast.ExceptHandler) else node.asname) or ""


def prose(source: str, tree: ast.AST):
    """The docstrings, and the comments, those of lines that follow as one."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield ast.get_docstring(node) or ""
    last, block = -1, []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        line = token.start[0]
        if line != last + 1:
            yield " ".join(block)
            block = []
        block.append(token.string.lstrip("#! "))
        last = line
    yield " ".join(block)


def in_source(source: str, words: frozenset[str], file_name: str = "") -> dict[str, int]:
    tree = ast.parse(source)
    found = collections.Counter(name for name in [file_name, *names(tree)] if is_spanish_name(name, words))
    if comments := sum(is_spanish_prose(text) for text in prose(source, tree)):
        found[PROSE] = comments
    return dict(sorted(found.items()))


def in_the_code() -> Found:
    words = spanish_words()
    found = {}
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*.py")):
            if here := in_source(path.read_text(encoding="utf-8"), words, path.stem):
                found[path.relative_to(ROOT).as_posix()] = here
    return found


def listed(text: str | None = None) -> Found:
    return json.loads(LIST.read_text(encoding="utf-8") if text is None else text)


def total(found: Found) -> collections.Counter:
    whole: collections.Counter = collections.Counter()
    for here in found.values():
        whole.update(here)
    return whole


def more(found: Found, before: Found) -> list[str]:
    """What there is over what there was, file by file."""
    return [f"{file}: {name}" + (f" ({times}, {had} before)" if had else "")
            for file, here in found.items() for name, times in here.items()
            if times > (had := before.get(file, {}).get(name, 0))]


def grown(found: Found, before: Found) -> list[str]:
    """What there is more of in the whole, wherever it is."""
    return sorted((total(found) - total(before)).keys())


def written(found: Found) -> str:
    lines = [f"  {json.dumps(file)}: {json.dumps(here, ensure_ascii=False)}" for file, here in found.items()]
    return "{\n" + ",\n".join(lines) + "\n}\n"


def pending(found: Found) -> str:
    """How much is left, by files, the most first."""
    rows = sorted(((sum(times for name, times in here.items() if name != PROSE),
                    sum(name != PROSE for name in here), here.get(PROSE, 0), file)
                   for file, here in found.items()), reverse=True)
    lines = [f"{'names':>6} {'distinct':>8} {'comments':>8}  file"]
    lines += [f"{times:>6} {distinct:>8} {comments:>8}  {file}" for times, distinct, comments, file in rows]
    sums = [sum(row[column] for row in rows) for column in range(3)]
    lines.append(f"{sums[0]:>6} {sums[1]:>8} {sums[2]:>8}  {len(rows)} files")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--write", action="store_true", help="take off the list what is gone")
    parser.add_argument("--pending", action="store_true", help="how much is left, by files")
    args = parser.parse_args(argv)
    found = in_the_code()
    if args.pending:
        print(pending(found))
        return 0
    before = listed()
    if args.write:
        if new := grown(found, before):
            print("This is new, and the list only gets shorter: in English, please.\n  "
                  + "\n  ".join(new), file=sys.stderr)
            return 1
        LIST.write_text(written(found), encoding="utf-8")
        return 0
    new = more(found, before)
    print("\n".join(new))
    return 1 if new else 0


if __name__ == "__main__":
    raise SystemExit(main())
