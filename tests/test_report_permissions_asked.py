"""A report without permissions says why it has none.

Two reports of 18 December 2026 came anonymous and without permissions, six
data short, and nothing said whether they were never asked for, the password
was cancelled, there was no polkit agent or «Enviar sin ellos» was chosen:
their testers can't be asked again. The header says it now, in fixed words,
never what pkexec or the helper wrote.
"""

import contextlib
import dataclasses
import unittest
from unittest import mock

from silux import report
from silux.i18n import _
from silux.model import ASKED, Need, Note, PrivilegedState
from silux.privileged import client as client_module
from silux.privileged.client import (HelperDenied, HelperDied, HelperError, HelperNoAgent,
                                     HelperUnavailable, PrivilegedClient)
from silux.providers import privileged_memory, storage
from silux.providers.base import Draft, Provider
from tests.test_equipos import EQUIPOS, shared_snapshot

DUMP = "core-ultra9-285k"


def _missing_modules() -> Note:
    """The note the memory provider leaves without the firmware's table,
    as a user: as root there is none, and the CI may run as root."""
    return Note(path="modules", need=Need.ROOT, message=_("prov.mem.smbios"),
                hint=_("prov.mem.smbios.hint"), what=_("what.memory.modules"))


def _line(privileged: PrivilegedState):
    snapshot = shared_snapshot(EQUIPOS / DUMP)
    snapshot = dataclasses.replace(
        snapshot, privileged=privileged,
        notes=tuple(n for n in snapshot.notes if n.path != "modules") + (_missing_modules(),))
    head = report.header(snapshot, anonymous=True, translate=_)
    prefix = f"- **{_('report.head.asked')}:** "
    return next((line.removeprefix(prefix) for line in head.splitlines()
                 if line.startswith(prefix)), None)


class TestWhyNone(unittest.TestCase):

    def test_each_way_it_ended(self):
        for asked, key in ((None, "report.head.asked.never"),
                           ("denied", "report.head.asked.denied"),
                           ("no agent", "report.head.asked.noagent"),
                           ("helper died", "report.head.asked.died"),
                           ("failed", "report.head.asked.failed"),
                           ("sent without", "report.head.asked.without"),
                           ("granted", "report.head.asked.lost")):
            with self.subTest(asked=asked):
                self.assertEqual(_line(PrivilegedState(supported=True, asked=asked)), _(key))

    def test_every_code_has_its_words(self):
        self.assertEqual(set(ASKED) | {None}, set(report.ASKED_KEYS))
        # One this version doesn't know isn't «never asked».
        self.assertIsNone(_line(PrivilegedState(supported=True, asked="later")))

    def test_without_pkexec(self):
        """Its data still need permissions: the line above doesn't say none
        does while this one says they can't be asked for."""
        self.assertEqual(_line(PrivilegedState(supported=False)),
                         _("report.head.asked.unsupported"))
        snapshot = shared_snapshot(EQUIPOS / DUMP)
        snapshot = dataclasses.replace(snapshot, privileged=PrivilegedState(supported=False),
                                       notes=snapshot.notes + (_missing_modules(),))
        head = report.header(snapshot, anonymous=True, translate=_)
        self.assertNotIn(_("report.head.permissions.unneeded"), head)

    def test_with_them_nothing_is_said(self):
        self.assertIsNone(_line(PrivilegedState(supported=True, connected=True)))

    def test_as_root_nothing_is_said(self):
        """Nothing was missing for want of permissions, whatever was asked."""
        for asked in (None, "denied", "granted"):
            with self.subTest(asked=asked):
                self.assertIsNone(_line(PrivilegedState(supported=True, already_root=True,
                                                        asked=asked)))


# Each way pkexec can end, as the client raises it, and its code.
ENDINGS = ((HelperNoAgent("No authentication agent found"), "no agent"),
           (HelperDenied("Autorización cancelada o denegada."), "denied"),
           (HelperDied("el ayudante no respondió (salida 1)", 1, "", ""), "helper died"),
           (HelperUnavailable("pkexec no pudo lanzar el ayudante desde el AppImage."), "failed"),
           (HelperError("el ayudante no arrancó con privilegios"), "failed"))


@contextlib.contextmanager
def _not_root():
    """As a user, with pkexec and the helper there: the CI runs as root,
    where nothing is asked, and its runner may have no pkexec."""
    with mock.patch.object(PrivilegedClient, "supported", return_value=True), \
            mock.patch.object(client_module, "already_root", return_value=False), \
            mock.patch.object(privileged_memory, "already_root", return_value=False), \
            mock.patch.object(storage, "already_root", return_value=False):
        yield


def _client(ending=None) -> PrivilegedClient:
    """The real client, with only pkexec's start replaced: it raises
    `ending`, or connects."""
    shared = PrivilegedClient()

    def opened():
        if ending is not None:
            raise ending
        shared._process = mock.Mock(poll=lambda: None)
    shared._open = opened
    return shared


class TestTheClientRecordsIt(unittest.TestCase):
    """The client records how a request ended, whichever provider made it."""

    def test_each_ending(self):
        for ending, code in ENDINGS:
            with self.subTest(ending=type(ending).__name__), _not_root():
                shared = _client(ending)
                self.assertIsNone(shared.asked)
                with self.assertRaises(HelperError):
                    shared.connect()
                self.assertEqual(shared.asked, code)
                self.assertIn(code, ASKED)

    def test_granted(self):
        with _not_root():
            shared = _client()
            shared.connect()
        self.assertEqual(shared.asked, "granted")

    def test_a_failure_kept_changes_nothing(self):
        """Until asked again, `connect` repeats the failure without asking."""
        with _not_root():
            shared = _client(HelperDenied("cancelada"))
            for _attempt in range(2):
                with self.assertRaises(HelperDenied):
                    shared.connect()
        self.assertEqual(shared.asked, "denied")

    def test_as_root_nothing_is_asked(self):
        with mock.patch.object(client_module, "already_root", return_value=True):
            shared = _client(HelperDenied("cancelada"))
            shared.connect()
        self.assertIsNone(shared.asked)


class TestTheMemoryProvider(unittest.TestCase):
    """What the memory provider hands to the report, for each ending."""

    def _collect(self, shared):
        from tests.test_smbios import _end, _memory_array, _memory_device

        provider = privileged_memory.PrivilegedMemory(client=shared)
        provider.requested = True
        draft = Draft()
        table = _memory_array() + _memory_device() + _end()
        with _not_root(), mock.patch.object(shared, "smbios_table", return_value=table):
            provider.collect(draft)
        return draft.privileged

    def test_each_ending(self):
        for ending, code in ENDINGS:
            with self.subTest(ending=type(ending).__name__):
                privileged = self._collect(_client(ending))
                self.assertEqual(privileged.asked, code)
                self.assertFalse(privileged.connected)
                self.assertEqual(_line(privileged), _(report.ASKED_KEYS[code]))

    def test_granted_and_connected_says_nothing(self):
        privileged = self._collect(_client())
        self.assertEqual(privileged.asked, "granted")
        self.assertIsNone(_line(privileged))

    def test_the_disks_swallow_the_failure(self):
        """A disk passed through to a virtual machine asks, and swallows the
        failure: the shared client keeps how it ended."""
        shared = _client(HelperDenied("cancelada"))
        disks = storage.Disks(client=shared)
        disks.requested = True
        with _not_root():
            disks._diagnosis(mock.Mock(disks=[mock.Mock(asks_for_smart=True)]))
        self.assertEqual(shared.asked, "denied")


class _Guest(Provider):
    """CPUID saying this is a virtual machine, read once."""
    name, static = "guest", True

    def available(self):
        return True

    def collect(self, draft):
        draft.type_for("0")["in_virtual_machine"] = True


class _AsksLikeTheDisks(Provider):
    """Dynamic, after the memory, asking through the shared client and
    swallowing its failure, as `Disks._diagnosis` does."""
    name = "disks-that-ask"

    def __init__(self, shared):
        self.client, self.requested = shared, False

    def available(self):
        return True

    def collect(self, draft):
        if self.requested:
            self.requested = False
            try:
                self.client.connect()
            except HelperError:
                pass


class TestTheCollectorsOrder(unittest.TestCase):
    """The memory provider is static and runs before the disks: in a virtual
    machine it returns before asking, and the static part is kept. What the
    snapshot says is the shared client's, after the dynamic providers."""

    def _snapshots(self, ending):
        from silux.collector import Collector

        shared = _client(ending)
        with _not_root():
            collector = Collector([_Guest(), privileged_memory.PrivilegedMemory(shared),
                                   _AsksLikeTheDisks(shared)])
            try:
                collector.snapshot()
                collector.request_elevation()
                return [collector.snapshot().privileged for _sample in range(3)]
            finally:
                collector.close()

    def test_in_a_virtual_machine_refused(self):
        for privileged in self._snapshots(HelperDenied("cancelada")):
            self.assertEqual((privileged.asked, privileged.connected), ("denied", False))
            self.assertEqual(_line(privileged), _("report.head.asked.denied"))

    def test_in_a_virtual_machine_given(self):
        """Given through the disks: connected, and nothing to say."""
        for privileged in self._snapshots(None):
            self.assertEqual((privileged.asked, privileged.connected), ("granted", True))
            self.assertIsNone(_line(privileged))

    def test_loading_a_module_isn_t_asking_for_them(self):
        """«Load now» opens the password window for a module, not for the
        data: the report's «why not» stays what it was."""
        from silux.collector import Collector

        for ending in (None, HelperDenied("cancelada")):
            shared = _client(ending)
            shared.load_module = lambda module: None
            with self.subTest(ending=ending), _not_root():
                collector = Collector([privileged_memory.PrivilegedMemory(shared)])
                try:
                    collector.snapshot()
                    try:
                        collector.load_module("nct6775")
                    except HelperError:
                        pass
                    privileged = collector.snapshot().privileged
                finally:
                    collector.close()
                self.assertIsNone(privileged.asked)
                self.assertEqual(_line(privileged), _("report.head.asked.never"))

    def test_asked_again_after_a_failure(self):
        """«Añadir permisos» again after a cancel: the new ending counts."""
        shared = _client(HelperDenied("cancelada"))
        with _not_root():
            with self.assertRaises(HelperDenied):
                shared.connect()
            self.assertEqual(shared.asked, "denied")
            shared.allow_asking()
            shared._open = lambda: setattr(shared, "_process", mock.Mock(poll=lambda: None))
            shared.connect()
        self.assertEqual(shared.asked, "granted")
        shared2 = _client(HelperDenied("cancelada"))
        with _not_root():
            with self.assertRaises(HelperDenied):
                shared2.connect()
            shared2.allow_asking()
            shared2._open = mock.Mock(side_effect=HelperNoAgent("No authentication agent found"))
            with self.assertRaises(HelperNoAgent):
                shared2.connect()
        self.assertEqual(shared2.asked, "no agent")


if __name__ == "__main__":
    unittest.main()
