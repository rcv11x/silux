#!/usr/bin/env python3
"""Whether the AppImages of this commit may be a release's. The CI asks it
before it builds them.

    python3 tools/check_version.py [--tag ETIQUETA]

An AppImage whose version is the one already published would offer itself
the update forever to whoever installed it. So:

- on a tag, the code has to say that very version, or nothing is built (1);
- anywhere else they are built, to be tested, and it says whether they may
  be handed out as a release's: not while the code says a version already
  published from another commit, which is every commit until the number is
  changed.

It writes `publishable=yes` or `no` where GitHub reads a step's outputs.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from silux import __version__  # noqa: E402


def git(*words: str) -> str:
    return subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True,
                          check=True, timeout=60).stdout.strip()


def tagged_commit(version: str) -> str:
    """The commit GitHub's tag of that version points to, or nothing. An
    annotated tag's comes last, after «^{}»."""
    lines = git("ls-remote", "--tags", "origin", f"refs/tags/{version}",
                f"refs/tags/{version}^{{}}").splitlines()
    return lines[-1].split()[0] if lines else ""


def verdict(version: str, tag: str, head: str, published_from: str) -> tuple[bool, bool, str]:
    """Whether to build, whether a release may be made from it, and why."""
    if tag and tag != version:
        return False, False, (f"la etiqueta es «{tag}» y el código dice {version}: no se construye "
                              "nada. Cambia `__version__` en silux/__init__.py antes de etiquetar")
    if published_from and published_from != head:
        return True, False, (f"la {version} ya está publicada desde otro commit: estas AppImage son "
                             "solo para probar. Para publicar, cambia antes `__version__`")
    return True, True, f"se puede publicar como {version}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tag", default="", help="la etiqueta que se construye, si es una")
    args = parser.parse_args(argv)
    build, publishable, why = verdict(__version__, args.tag, git("rev-parse", "HEAD"),
                                      tagged_commit(__version__))
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as file:
            file.write(f"publishable={'yes' if publishable else 'no'}\n")
    kind = "error" if not build else "notice" if publishable else "warning"
    print(f"::{kind}::{why}" if os.environ.get("GITHUB_ACTIONS") else why)
    return 0 if build else 1


if __name__ == "__main__":
    sys.exit(main())
