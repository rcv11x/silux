"""The AppImage for ARM in a release's run.

It is built and tried beside the x86 ones, on an ARM machine, and what a
release is made from waits for it. The only way out is asking for a run
without it, by hand."""

import itertools
import pathlib
import re
import unittest

from silux import updates

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLOW = (ROOT / ".github" / "workflows" / "appimage.yml").read_text(encoding="utf-8")
X86_JOBS = ("rust", "tests", "build", "updates")
ARM_JOBS = ("arm", "arm-opens", "arm-runs")


def job(name: str) -> str:
    start = FLOW.index(f"\n  {name}:\n")
    following = re.search(r"\n  [\w-]+:\n", FLOW[start + 1:])
    return FLOW[start:start + 1 + following.start()] if following else FLOW[start:]


def handed_out(without_arm: bool, publishable: str = "yes", cancelled: bool = False, **results) -> bool:
    """What the condition of `appimages` says, read as GitHub does."""
    condition = re.search(r"if: >-\n\s+\$\{\{(.*?)\}\}", job("appimages"), re.DOTALL).group(1)
    needs = {name: "success" for name in (*X86_JOBS, *ARM_JOBS)}
    needs.update({name.replace("_", "-"): result for name, result in results.items()})
    said = re.sub(r"needs\.([\w-]+)\.result", lambda m: repr(needs[m[1]]), " ".join(condition.split()))
    for words, value in (("needs.build.outputs.publishable", publishable),
                         ("inputs.without_arm", without_arm), ("cancelled()", cancelled),
                         ("failure()", "failure" in needs.values())):
        said = said.replace(words, repr(value))
    said = said.replace("&&", " and ").replace("||", " or ").replace("!", " not ")
    return bool(eval(said, {"__builtins__": {}}))


class TestWhatAReleaseIsMadeFrom(unittest.TestCase):
    def test_with_everything_passed(self):
        self.assertTrue(handed_out(without_arm=False))

    def test_the_one_for_arm_stops_it(self):
        for name, result in itertools.product(ARM_JOBS, ("failure", "skipped", "cancelled")):
            with self.subTest(job=name, result=result):
                self.assertFalse(handed_out(without_arm=False, **{name.replace("-", "_"): result}))

    def test_unless_the_run_was_asked_for_without_it(self):
        skipped = {"arm": "skipped", "arm_opens": "skipped", "arm_runs": "skipped"}
        self.assertTrue(handed_out(without_arm=True, **skipped))

    def test_that_forgives_nothing_of_x86(self):
        skipped = {"arm": "skipped", "arm_opens": "skipped", "arm_runs": "skipped"}
        for name, result in itertools.product(X86_JOBS, ("failure", "skipped", "cancelled")):
            with self.subTest(job=name, result=result):
                self.assertFalse(handed_out(without_arm=True, **{**skipped, name: result}))
        self.assertFalse(handed_out(without_arm=True, publishable="no", **skipped))
        self.assertFalse(handed_out(without_arm=True, cancelled=True, **skipped))

    def test_only_by_hand(self):
        """A push, a tag or a pull request has no inputs: with ARM, always."""
        by_hand = FLOW[FLOW.index("  workflow_dispatch:"):FLOW.index("\npermissions:")]
        self.assertRegex(by_hand, r"without_arm:\n(\s+.*\n)*?\s+type: boolean\n\s+default: false\n")
        self.assertIn("if: ${{ !inputs.without_arm }}", job("arm"))
        for name in ("arm-opens", "arm-runs"):
            self.assertIn("\n    needs: arm\n", job(name))

    def test_its_sum_goes_with_the_others_only_if_it_goes(self):
        """Its copies read the sums to know whether there is one for them."""
        last = job("appimages")
        self.assertIn('[ "$WITHOUT_ARM" = true ] || head -n 1 silux-aarch64.txt >> SHA256SUMS', last)
        self.assertLess(last.index(">> SHA256SUMS"), last.index("sha256sum -c SHA256SUMS"))
        download = last[last.index("- uses: actions/download-artifact", last.index("name: built\n")):]
        self.assertIn("if: ${{ !inputs.without_arm }}", download.split("name: built-arm")[0])
        upload = last[last.index("name: appimages"):]
        for name in (updates.NORMAL, updates.COMPAT, updates.ARM, "silux-aarch64.txt", "SHA256SUMS"):
            self.assertIn(f"dist/{name}\n", upload + "\n")


class TestHowItIsBuilt(unittest.TestCase):
    def test_on_an_arm_and_as_what_ships(self):
        for name in ARM_JOBS:
            with self.subTest(job=name):
                self.assertIn("runs-on: ubuntu-24.04-arm", job(name))
                self.assertIn(f"AI: {updates.ARM}\n", job(name))
        built = job("arm")
        self.assertIn("run: python3 tools/build_appimage.py --container\n", built)
        self.assertNotIn("--trial", built)
        self.assertLess(built.index("tools/check_version.py --tag"), built.index("build_appimage.py --container"))

    def test_it_is_tried_as_the_others_are(self):
        built = job("arm")
        for tried in ("desktop-file-validate", ".DirIcon", "b.QT_MODULES", "silux_bench*.so",
                      "tools/native_check.py", "--version >> silux-aarch64.txt"):
            with self.subTest(tried=tried):
                self.assertIn(tried, built)

    def test_its_window_on_its_floor_and_its_refusals(self):
        opens = job("arm-opens")
        systems = re.search(r"image: \[(.*)\]", opens).group(1)
        # The oldest it is for, and two where it can't go (docs/empaquetado.md).
        for image in ('"debian:11"', '"debian:10"', '"alpine:3"'):
            self.assertIn(image, systems)
        self.assertIn("/try/open-it.sh", opens)
        self.assertIn("/try/refused.sh", opens)

    def test_it_updates_itself_before_anyone_has_it(self):
        runs = job("arm-runs")
        self.assertIn(".github/update-itself.sh", runs)
        self.assertIn(".github/arm/on-an-a53.sh", runs)

    def test_its_scripts_are_there(self):
        for name in set(re.findall(r"\.github/arm/([\w-]+\.sh)|/try/([\w-]+\.sh)", FLOW)):
            with self.subTest(script=name):
                self.assertTrue((ROOT / ".github" / "arm" / "".join(name)).is_file())


class TestTheX86OnesAreBuiltAsEver(unittest.TestCase):
    def test_their_job_knows_nothing_of_it(self):
        self.assertNotRegex(job("build"), r"aarch64|without_arm|\barm\b")


if __name__ == "__main__":
    unittest.main()
