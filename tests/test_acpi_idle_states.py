"""Idle states taken from the firmware's ACPI table are not the processor's.

A desktop i7-10700F (Comet Lake-S) read «C2 es el reposo más hondo de este
procesador», and a ThinkPad T14 «C3». Their states are «C1_ACPI» and
«C2_ACPI»: intel_idle took them from the board's _CST table
(intel_idle_init_cstates_acpi), and the number is ACPI's level.

A dump keeps one reading of cpuidle and the provider does not compute a
residency from it: here the states its dump enumerates, through the
provider's own residency, with two readings as a live machine makes them.
"""

import dataclasses
import pathlib
import unittest

from silux import render, volcado
from silux.i18n import _
from silux.model import IdleState
from silux.providers.cpuidle import CpuIdle
from tests import pantalla, qt
from tests.test_equipos import foto, shared_snapshot

EQUIPOS = pathlib.Path(__file__).resolve().parent / "fixtures" / "equipos"


def _residency(dump: str) -> list[IdleState]:
    with volcado.mounted(EQUIPOS / dump):
        states = CpuIdle()._enumerate()
    before = {(cpu, name): 0 for cpu, listed in states.items() for _b, name, _d in listed}
    # In one second, 10 % in C1 and 80 % in the deepest, every thread alike.
    after = {(cpu, name): {"C1_ACPI": 100_000, "C2_ACPI": 800_000}.get(name, 0)
             for cpu, name in before}
    return CpuIdle.residency(before, after, 1.0, states)


class TestTheBoardsAcpiStates(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = qt.app()
        cls.states = _residency("i7-10700f")

    def test_they_are_said_to_be_acpis(self):
        self.assertEqual(self.states[-1].name, "C2_ACPI")
        self.assertEqual(render.idle_deepest(self.states),
                         _("cpu.idle.deepest.acpi").format(
                             nombre="C2", tiempo=_("cpu.idle.share.one").format(pct="80.0").capitalize()))

    def test_on_the_cpu_page(self):
        f = shared_snapshot(EQUIPOS / "i7-10700f")
        f = dataclasses.replace(f, cpu=dataclasses.replace(f.cpu, idle_states=tuple(self.states)))
        with pantalla.Ventana(f) as window:
            window.select_section("CPU")
            self.app.processEvents()
            note = window.cpu_page.idle_note
            text, tip = note.text(), note.toolTip()
        # Short in view; that the number is ACPI's, on hover.
        self.assertEqual(text, render.idle_line(self.states))
        self.assertEqual(tip, _("cpu.idle.deepest.acpi").format(
                             nombre="C2", tiempo=_("cpu.idle.share.one").format(pct="80.0").capitalize()))

    def test_a_processors_own_states_keep_their_wording(self):
        states = (IdleState(name="C1", percent=10, low=5, high=15),
                  IdleState(name="C10", percent=80, low=70, high=90))
        self.assertEqual(render.idle_deepest(states),
                         _("cpu.idle.deepest").format(
                             nombre="C10", tiempo=_("cpu.idle.share.range").format(bajo="70.0", alto="90.0")))


if __name__ == "__main__":
    unittest.main()
