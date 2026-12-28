"""What fails of the suite on an ARM machine, and where else it does.

As a pytest plugin (`-p what_failed`) it writes each failure, and each test
skipped with its reason, one JSON object a line, to the file `WHAT_FAILED`
names. As a program it does two things:

    what_failed.py --tests FOLDER [RUNS]    the tests that failed, for pytest's @file
    what_failed.py --table FOLDER           each one, and where else it failed

A folder has one folder for each run, `failed-…`: the suite's parts
(`failed-suite-N`, `RUNS` unless it says another) and those same tests again
(`failed-again-WHERE`).
"""

import collections
import json
import os
import pathlib
import sys

# The most of a failure's own words it keeps: their end, which says what failed.
WHY_CHARS = 3000


def pytest_configure(config):
    # In the process that gathers every worker's reports, not in each worker.
    if not hasattr(config, "workerinput"):
        config.pluginmanager.register(_Failures(os.environ["WHAT_FAILED"]), "silux-what-failed")


class _Failures:

    def __init__(self, path: str):
        self.path = pathlib.Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("")

    def pytest_collectreport(self, report):
        # A file that can't be imported has no test to fail.
        if report.failed:
            self._write({"test": report.nodeid, "when": "collect",
                         "why": str(report.longrepr)[-WHY_CHARS:]})

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self._write({"test": report.nodeid, "when": report.when,
                         "why": str(report.longrepr)[-WHY_CHARS:]})
        elif report.skipped and not hasattr(report, "wasxfail"):
            # (file, line, «Skipped: reason»).
            reason = report.longrepr[2] if isinstance(report.longrepr, tuple) else str(report.longrepr)
            self._write({"test": report.nodeid, "when": report.when,
                         "skipped": reason.removeprefix("Skipped: ")[-WHY_CHARS:]})

    def _write(self, row: dict) -> None:
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row) + "\n")


def _read(folder: pathlib.Path, runs: str, what: str = "why") -> dict[str, list[str]]:
    """Each test that failed in those runs, and why, once for each failure; or
    each one skipped, with `what` «skipped»."""
    told: dict[str, list[str]] = {}
    for path in sorted(folder.glob(f"{runs}/*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if what in row:
                told.setdefault(row["test"], []).append(row[what])
    return dict(sorted(told.items()))


def table(folder: pathlib.Path) -> str:
    suite = _read(folder, "failed-suite-*")
    again = {path.name.removeprefix("failed-again-"): _read(folder, path.name)
             for path in sorted(folder.glob("failed-again-*"))}
    lines = [f"{len(suite)} tests fail on ARM with the Qt the AppImage carries.", "",
             "| Test | " + "".join(f"{where} | " for where in again) + "Why |",
             "|---|" + "---|" * (len(again) + 1)]
    for test, whys in suite.items():
        said = [line for line in whys[0].splitlines() if line.strip()] or [""]
        # pytest marks the line that failed with «E».
        why = next((line for line in said if line.startswith("E ")), said[-1])
        marks = "".join(("fails | " if test in failed else "passes | ")
                        for failed in again.values())
        name, why = (text.replace("|", "\\|") for text in (test, why[1:].strip()[:160]))
        lines.append(f"| `{name}` | {marks}{why} |")
    skipped = _read(folder, "failed-suite-*", "skipped")
    lines += ["", f"{len(skipped)} tests are skipped there, by what each says:", ""]
    lines += [f"- {count}: {reason}" for reason, count
              in collections.Counter(whys[0] for whys in skipped.values()).most_common()]
    return "\n".join(lines)


if __name__ == "__main__":
    what, where = sys.argv[1], pathlib.Path(sys.argv[2])
    if what == "--table":
        print(table(where))
    else:
        # With none, not even an empty line: the flow repeats what a list
        # that isn't empty names, and one that names nothing is every test.
        for name in _read(where, *(sys.argv[3:] or ["failed-suite-*"])):
            print(name)
