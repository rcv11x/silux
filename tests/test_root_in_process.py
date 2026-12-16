"""As root, the helper's own functions answer in Silux's process.

As root nothing went through the helper, and five readings said «requires
administrator permissions» on a Proxmox where Silux already was root
(the disks' health, the graphics' use by perf, the memory controller's
traffic, the voltage by MSR). There's no pkexec to start as root: the
client now asks the helper's own functions, in this process, with the
same closed lists, caps and pacing, so every provider asks as it did and
gets the same.
"""

import os
import threading
import unittest
from unittest import mock

from silux.privileged import client, helper


def _as_root():
    return mock.patch.object(client, "already_root", return_value=True)


class TestInProcess(unittest.TestCase):

    def test_connected_with_nothing_started_and_the_disks_once_asked(self):
        # What needs permissions and wakes nothing is read at once; each
        # disk's diagnosis only once asked for (--report): read on every
        # sample it would wake a sleeping disk.
        with _as_root(), mock.patch.object(client.subprocess, "Popen") as popen, \
                mock.patch.object(helper, "read_smart") as smart:
            asked = client.PrivilegedClient()
            self.assertTrue(asked.connected())
            self.assertFalse(asked.reads_disks())
            with self.assertRaises(client.HelperError):
                asked.read_smart("sda")
            smart.assert_not_called()
            asked.connect()
            self.assertTrue(asked.reads_disks())
        popen.assert_not_called()

    def test_as_the_user_the_disks_with_the_rest(self):
        with mock.patch.object(client, "already_root", return_value=False):
            asked = client.PrivilegedClient()
            self.assertEqual(asked.reads_disks(), asked.connected())

    def test_a_reading_that_hangs_fails_in_time(self):
        hung = threading.Event()

        def hang(_request):
            hung.wait(5)
            return {"ok": True}

        def let_it_end():
            # Ended before the next test, which would find the door taken.
            hung.set()
            client._IN_PROCESS.acquire(timeout=5)
            client._IN_PROCESS.release()

        self.addCleanup(let_it_end)
        with _as_root(), mock.patch.object(helper, "handle", side_effect=hang):
            with self.assertRaises(client.HelperError):
                client.PrivilegedClient().request({"action": "ping"}, timeout=0.2)
            # And the next one waits for it only so long.
            with self.assertRaises(client.HelperError):
                client.PrivilegedClient().request({"action": "ping"}, timeout=0.2)

    def test_an_error_in_it_is_a_helper_error(self):
        with _as_root(), mock.patch.object(helper, "handle", side_effect=ValueError("x")):
            with self.assertRaises(client.HelperError):
                client.PrivilegedClient().request({"action": "ping"})

    def test_a_reading_that_never_started_holds_none_after_it(self):
        with _as_root(), mock.patch.object(helper, "handle", return_value={"ok": True}):
            with mock.patch.object(client.threading.Thread, "start",
                                   side_effect=RuntimeError("can't start new thread")), \
                    self.assertRaises(client.HelperError):
                client.PrivilegedClient().request({"action": "ping"}, timeout=0.2)
            self.assertEqual(client.PrivilegedClient().request({"action": "ping"},
                                                                timeout=0.2), {"ok": True})

    def test_a_dmi_table_too_large_is_refused_not_cut(self):
        # As the helper refuses it («too_large»): cut, half a table is read.
        import tempfile

        from silux.providers import base, privileged_memory

        with tempfile.NamedTemporaryFile() as table:
            table.write(b"\x11" * (helper.MAX_TABLE_BYTES + 1))
            table.flush()
            draft = mock.MagicMock()
            provider = privileged_memory.PrivilegedMemory(client=mock.Mock())
            with mock.patch.object(privileged_memory.sysroot, "path", return_value=table.name), \
                    mock.patch.object(privileged_memory.PrivilegedMemory, "_parse") as parse:
                provider._read_directly(draft)
        parse.assert_not_called()
        self.assertEqual(draft.note.call_args.args[:2], ("modules", base.Need.HARDWARE))

    def test_the_helper_s_own_function_answers(self):
        seen = []

        def handle(request):
            seen.append(request)
            return {"ok": True, "version": helper.VERSION, "uid": 0}

        with _as_root(), mock.patch.object(helper, "handle", side_effect=handle):
            reply = client.PrivilegedClient().request({"action": "ping"})
        self.assertEqual(seen, [{"action": "ping"}])
        self.assertEqual(reply, {"ok": True, "version": helper.VERSION, "uid": 0})

    def test_asked_and_answered_as_json(self):
        # The same shapes as through pkexec: a tuple comes back a list.
        with _as_root(), mock.patch.object(helper, "handle",
                                           return_value={"ok": True, "values": (1, 2)}):
            reply = client.PrivilegedClient().request({"action": "msr", "registers": (1,)})
        self.assertEqual(reply["values"], [1, 2])

    def test_no_kernel_module_is_loaded(self):
        with _as_root(), mock.patch.object(helper, "load_module") as load:
            reply = client.PrivilegedClient().request(
                {"action": "load_module", "module": "drivetemp"})
        load.assert_not_called()
        self.assertFalse(reply["ok"])

    def test_in_a_container_no_disk_is_asked(self):
        # A privileged container sees the host's disks.
        from silux import as_root
        with _as_root(), mock.patch.object(as_root, "in_container", return_value=True), \
                mock.patch.object(helper, "read_smart") as smart:
            reply = client.PrivilegedClient().request({"action": "smart", "device": "sda"})
        smart.assert_not_called()
        self.assertFalse(reply["ok"])

    def test_a_container_is_known_by_its_marks_or_its_uid_map(self):
        from silux import as_root
        real_exists = os.path.exists
        with mock.patch.object(as_root.os.path, "exists",
                               side_effect=lambda p: p == "/run/systemd/container"
                               or (p not in as_root.CONTAINER_MARKS and real_exists(p))):
            self.assertTrue(as_root.in_container())
        whole = "         0          0 4294967295\n"
        namespace = "         0       1000          1\n"

        def files(uid_map, first_environ=b"PATH=/usr/bin\0"):
            def opened(path, *args, **kwargs):
                if path == "/proc/1/environ":
                    return mock.mock_open(read_data=first_environ)()
                return mock.mock_open(read_data=uid_map)()
            return opened

        for text, expected in ((whole, False), (namespace, True)):
            with self.subTest(uid_map=text.split()), \
                    mock.patch.object(as_root.os.path, "exists", return_value=False), \
                    mock.patch("builtins.open", side_effect=files(text)):
                self.assertEqual(as_root.in_container(), expected)
        # An LXC without systemd: what its first process was given.
        with mock.patch.object(as_root.os.path, "exists", return_value=False), \
                mock.patch("builtins.open", side_effect=files(whole, b"container=lxc\0")):
            self.assertTrue(as_root.in_container())

    def test_one_request_at_a_time(self):
        inside, most = [0], [0]

        def handle(_request):
            inside[0] += 1
            most[0] = max(most[0], inside[0])
            threading.Event().wait(0.05)
            inside[0] -= 1
            return {"ok": True}

        with _as_root(), mock.patch.object(helper, "handle", side_effect=handle):
            threads = [threading.Thread(target=client.PrivilegedClient().request,
                                        args=({"action": "ping"},)) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(5)
        self.assertEqual(most[0], 1)

    def test_the_pmu_s_counters_are_not_inherited(self):
        reading, writing = os.pipe()
        self.addCleanup(os.close, reading)
        self.addCleanup(os.close, writing)
        os.set_inheritable(writing, True)
        with _as_root(), mock.patch.dict(helper._PMU_FDS,
                                         {"gpu": {"i915": {"rcs0-busy": writing}}}, clear=True), \
                mock.patch.object(helper, "handle", return_value={"ok": True}):
            client.PrivilegedClient().request({"action": "gpu_pmu"})
        self.assertFalse(os.get_inheritable(writing))

    def test_as_the_user_still_through_the_helper(self):
        with mock.patch.object(client, "already_root", return_value=False), \
                mock.patch.object(helper, "handle") as handle:
            asked = client.PrivilegedClient()
            self.assertFalse(asked.connected())
            with self.assertRaises(client.HelperError):
                asked.request({"action": "ping"})
        handle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
