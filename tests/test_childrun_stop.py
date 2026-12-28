"""Stopping a test's child: asked first if its work is worth keeping, killed
if it doesn't answer, and what it is handed besides its plan."""

import json
import os
import sys
import threading
import time
import unittest

from silux import childrun

CHILD = "tests.stopping_child"


def _run(plan: dict, stop_after: float, **more) -> tuple[childrun.Outcome, list, float]:
    """The outcome of a child stopped `stop_after` seconds after its first
    message, the messages it sent and how long stopping it took."""
    stop, first = threading.Event(), threading.Event()
    messages = []

    def on_message(message: dict) -> None:
        messages.append(message)
        first.set()

    def stopper() -> None:
        first.wait(30)
        time.sleep(stop_after)
        stopped_at.append(time.monotonic())
        stop.set()

    stopped_at: list[float] = []
    threading.Thread(target=stopper, daemon=True).start()
    outcome = childrun.run(CHILD, json.dumps(plan), on_message, stop, 60, **more)
    return outcome, messages, time.monotonic() - stopped_at[0]


@unittest.skipUnless(sys.platform.startswith("linux"), "the tests' children are Linux's")
class TestStoppingAChild(unittest.TestCase):

    def test_a_child_that_listens_answers_with_what_it_had(self):
        outcome, messages, took = _run({"listens": True}, 0.2, grace_s=5.0)
        self.assertTrue(outcome.cancelled)
        # Its own count, which only it knew: it wasn't killed.
        self.assertEqual(outcome.answer, {"counted": messages[-1]["count"]})
        self.assertGreater(outcome.answer["counted"], 3)
        self.assertLess(took, 2.0)

    def test_a_child_that_doesnt_listen_is_killed_after_its_moment(self):
        outcome, _messages, took = _run({"listens": False}, 0.1, grace_s=0.4)
        self.assertTrue(outcome.cancelled)
        self.assertIsNone(outcome.answer)
        self.assertGreater(took, 0.35)
        self.assertLess(took, 3.0)

    def test_a_child_that_writes_much_on_its_error_output_still_answers(self):
        # Its standard error was read only after its standard output ended:
        # past the pipe's 64 KiB the child waited for room to write, the
        # parent for its result, and the test for the time limit.
        began = time.monotonic()
        outcome = childrun.run(CHILD, json.dumps({"noisy": 256 * 1024}), timeout_s=8)
        self.assertEqual(outcome.answer, {"noisy": True})
        self.assertLess(time.monotonic() - began, 5.0)

    def test_without_a_moment_it_is_killed_at_once_and_has_no_answer(self):
        outcome, _messages, took = _run({"listens": False}, 0.1)
        self.assertEqual(outcome, childrun.Outcome(cancelled=True))
        self.assertLess(took, 2.0)

    def test_ctrl_c_takes_the_child_with_it(self):
        """In a terminal it comes up in whoever reads the child. The child went
        on, and the terminal with it, until its test was over."""
        said = []

        def on_message(message: dict) -> None:
            said.append(message)
            raise KeyboardInterrupt

        began = time.monotonic()
        with self.assertRaises(KeyboardInterrupt):
            childrun.run(CHILD, json.dumps({"quiet_s": 12}), on_message)
        self.assertLess(time.monotonic() - began, 6)
        # Gone, or on its way: no process of that number does anything.
        pid, deadline = said[0]["pid"], time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                with open(f"/proc/{pid}/stat", encoding="utf-8") as stat:
                    if stat.read().rpartition(")")[2].split()[0] == "Z":
                        break
            except (FileNotFoundError, ProcessLookupError):
                break
            time.sleep(0.05)
        else:
            self.fail("the child is still running")

    def test_the_child_keeps_the_descriptors_it_is_handed(self):
        read_end, write_end = os.pipe()
        try:
            outcome = childrun.run(CHILD, json.dumps({"fd": write_end}),
                                   pass_fds=[write_end])
            os.close(write_end)
            write_end = None
            self.assertEqual(outcome.answer, {"wrote": True})
            self.assertEqual(os.read(read_end, 100), b"from the child")
        finally:
            os.close(read_end)
            if write_end is not None:
                os.close(write_end)

    def test_a_descriptor_it_wasnt_handed_isnt_there(self):
        read_end, write_end = os.pipe()
        try:
            outcome = childrun.run(CHILD, json.dumps({"fd": write_end}))
            self.assertIsNone(outcome.answer)
            self.assertIn("OSError", outcome.detail)
        finally:
            os.close(read_end)
            os.close(write_end)

    def test_what_a_child_wrote_is_read_whatever_its_bytes(self):
        # Bytes that aren't UTF-8 stopped the reading with a UnicodeDecodeError;
        # an escape sequence went on to the report, which a terminal runs.
        said = b"before \xff\xfe \x1b[31mred\x1b[0m\x07 after\n"
        outcome = childrun.run(CHILD, json.dumps({"stderr": said.hex()}))
        self.assertIsNone(outcome.answer)
        self.assertIn("before", outcome.detail)
        self.assertIn("after", outcome.detail)
        self.assertEqual([c for c in outcome.detail if ord(c) < 0x20 or c == "\x7f"], [])


if __name__ == "__main__":
    unittest.main()
