"""NVML's answers, call by call, for the dumps.

While dumping, each NVML call is recorded with its return code and what the
library wrote in each output argument. A mounted dump that has that record
answers the same calls from it, so `nvml.py` runs whole on a real card's
answers, as it does with CPUID and the DRM ioctls. Without the record (the
dumps made before it) the provider uses the cards it kept, as before.

A call is known by its function, the card's index and the arguments that
choose what is asked. Repeated calls are answered in the order they were
recorded, the last answer from then on.
"""

from __future__ import annotations

import ctypes
import json
from typing import Any, Callable, Optional

from . import sysroot

SPACE = "nvml_calls"

# GetSamples' last timestamp seen changes between readings without changing
# the question: left out of the key.
VARYING = {"nvmlDeviceGetSamples": {2}}

# Fields the caller fills in before the call: they say what is asked.
INPUT_FIELDS = {"_Field": ("fieldId",), "_Temperature": ("version", "sensorType"),
                "_FanSpeedInfo": ("version", "fan")}

# The serial number names the card: recorded blank.
BLANKED = {"nvmlDeviceGetSerial"}
# The UUID names it too: recorded as anonymize covers it, zeros of the same
# length, as a dump keeps a card's unique_id from sysfs. As NVML said it, the
# dumper's privacy check refused the whole annex.
MASKED = {"nvmlDeviceGetUUID"}

HANDLE_BY_INDEX = {"nvmlDeviceGetHandleByIndex_v2", "nvmlDeviceGetHandleByIndex"}

# NVML_ERROR_FUNCTION_NOT_FOUND: a recorded function asked something the
# dump has no answer for.
NOT_RECORDED = 13

_BYREF = type(ctypes.byref(ctypes.c_int()))
_COMPOUND = (ctypes.Structure, ctypes.Union, ctypes.Array)

# One replay per mounted dump: NVML closed and opened again goes on from
# where the record was, as the card did.
_replays: dict[Any, "_Replay"] = {}


def in_dump() -> bool:
    """Whether a dump is mounted and recorded NVML's calls."""
    return sysroot.active() and sysroot.did_record(SPACE)


def library(load: Callable[[], Any]) -> Any:
    """What NVML is asked through: the mounted dump's record, or what `load`
    gives, recorded while dumping. None with a dump that has no record, as
    the machine's NVML never answers for a dump."""
    if sysroot.active():
        if not in_dump():
            return None
        root = sysroot.root()
        # Read through `recorded`, which keeps the record when a mounted dump
        # is dumped again.
        record = sysroot.recorded(SPACE, "record", lambda: None) or {}
        return _replays.setdefault(root, _Replay(record))
    lib = load()
    recording = sysroot.recording(SPACE)
    if lib is None or recording is None:
        return lib
    return _Recording(lib, recording.setdefault("record", {}))


class _Recording:
    """The library, noting each call and its answer."""

    def __init__(self, lib: Any, record: dict) -> None:
        self._lib = lib
        self._record = record
        record.setdefault("functions", {})
        record.setdefault("calls", {})
        self._cards: dict[int, int] = {}

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        function = getattr(self._lib, name, None)
        self._record["functions"][name] = function is not None
        if function is None:
            return None
        return lambda *args: self._call(name, function, args)

    def _call(self, name: str, function, args: tuple):
        key = _key(name, args, self._cards.get)
        calls = self._record["calls"].setdefault(key, [])
        try:
            code = function(*args)
        except (ctypes.ArgumentError, OSError) as exc:
            calls.append({"raise": str(exc)})
            raise
        if name in HANDLE_BY_INDEX and code == 0:
            self._cards[_target(args[1]).value] = args[0].value
        written = [_written(arg) for arg in args]
        if name in BLANKED:
            written = ["" if isinstance(value, str) else value for value in written]
        elif name in MASKED:
            written = ["0" * len(value) if isinstance(value, str) else value for value in written]
        calls.append({"code": code, "out": written})
        return code


class _Replay:
    """The library as the dump recorded it."""

    def __init__(self, record: dict) -> None:
        self._functions = record.get("functions") or {}
        self._calls = record.get("calls") or {}
        self._served: dict[str, int] = {}

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        if not self._functions.get(name):
            return None
        return lambda *args: self._answer(name, args)

    def _answer(self, name: str, args: tuple):
        key = _key(name, args, lambda handle: handle - 1 if handle else None)
        answers = self._calls.get(key)
        if not answers:
            return NOT_RECORDED
        turn = self._served.get(key, 0)
        self._served[key] = turn + 1
        answer = answers[min(turn, len(answers) - 1)]
        if "raise" in answer:
            raise OSError(answer["raise"])
        for arg, value in zip(args, answer.get("out") or ()):
            if value is not None and arg is not None:
                _write(_target(arg), value)
        if name in HANDLE_BY_INDEX and answer["code"] == 0:
            # Any non-null handle: the card is known by it in the next calls.
            _target(args[1]).value = args[0].value + 1
        return answer["code"]


def _target(arg):
    return arg._obj if isinstance(arg, _BYREF) else arg


def _key(name: str, args: tuple, card_of: Callable[[int], Optional[int]]) -> str:
    parts: list = [name]
    for position, arg in enumerate(args):
        if position in VARYING.get(name, ()):
            parts.append("*")
        elif arg is None:
            parts.append(None)
        elif isinstance(arg, ctypes.c_void_p):
            parts.append({"card": card_of(arg.value)})
        elif isinstance(arg, ctypes._SimpleCData):
            parts.append(arg.value)
        else:
            parts.append(_asked(_target(arg)))
    return json.dumps(parts)


def _asked(obj) -> Any:
    """What an output argument says of the question: the fields filled in
    before the call, or only that it is there to be written."""
    if isinstance(obj, ctypes.Array) and obj._type_.__name__ in INPUT_FIELDS:
        return [_asked(item) for item in obj]
    fields = INPUT_FIELDS.get(type(obj).__name__)
    if fields:
        return {field: getattr(obj, field) for field in fields}
    return "out"


def _written(arg) -> Any:
    """What the call left in an argument, as JSON; None for an input."""
    if arg is None:
        return None
    obj = _target(arg)
    if isinstance(obj, ctypes.c_void_p) or (
            obj is arg and isinstance(obj, ctypes._SimpleCData)):
        return None
    return _plain(obj)


def _plain(value) -> Any:
    if isinstance(value, ctypes.Union):
        # Which member holds the value is said by another field.
        return bytes(value).hex()
    if isinstance(value, ctypes.Structure):
        return {name: _plain(getattr(value, name)) for name, *_rest in value._fields_}
    if isinstance(value, ctypes.Array):
        if value._type_ is ctypes.c_char:
            return value.value.decode("utf-8", "replace")
        return [_plain(item) for item in value]
    if isinstance(value, ctypes._SimpleCData):
        return value.value
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _write(obj, value) -> None:
    """Put back in `obj` what `_plain` made of it."""
    if isinstance(obj, ctypes.Union):
        data = bytes.fromhex(value)[:ctypes.sizeof(obj)]
        ctypes.memmove(ctypes.addressof(obj), data, len(data))
    elif isinstance(obj, ctypes.Structure):
        for name, kind, *_bits in obj._fields_:
            if name not in value:
                continue
            if issubclass(kind, _COMPOUND) and not _is_text(kind):
                _write(getattr(obj, name), value[name])
            elif _is_text(kind):
                setattr(obj, name, value[name].encode()[:ctypes.sizeof(kind)])
            else:
                setattr(obj, name, value[name])
    elif isinstance(obj, ctypes.Array):
        if obj._type_ is ctypes.c_char:
            obj.value = value.encode()[:len(obj)]
            return
        for index, item in enumerate(value[:len(obj)]):
            if issubclass(obj._type_, _COMPOUND):
                _write(obj[index], item)
            else:
                obj[index] = item
    elif isinstance(obj, ctypes._SimpleCData):
        obj.value = value


def _is_text(kind) -> bool:
    return issubclass(kind, ctypes.Array) and kind._type_ is ctypes.c_char
