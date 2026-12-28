"""A child for `test_childrun_stop` and `test_child_ends_cleanly`:
`python -m tests.stopping_child PLAN`.

It counts until it is told to stop, or up to `counts` by itself, or never
listens, or writes to a descriptor it was handed, as its plan says.
"""

import json
import os
import resource
import sys
import threading
import time

from silux import childrun


def main() -> int:
    # A child that aborts says so by how it exits, which is what the tests
    # look at: its core dump would only fill the machine's disk.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    plan = json.loads(sys.argv[1])

    def emit(message: dict) -> None:
        sys.stdout.write(json.dumps(message) + "\n")
        sys.stdout.flush()

    if "fd" in plan:
        os.write(plan["fd"], b"from the child")
        emit({"result": {"wrote": True}})
        return 0
    if "stderr" in plan:
        # These bytes on its error output, and no result.
        os.write(2, bytes.fromhex(plan["stderr"]))
        return 1
    if "noisy" in plan:
        # More on its error output than a pipe holds, before its result.
        sys.stderr.write("warning\n" * (plan["noisy"] // 8))
        sys.stderr.flush()
        emit({"result": {"noisy": True}})
        return 0
    if "quiet_s" in plan:
        # One message, and nothing else until its time is up.
        emit({"pid": os.getpid()})
        time.sleep(plan["quiet_s"])
        return 0
    asked = threading.Event()
    if plan.get("listens"):
        childrun.when_input_closes(asked.set)
    count = 0
    limit = plan.get("counts")
    while not asked.is_set() and (limit is None or count < limit):
        count += 1
        emit({"count": count})
        time.sleep(0.02)
    emit({"result": {"counted": count}})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
