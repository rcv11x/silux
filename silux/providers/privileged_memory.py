"""Memory modules, through the privileged helper.

Without permissions only the total RAM is known. Maker, type, speed and
free slots are in the SMBIOS table, which the kernel keeps root-only for
good reason: the machine's serial numbers are in it.

This provider never asks for permissions on its own. It waits for the user
to ask from the interface and until then leaves a note saying what is
missing and why: a diagnostic tool that wants a password at startup gets
uninstalled.
"""

from __future__ import annotations

import errno
import os
from typing import Iterator, Optional

from .. import render, spd, sysroot, system_deps
from ..i18n import _
from ..model import (
    DriverHint,
    HelperFailure,
    MemoryArray,
    MemoryModule,
    Need,
    PrivilegedState,
)
from ..privileged import smbios
from ..privileged.client import (
    HelperDenied,
    HelperDied,
    HelperError,
    HelperNoAgent,
    HelperUnavailable,
    PrivilegedClient,
    already_root,
)
from . import devicetree
from .base import Draft, Provider, is_virtual_machine
from .system import desktop


def _module(raw: dict) -> MemoryModule:
    return MemoryModule(
        locator=raw.get("locator"),
        bank=raw.get("bank"),
        populated=bool(raw.get("populated")),
        size_bytes=raw.get("size_bytes") or 0,
        type=raw.get("type"),
        form_factor=raw.get("form_factor"),
        details=tuple(raw.get("details") or ()),
        speed_mts=raw.get("speed_mts"),
        configured_mts=raw.get("configured_mts"),
        manufacturer=raw.get("manufacturer"),
        part_number=raw.get("part_number"),
        rank=raw.get("rank"),
        data_width=raw.get("data_width"),
        total_width=raw.get("total_width"),
        voltage_min_mv=raw.get("voltage_min_mv"),
        voltage_max_mv=raw.get("voltage_max_mv"),
        voltage_configured_mv=raw.get("voltage_configured_mv"),
    )


# The key of the notice that permissions haven't been given yet: `SpdModules`,
# which comes after, says in it what is really missing.
ASKS_FOR_THE_TABLE = "prov.mem.smbios"


class PrivilegedMemory(Provider):
    name = "smbios-memory"
    provides = "modules"
    static = True

    def __init__(self, client: Optional[PrivilegedClient] = None) -> None:
        self.client = client or PrivilegedClient()
        self.requested = False
        self._error: Optional[str] = None
        self._failure: Optional[HelperFailure] = None

    def collect(self, draft: Draft) -> None:
        try:
            self._collect(draft)
        finally:
            # After the modules: whether the memory is in them decides it.
            # Even if reading them failed, as it was before them.
            draft.driver_hints.extend(
                self._spd_hint(draft.modules, spd.integrated_memory(draft.gpus)))

    def _collect(self, draft: Draft) -> None:
        outdated = PrivilegedClient.needs_reinstall()
        draft.privileged = PrivilegedState(
            supported=self.client.supported(),
            connected=self.client.connected(),
            already_root=already_root(),
            message=self._error,
            outdated=outdated,
            failure=self._failure,
            # The client's, shared: in a virtual machine this returns below
            # and only the disks' provider asks.
            asked=self.client.asked,
        )

        # QEMU's SMBIOS declares a made-up «DIMM 0»: a virtual machine has no
        # modules to read, with permissions or without.
        if is_virtual_machine(draft):
            return

        # Nor does a machine whose firmware only gives a device tree: asked
        # for, the password would bring nothing.
        if devicetree.stands_in_for_dmi():
            draft.note("modules", Need.PLATFORM, _("prov.devicetree.nomodules"),
                       _("prov.devicetree.nomodules.hint"))
            return

        if already_root():
            # The table is already readable; no helper needed.
            self._read_directly(draft)
            return

        if not self.requested:
            self._explain(draft)
            self._socket_needs_permissions(draft)
            return

        self._failure = None
        try:
            self.client.connect()
            self._parse(draft, self.client.smbios_table())
            self._error = None
        except HelperNoAgent as exc:
            self.requested = False
            self._error = str(exc)
            agent = system_deps.polkit_agent(desktop(dict(os.environ)),
                                             system_deps.family(system_deps.read_os_release()))
            draft.note("privileged.agent", Need.PACKAGE, _("deps.polkitagent"),
                       _("deps.polkitagent.hint").format(paquete=agent))
        except HelperDenied as exc:
            self.requested = False
            self._error = str(exc)
            draft.note("modules", Need.ROOT,
                       _("prov.mem.denied"), _("prov.mem.denied.hint"),
                       _("what.memory.modules"))
        except HelperDied as exc:
            self.requested = False
            self._error = str(exc)
            self._failure = HelperFailure(
                exit_code=exc.exit_code, said=exc.line,
                installed=PrivilegedClient.installed_broken())
            draft.note("modules", Need.ROOT, render.helper_failure(self._failure), "",
                       _("what.memory.modules"), detail=exc.said)
        except (HelperUnavailable, HelperError) as exc:
            self.requested = False
            self._error = str(exc)
            draft.note("modules", Need.ROOT,
                       _("prov.mem.helperfail").format(error=exc), "",
                       _("what.memory.modules"), detail=exc.said)

        # Asked again: an installed helper that just died without answering
        # has to be offered for reinstalling now, not on the next start.
        draft.privileged = PrivilegedState(
            supported=self.client.supported(),
            connected=self.client.connected(),
            already_root=already_root(),
            message=self._error,
            outdated=PrivilegedClient.needs_reinstall(),
            failure=self._failure,
            asked=self.client.asked,
        )

    # -- SPD ----------------------------------------------------------------

    @classmethod
    def _spd_hint(cls, modules=(), igpu_memory=()) -> Iterator[DriverHint]:
        """SMBIOS says the speed the memory runs at; the SPD says the speed it
        is rated for.

        SMBIOS shows what the firmware negotiated, which without XMP are the
        conservative JEDEC values. The maker's profiles are in each module's
        SPD chip, reachable over the SMBus once its driver is loaded.
        """
        # Only chips the kernel registered on a memory bus: a touchpad's
        # buses can have something at 0x50 too.
        chips = spd.spd_chips()
        if not chips or any((chip / "eeprom").exists() for chip in chips):
            return                            # nothing to load, or already read
        # A chip with its driver bound gains nothing from loading one: why it
        # can't be read is spd.unreadable_cause's to say.
        candidates = [chip for chip in chips if not spd.has_driver(chip)]
        if not candidates:
            return
        # The kernel registers what answers where the firmware's table says
        # memory is, soldered LPDDR5 included, which has no SPD chip: not
        # offered where all the memory is known to be soldered, by the
        # firmware's table read with permissions or by what systemd publishes
        # without them; nor in a container, whose kernel is the host's. A
        # laptop's soldered memory beside a SODIMM: offered, and it says only
        # the slot's will be read.
        form = spd.memory_form(modules, igpu_memory)
        if form == spd.IN_MODULES_NONE or spd.in_a_container():
            return
        provides = (_("prov.hint.spd.slots") if form == spd.IN_MODULES_SOME
                    else _("prov.hint.spd.one" if len(candidates) == 1
                           else "prov.hint.spd").format(n=len(candidates)))

        # The chip's own driver when the kernel named it. Otherwise newest
        # first: one that doesn't apply finds nothing and does no harm.
        named = sorted({m for chip in candidates if (m := spd.driver_for(chip))})
        for module in named or ("spd5118", "ee1004", "at24"):
            # Loaded and the chip still unbound: it didn't take it, and
            # loading it again changes nothing; the next one, as `diagnosis`
            # lists those not loaded yet.
            if spd.loaded(module):
                continue
            if system_deps.module_exists(module):
                yield DriverHint(
                    module=module,
                    provides=provides,
                    command=f"sudo modprobe {module}",
                    caution=_("prov.hint.spd.caution"),
                )
                return

    # -- internals ----------------------------------------------------------

    @staticmethod
    def _explain(draft: Draft) -> None:
        draft.note(
            "modules", Need.ROOT,
            _("prov.mem.smbios"), _("prov.mem.smbios.hint"),
            _("what.memory.modules"), key=ASKS_FOR_THE_TABLE,
        )

    def _read_directly(self, draft: Draft) -> None:
        from ..privileged.helper import MAX_TABLE_BYTES

        try:
            with open(sysroot.path("/sys/firmware/dmi/tables/DMI"), "rb") as handle:
                # No more than the helper would read, and a larger one
                # refused as it refuses it: cut, it would be read half.
                table = handle.read(MAX_TABLE_BYTES + 1)
            if len(table) > MAX_TABLE_BYTES:
                raise OSError(errno.EFBIG, os.strerror(errno.EFBIG))
            self._parse(draft, table)
        except OSError as exc:
            self._error = str(exc)
            draft.note("modules", Need.HARDWARE,
                       _("prov.mem.smbiosfail").format(error=exc), "")

    @staticmethod
    def _parse(draft: Draft, table: bytes) -> None:
        if not table:
            return
        structures = list(smbios.parse_table(table))
        draft.modules = [_module(raw) for raw in smbios.memory_devices(structures)]

        arrays = smbios.memory_arrays(structures)
        if arrays:
            first = arrays[0]
            draft.memory_array = MemoryArray(
                slots=first.get("slots"),
                max_capacity_bytes=first.get("max_capacity_bytes") or 0,
                error_correction=first.get("error_correction"),
            )
        # Each board slot's name, from the same table.
        draft.pci_slot_names = smbios.system_slots(structures)
        draft.capabilities.add("smbios")
        PrivilegedMemory._fill_socket(draft, smbios.processor_socket(structures))

    @staticmethod
    def _fill_socket(draft: Draft, socket: Optional[str]) -> None:
        """The package the CPU table doesn't know, as the firmware declares it.

        CpuidIdentity runs before and leaves its note when the table has
        none; the table goes first because firmware fills this field poorly.
        """
        note = next((n for n in draft.notes if n.path == "cpu.socket"), None)
        if note is None:
            return
        draft.resolve("cpu.socket")
        if socket is None:
            draft.note("cpu.socket", Need.DATABASE,
                       f"{note.message} {_('prov.smbios.nosocket')}", note.hint)
            return
        for entry in draft.types.values():
            if not entry.get("socket"):
                entry["socket"] = socket

    @staticmethod
    def _socket_needs_permissions(draft: Draft) -> None:
        """Without the table, the package the CPU table lacks has a padlock:
        the firmware may declare it."""
        note = next((n for n in draft.notes if n.path == "cpu.socket"), None)
        if note is None:
            return
        draft.resolve("cpu.socket")
        draft.note("cpu.socket", Need.ROOT, note.message, _("prov.smbios.socket.hint"),
                   _("what.cpu.socket"))
