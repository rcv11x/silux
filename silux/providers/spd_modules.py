"""Each memory module's SPD, matched to the SMBIOS modules.

Two views of the same modules: SMBIOS says where each one sits and the
speed the firmware set, the SPD says what it is rated for. Together they
give «runs at 2667 of its 3200».

No permissions needed: on most distributions the SPD is readable by anyone
once the kernel loads its driver.
"""

from __future__ import annotations

import dataclasses
import errno

from .. import render
from .. import spd as spd_module
from ..i18n import _
from ..model import Need, spd_adds_up_to
from . import devicetree
from .base import Draft, Provider
from .privileged_memory import ASKS_FOR_THE_TABLE
from .system import SystemState

# The key of the note that says why no module's SPD chip can be read.
UNREADABLE = "spd.unreadable"


class SpdModules(Provider):
    name = "spd"
    provides = "spd"
    static = True

    def available(self) -> bool:
        return spd_module.available()

    def unavailable_reason(self):
        return self.unavailable_reason_for(None)

    def unavailable_reason_for(self, draft):
        if self.available():
            return None
        if devicetree.stands_in_for_dmi():
            # A device tree declares the chips there are, SPD ones too, and
            # the kernel looks for no other: nothing is hidden by a BIOS.
            return ("spd", Need.PLATFORM, _("prov.devicetree.nospd"),
                    _("prov.devicetree.nospd.hint"))
        # The bus may be missing, reserved by the firmware, or just lack its
        # driver; each has a different fix, and «load ee1004» only helps the
        # last. Whether the memory is in modules is the firmware's table's
        # where the memory provider read it this sample (it runs first).
        modules = draft.modules if draft is not None else ()
        igpu = spd_module.integrated_memory(draft.gpus) if draft is not None else []
        cause = spd_module.unreadable_cause()
        reason, fix = spd_module.diagnosis(cause, modules, igpu)
        # Without the bus, or with it reserved, it's down to the board. With
        # the bus and no driver, loading one fixes it, where one is offered;
        # in a container the driver is the host's; soldered, or its driver
        # loaded and unbound, it's the machine's.
        if spd_module.driver_offered(cause, modules, igpu):
            need = Need.DRIVER
        elif (cause == spd_module.CAUSE_NO_DRIVER and not spd_module.driver_not_taken()
              and spd_module.in_a_container()):
            need = Need.PLATFORM
        else:
            need = Need.HARDWARE
        # Keyed, so a page can say «the modules' SPD chip can't be read» in
        # one line and fold this reason under it (`MemoryPage`).
        return ("spd", need, reason, fix, "", "", UNREADABLE)

    def collect(self, draft: Draft) -> None:
        failures: list = []
        blank: list[str] = []
        readings = spd_module.read_all(failures, blank)
        partial = {r.address for r in readings if r.partial}
        if partial:
            # Page 0 read and the rest didn't: the page switch is a write,
            # and the machine blocks writes to the SPD.
            draft.note("spd", Need.HARDWARE, _("prov.spd.partial"),
                       _("prov.spd.partial.hint"),
                       detail="; ".join(f"{device}: {errno.errorcode.get(exc.errno, exc.errno)}"
                                        for device, exc in failures if device in partial),
                       key="prov.spd.partial")
            failures = [(device, exc) for device, exc in failures if device not in partial]
        if failures:
            # The chip is there and reading it failed. On DDR5 that happens
            # when the machine blocks SPD writes (the driver needs them to
            # switch pages) or the driver didn't survive a suspend; which one
            # can't be told from here, so the errno goes to the report.
            draft.note("spd", Need.HARDWARE, _("prov.spd.readfailed"),
                       _("prov.spd.readfailed.hint"),
                       # The error's name and not its text, which is in
                       # the system's language and not the report's.
                       detail="; ".join(f"{device}: {errno.errorcode.get(exc.errno, exc.errno)}"
                                        for device, exc in failures),
                       key="prov.spd.readfailed")
        if not readings:
            if blank and not failures and not partial:
                draft.note("spd", Need.HARDWARE, _("prov.spd.blank"),
                           _("prov.spd.blank.hint"), detail="; ".join(blank),
                           key="prov.spd.blank")
            return

        draft.capabilities.add("spd")
        draft.spd = readings
        self._merge(draft, readings)
        self._only_the_slots_are_missing(draft, readings)
        self._unregistered(draft, readings)

        if any(not r.decoded for r in readings):
            kinds = {r.dram_type for r in readings if not r.decoded and r.dram_type}
            draft.note(
                "spd", Need.PLATFORM,
                _("prov.spd.unsupported").format(
                    tipos=render.enumeration(sorted(kinds))
                          or _("prov.spd.thesemodules")),
                _("prov.spd.unsupported.hint"),
            )

    @staticmethod
    def _only_the_slots_are_missing(draft: Draft, readings: list) -> None:
        """Without the firmware's table, and with every module's own chip read
        whole, what permissions would add is the slots and the speed they are
        set to. The notice, written before these were read, asked for them
        for everything the page already shows.

        It stays as it was where a module is still to be known: soldered
        memory has no chip, the kernel may not have looked for one, and of
        some DDR5 only the first page is read, without who made it."""
        if (draft.modules or not readings
                or not all(r.decoded and not r.partial for r in readings)
                or not spd_adds_up_to(readings, SystemState.memory().total_bytes)):
            return
        draft.notes = [
            dataclasses.replace(note, message=_("prov.mem.slots"), hint=_("prov.mem.slots.hint"),
                                what=_("what.memory.slots"), key="prov.mem.slots")
            if note.key == ASKS_FOR_THE_TABLE else note for note in draft.notes]

    @staticmethod
    def _unregistered(draft: Draft, readings: list) -> None:
        """A module in a slot whose chip the kernel never looked for.

        Only with the firmware's table, which says which modules sit in a
        slot: memory soldered on the board has no chip to look for.
        """
        slots = [m for m in draft.modules if m.populated and m.in_a_slot]
        if len(slots) <= len(readings):
            return
        order = spd_module.register_by_hand(readings)
        if order is None:
            return
        draft.note("spd", Need.DRIVER, _("prov.spd.unregistered"),
                   _("prov.spd.unregistered.hint").format(orden=order),
                   detail=order, key="prov.spd.unregistered",
                   title=_("prov.spd.unregistered.title"))

    @staticmethod
    def _merge(draft: Draft, readings: list) -> None:
        """Attach each SPD reading to its SMBIOS module.

        Nothing maps a chip's bus address to the firmware's slot name, so
        match by part number where both have one, then in order, like every
        other tool.
        """
        populated = [i for i, m in enumerate(draft.modules) if m.populated]
        if not populated:
            return

        pending = list(readings)
        matches: dict[int, object] = {}
        # Part numbers first, for every module: matching one at a time, a
        # soldered module could take the reading that belongs to a slot.
        for index in populated:
            part = (draft.modules[index].part_number or "").strip()
            match = next((r for r in pending
                          if part and r.part_number and r.part_number.strip() == part), None)
            if match is not None:
                pending.remove(match)
                matches[index] = match
        # Then the rest in order, slots before soldered memory, which has no
        # SPD chip of its own on the bus.
        rest = sorted((i for i in populated if i not in matches),
                      key=lambda i: not draft.modules[i].in_a_slot)
        for index in rest:
            if not pending:
                break
            matches[index] = pending.pop(0)
        for index, match in matches.items():
            module = draft.modules[index]
            # The chip is the module's own word on its type: some firmware of
            # the DDR2 years declares it DDR (0x12 for 0x13).
            draft.modules[index] = dataclasses.replace(
                module, spd=match, type=match.dram_type or module.type)
