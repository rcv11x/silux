"""A module's own `time`, for a test that fakes its clock or its sleep.

`mock.patch.object(cli.time, "sleep", …)` doesn't patch the terminal's sleep:
`cli.time` is the `time` module itself, so it patches it for the whole
process. pytest-xdist's own threads sleep too, and a sleep that raised
KeyboardInterrupt (the terminal's Ctrl+C, simulated) now and then took the
worker down: «node down: keyboard-interrupt», a test failed that had done
nothing wrong. `own_time` hands the module a namespace of its own instead:
the real `time`, but for what the test replaces.

    with mock.patch.object(cli, "time", own_time(sleep=…)):
"""

import time
import types


def own_time(**replaced) -> types.SimpleNamespace:
    """The `time` module's functions, with `replaced` over them, for one
    module to see as its `time`; the process's stays as it is."""
    names = {name: getattr(time, name) for name in dir(time) if not name.startswith("_")}
    names.update(replaced)
    return types.SimpleNamespace(**names)
