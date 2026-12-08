# Contributing

Thanks for wanting to help. This page is the short version; the full guide,
with the rules that are never broken, is [AGENTS.md](AGENTS.md), and the
reason behind each convention is in
[docs/convenciones.md](docs/convenciones.md) (in Spanish).

## The most useful contribution: your machine's report

Silux gets better with every machine it sees. Open it, go to Settings →
"Send my report…", look it over and press "Send"; or save it and attach it
to an [issue](https://github.com/rcv11x/silux/issues/new/choose). From the
terminal:

```bash
./silux-x86_64.AppImage --report report.md
```

The report leaves out the machine's name, its addresses and serial numbers,
but read it before publishing. Its annex lets the tests replay your machine.

## Setting up

```bash
uv sync --extra gui
uvx pre-commit install       # ruff on every commit, as the CI runs it
QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"
QT_QPA_PLATFORM=offscreen uv run pytest -m a_solas
```

Use `-n 4` at most: each worker loads Qt, and more can exhaust the memory
of an ordinary machine. The floor is Python 3.10: passing on a recent
Python says nothing about 3.10, and the CI runs both.

## Changes

- One branch per topic, from `master`, and a pull request.
- What touches privileges (the helper, polkit, what is read as root) is
  proposed in an issue before it is written.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/),
  in English and short: `fix(providers/hwmon): what changes`. One commit
  per logical change, with its test.
- New code, comments and docstrings in English, PEP 8. Comments say why the
  code is the way it is, not what it does, and never name a person or a
  specific machine: that goes in the test or its dump.
- The interface is in Spanish and English (`silux/db/lang/`). Logic never
  decides on a translated text, and `_()` is never called in a module
  constant.

## Tests

- A check nobody has seen fail is not a check: run each new test against
  the case it is meant to catch.
- A new value is not done until a test sees it on screen, on a real page.
- No test builds by hand a state the real program cannot produce.
- A test that reads the machine running it does not require finding
  something specific: CI machines have none of it.
- A visual change is checked in a screenshot, never only in the code: see
  «Screenshots» in [AGENTS.md](AGENTS.md).

## Reporting a security problem

Privately, as [SECURITY.md](SECURITY.md) says.
