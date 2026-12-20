"""Turbo is each policy's, and so is the ceiling it leaves.

A Ryzen 3 4100 on acpi-cpufreq and a Ryzen 3 3100 on amd-pstate-epp said
«Turbo: on» with the global `cpufreq/boost` at 1 and every policy's at 0
(December 2026): no core went past its base in the whole session. Since
Linux 6.x each policy has its own `boost`, and it is the one that rules: in
acpi-cpufreq `policy_set_boost` sets CPB_DIS in its cores' HWCR, and in
amd-pstate a policy at 0 is CPB_DIS set at boot (`drivers/cpufreq/
cpufreq.c`, `acpi-cpufreq.c`, `amd-pstate.c`, v7.2).

And with acpi-cpufreq, `cpuinfo_max_freq` isn't always the top state
without boost: since Linux 5.12, where CPPC gives the ratio, it is the
boosted maximum (`get_max_boost_ratio`), above every listed state.
"""

import pathlib
import unittest

from silux.i18n import _
from tests.screens import section
from tests.test_equipos import EQUIPOS, shared_snapshot

OFF_IN_EVERY_POLICY = ("ryzen3-4100-acpi-cpufreq", "ryzen3-3100")


def _clocks(dump):
    return shared_snapshot(EQUIPOS / dump).cpu.types[0].clocks


class TestEachPolicysTurbo(unittest.TestCase):

    def test_off_in_every_policy_is_off(self):
        for dump in OFF_IN_EVERY_POLICY:
            with self.subTest(dump=dump):
                self.assertIs(_clocks(dump).turbo_enabled, False)
                self.assertIn(f"- {_('cpu.clock.turbo')}: {_('board.off')}",
                              section(dump, "CPU"))

    def test_on_in_every_policy_is_on(self):
        for dump in ("ryzen9-7950x", "custom-apu-0405-steamos"):
            with self.subTest(dump=dump):
                self.assertIs(_clocks(dump).turbo_enabled, True)


class TestTheCeilingTurboLeaves(unittest.TestCase):

    def test_with_turbo_off_the_policy_s_is_the_ceiling(self):
        clocks = _clocks("ryzen3-4100-acpi-cpufreq")
        self.assertEqual(clocks.max_hz, 3_800_000_000)
        self.assertNotIn(_("prov.cpu.boosthidden"), section("ryzen3-4100-acpi-cpufreq", "CPU"))

    def test_with_turbo_on_cppc_s_maximum_is_a_ceiling(self):
        # The same machine with turbo switched back on in its policies
        # (`echo 1 | tee …/policy*/boost`), which lifts each policy's
        # `scaling_max_freq` to `cpuinfo_max_freq`: 4.105 GHz is above every
        # listed state, the boosted maximum, and nothing is hidden.
        import shutil
        import tempfile

        from silux import volcado

        with tempfile.TemporaryDirectory() as tmp:
            dump = pathlib.Path(tmp) / "dump"
            shutil.copytree(EQUIPOS / "ryzen3-4100-acpi-cpufreq", dump, symlinks=True)
            for policy in (dump / "sys/devices/system/cpu/cpufreq").glob("policy*"):
                (policy / "boost").write_text("1\n")
                (policy / "scaling_max_freq").write_text(
                    (policy / "cpuinfo_max_freq").read_text())
            snapshot = volcado.snapshot_of(dump)
        clocks = snapshot.cpu.types[0].clocks
        self.assertIs(clocks.turbo_enabled, True)
        self.assertEqual(clocks.max_hz, 4_105_376_000)
        self.assertFalse([n for n in snapshot.notes if n.path == "cpu.clocks.max_hz"])

    def test_a_policy_maximum_at_the_top_state_holds_no_turbo_back(self):
        """A Ryzen 5 4600H laptop on acpi-cpufreq without CPPC (December
        2026): its BIOS limits each policy to the top listed state (3.00 GHz,
        `bios_limit`), and with turbo on its cores ran at 3.99 GHz while the
        CPU page said «Maximum (kernel): 3.00 GHz». The driver only asks for
        a listed state and turbo runs above the top one, so that limit holds
        nothing back: the ceiling is `cpuinfo_max_freq`, 4.00 GHz."""
        clocks = _clocks("ryzen5-4600h")
        self.assertIs(clocks.turbo_enabled, True)
        self.assertEqual(clocks.max_hz, 4_000_000_000)
        cpu = section("ryzen5-4600h", "CPU")
        self.assertIn(f"- {_('cpu.clock.maxkernel')}: 4.00 GHz", cpu)
        self.assertIn("(1.40 GHz – 4.00 GHz)", cpu)


class TestTheSheetsMaximumWithoutCppc(unittest.TestCase):
    """Without CPPC nothing publishes an AMD's factory maximum, and the CPU
    page said so while the amd.com table had it (a Ryzen 5 4600H laptop,
    December 2026). It shows AMD's, said as AMD's, and no note."""

    SHEET = {"ryzen5-4600h": "4.00 GHz", "fx-8150": "4.20 GHz", "a8-6410": "2.40 GHz",
             # No frequency driver at all.
             "ryzen9-3900x": "4.60 GHz"}

    def test_the_sheet_gives_the_silicon_s_maximum(self):
        for dump, clock in self.SHEET.items():
            with self.subTest(dump=dump):
                cpu = section(dump, "CPU")
                row = _("cpu.clock.maxsilicon.sheet").format(clock=clock)
                self.assertIn(f"- {_('cpu.clock.maxsilicon')}: {row}", cpu)
                self.assertNotIn(_("prov.cppc.noceiling.source"), cpu)

    def test_also_under_a_base_set_by_hand(self):
        """A Ryzen 3 3100 with its base set to 4.08 GHz in the BIOS: AMD's
        3.90 GHz turbo was hidden under that base, as a contradiction. The
        author's decision (1.6): the datum is there and says whose it is, as
        on an FX-8150, and as the terminal already showed it."""
        for dump, turbo in (("ryzen3-3100", "3.90 GHz"), ("ryzen7-5800x", "4.70 GHz")):
            with self.subTest(dump=dump):
                self.assertIn(f"- {_('cpu.clock.maxsilicon')}: {turbo}", section(dump, "CPU"))

    def test_turbo_off_promises_no_lower_score(self):
        """The same 3100 with turbo off runs at its 4.08 GHz, above AMD's
        3.90 GHz turbo: the processor test once warned that its score
        «will come out lower than a stock one», which there it won't. It
        says only that it isn't comparable."""
        test = section("ryzen3-3100", "Rendimiento")
        self.assertIn(f"⚠ {_('cputest.warn.turbo_off')}", test)
        self.assertNotIn("más baja", _("cputest.warn.turbo_off"))
        self.assertNotIn("más baja", _("cputest.after.turbo_off"))


if __name__ == "__main__":
    unittest.main()
