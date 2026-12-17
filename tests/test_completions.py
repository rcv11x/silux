"""The shells' completion of Silux's options: the scripts are the ones its
options make, they complete what they should in each shell, and
`--completion` prints them."""

import importlib.util
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from silux import cli, completions, options
from tests.test_terminal_language import _run

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "silux" / "completions"


def shell(name: str, *args: str) -> str:
    """What the shell prints, with nothing of whoever runs the tests."""
    with tempfile.TemporaryDirectory() as home:
        done = subprocess.run([shutil.which(name), *args], capture_output=True, text=True,
                              timeout=60, cwd=home,
                              env={"HOME": home, "PATH": os.environ["PATH"], "TERM": "dumb"})
    if done.returncode:
        raise AssertionError(f"{name}: {done.stderr}")
    return done.stdout


class TestTheScripts(unittest.TestCase):

    def test_they_are_what_the_options_make(self):
        if importlib.util.find_spec("shtab") is None:
            self.skipTest("needs shtab, in the dev group")
        spec = importlib.util.spec_from_file_location("gen_completions",
                                                      ROOT / "tools" / "gen_completions.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        for name in completions.SHELLS:
            with self.subTest(shell=name):
                self.assertEqual((FOLDER / f"silux.{name}").read_text(encoding="utf-8"),
                                 tool.make(name),
                                 "run tools/gen_completions.py")

    def test_every_option_is_in_the_three(self):
        # Without shtab too, as an option may be added where it isn't.
        for name in completions.SHELLS:
            text = completions.script(name)
            for action in options.whole_parser()._actions:
                option = action.option_strings[-1]
                written = f"-l {option[2:]} " if name == "fish" else option
                with self.subTest(shell=name, option=option):
                    self.assertIn(written, text)


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class TestBash(unittest.TestCase):

    def complete(self, *words: str) -> list[str]:
        """What Tab offers after `words`, the last being typed."""
        quoted = " ".join(f"'{word}'" for word in words)
        return shell("bash", "--norc", "--noprofile", "-c",
                     f"source '{FOLDER}/silux.bash'; COMP_WORDS=({quoted}); "
                     f"COMP_CWORD={len(words) - 1}; _shtab_silux; "
                     "printf '%s\\n' \"${COMPREPLY[@]}\"").split()

    def test_options_pages_and_values(self):
        self.assertEqual(self.complete("silux", "--wi"),
                         ["--without-permissions", "--with-identifiers"])
        self.assertEqual(self.complete("silux", "--page", "c"), ["cpu", "caches"])
        self.assertEqual(self.complete("silux", "--page", ""), list(options.PAGES))
        self.assertEqual(self.complete("silux", "--accent", "g"), ["green"])

    def test_the_sections_one_after_another(self):
        self.assertEqual(self.complete("silux", "--only", ""), list(cli.SECTIONS))
        self.assertEqual(self.complete("silux", "--only", "cpu,me"), ["cpu,memory"])
        # What is written already isn't offered again.
        after = self.complete("silux", "--only", "cpu,memory,")
        self.assertEqual(after, [f"cpu,memory,{name}" for name in cli.SECTIONS
                                 if name not in ("cpu", "memory")])


@unittest.skipUnless(shutil.which("fish"), "needs fish")
class TestFish(unittest.TestCase):

    def complete(self, line: str) -> list[str]:
        text = shell("fish", "--no-config", "-c",
                     f"source '{FOLDER}/silux.fish'; complete -C '{line}'")
        return [found.split("\t")[0] for found in text.splitlines()]

    def test_pages_and_sections(self):
        self.assertEqual(sorted(self.complete("silux --page c")), ["caches", "cpu"])
        self.assertEqual(sorted(self.complete("silux --only ")), sorted(cli.SECTIONS))
        self.assertEqual(self.complete("silux --only cpu,me"), ["cpu,memory"])
        self.assertIn("--without-permissions", self.complete("silux-gui --with"))


@unittest.skipUnless(shutil.which("zsh"), "needs zsh")
class TestZsh(unittest.TestCase):

    APPIMAGE = "silux-x86_64.AppImage"

    def registered(self, load: str) -> list[str]:
        """What completes each command after `load`. Completing needs a
        terminal; this doesn't."""
        with tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / "_silux").write_text(
                completions.script("zsh", self.APPIMAGE), encoding="utf-8")
            return shell("zsh", "-f", "-c", "autoload -Uz compinit; "
                         + load.format(folder=folder)
                         # What zsh runs before each prompt, as it would.
                         + "; for hook in $precmd_functions; do $hook; done; "
                         f"print $_comps[silux] $_comps[silux-gui] $_comps[{self.APPIMAGE}]").split()

    def test_the_way_the_guide_says(self):
        # In a folder of `fpath`, named before `compinit`.
        self.assertEqual(self.registered("fpath=('{folder}' $fpath); compinit -u -d dump"),
                         ["_silux"] * 3)

    def test_with_eval(self):
        self.assertEqual(self.registered("compinit -u -d dump; eval \"$(<'{folder}/_silux')\""),
                         ["_shtab_silux"] * 3)

    def test_the_sections_and_pages_are_in_it(self):
        text = completions.script("zsh")
        self.assertIn(f"_values -s , section {' '.join(cli.SECTIONS)}", text)
        self.assertIn(f"({' '.join(options.PAGES)})", text)


class TestTheOption(unittest.TestCase):

    def test_it_prints_the_script_and_reads_nothing_else(self):
        for name in completions.SHELLS:
            with self.subTest(shell=name), mock.patch.dict(os.environ):
                os.environ.pop("APPIMAGE", None)
                with mock.patch.object(cli, "Collector") as collector:
                    code, out, _err = _run(["--completion", name])
                collector.assert_not_called()
                self.assertEqual(code, 0)
                self.assertEqual(out, (FOLDER / f"silux.{name}").read_text(encoding="utf-8"))

    def test_in_the_appimage_for_its_file_too(self):
        with mock.patch.dict(os.environ, {"APPIMAGE": "/home/ana/Apps/silux-x86_64.AppImage"}):
            for name, line in (("bash", "complete -o bashdefault -F _shtab_silux "
                                        "silux-x86_64.AppImage"),
                               ("zsh", "#compdef silux silux-gui silux-x86_64.AppImage"),
                               ("zsh", "  compdef _shtab_silux silux-gui silux-x86_64.AppImage"),
                               ("fish", "complete -c silux-x86_64.AppImage -w silux")):
                with self.subTest(shell=name):
                    self.assertIn(line, _run(["--completion", name])[1].splitlines())

    def test_a_file_name_is_never_code(self):
        """What it prints runs in the person's shell."""
        for name in ("a; rm -rf ~.AppImage", "$(id).AppImage", "`id`", "-F", "a b", "a\nb"):
            for kind in completions.SHELLS:
                with self.subTest(name=name, shell=kind):
                    self.assertEqual(completions.script(kind, name), completions.script(kind))

    def test_with_nothing_else_and_only_those_shells(self):
        code, out, err = _run(["--completion", "bash", "--json"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--completion", err)


if __name__ == "__main__":
    unittest.main()
