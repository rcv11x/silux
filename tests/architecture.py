"""The suite on another processor than an x86-64: what a test is about, and
what it can't do without one.

Most of what an x86 does differently is asked of `uname -m`, and a test of
that runs anywhere once the answer is an x86's (`as_x86`). What needs its
instructions (`needs_x86`) is skipped on another one, with the reason. On an
x86-64 neither changes a thing: every test runs, as it did.
"""

import contextlib
import os
import platform
import struct
import unittest
from unittest import mock

X86 = "x86_64"


@contextlib.contextmanager
def machine(name: str):
    """`uname -m` saying `name`, and Silux's own copy built for it."""
    from silux import updates

    real = os.uname()
    with mock.patch.object(os, "uname", lambda: os.uname_result((*real[:4], name))), \
            mock.patch.object(platform, "machine", lambda: name), \
            mock.patch.object(updates, "own_architecture", lambda: name):
        yield


def appimage(name: str, more: bytes = b"") -> bytes:
    """The header of an AppImage for the architecture `name`, and `more`."""
    return (b"\x7fELF\x02\x01\x01\x00AI\x02" + bytes(5) + struct.pack(
        "<HH", 2, {"x86_64": 62, "aarch64": 183, "riscv64": 243}[name]) + more)


def _during_the_class(cls, enter):
    """`enter()`'s context around everything `cls` runs, its `setUpClass`
    too."""
    prepare = cls.setUpClass.__func__

    def set_up_class(case):
        context = enter()
        context.__enter__()
        case.addClassCleanup(context.__exit__, None, None, None)
        prepare(case)

    cls.setUpClass = classmethod(set_up_class)
    return cls


def as_x86(cls):
    """A test class about an x86-64's copy, wherever the suite runs."""
    return _during_the_class(cls, lambda: machine(X86))


def packaged_for_x86(cls):
    """A test class about the AppImage that ships, whose name, recipe and
    guards the packager chooses when it is read, by the machine it is on."""
    import tools.build_appimage as build

    return _during_the_class(cls, lambda: mock.patch.multiple(
        build, ARCH=X86, ARM=False, NATIVE_TARGET_CPU="x86-64", SETS=build.JUEGOS))


def is_x86(snapshot) -> bool:
    """Whether the machine a dump is of is an x86's."""
    from silux import features

    return features.is_x86(snapshot.cpu.types[0].architecture)


def needs_x86(why: str):
    """For what runs an x86-64's own instructions."""
    return unittest.skipUnless(platform.machine() == X86, f"only on an x86-64: {why}")
