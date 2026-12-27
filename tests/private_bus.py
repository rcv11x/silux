"""A D-Bus of the tests' own, with a logind that hands back a descriptor: just
enough of the protocol (the D-Bus specification, 0.43) for QtDBus to connect,
ask and be answered as by the real ones, on a machine without either. What a
stand-in in Python can't show is what PySide does with a real answer.
"""

import array
import contextlib
import os
import pathlib
import socket
import struct
import tempfile
import threading

RETURN, ERROR = 2, 3
# Header fields: the member called, an error's name, the answered message, whom
# to, by whom, the body's types and how many descriptors come along.
MEMBER, WHY, REPLY_TO, TO, BY, TYPES, DESCRIPTORS = 3, 4, 5, 6, 7, 8, 9
CLIENT, LOGIND = ":1.7", ":1.1"


def _padded(data: bytes, to: int) -> bytes:
    return data + bytes(-len(data) % to)


def _text(value: str) -> bytes:
    return struct.pack("<I", len(value)) + value.encode() + b"\0"


def _field(code: int, kind: str, value) -> bytes:
    """A header field: its code, and a variant with its value."""
    signature = bytes([code, len(kind)]) + kind.encode() + b"\0"
    if kind == "g":
        return signature + bytes([len(value)]) + value.encode() + b"\0"
    return _padded(signature, 4) + (_text(value) if kind == "s" else struct.pack("<I", value))


def _message(kind: int, serial: int, to: int, types: str = "", body: bytes = b"",
             descriptors: int = 0) -> bytes:
    fields = [_field(REPLY_TO, "u", to), _field(TO, "s", CLIENT), _field(BY, "s", LOGIND)]
    if kind == ERROR:
        fields.append(_field(WHY, "s", "org.freedesktop.DBus.Error.UnknownMethod"))
    if types:
        fields.append(_field(TYPES, "g", types))
    if descriptors:
        fields.append(_field(DESCRIPTORS, "u", descriptors))
    joined = b""
    for field in fields:
        joined = _padded(joined, 8) + field
    return _padded(struct.pack("<cBBBII", b"l", kind, 1, 1, len(body), serial)
                   + struct.pack("<I", len(joined)) + joined, 8) + body


def _member(fields: bytes) -> str:
    """The method a call names, out of its header's fields."""
    mark = bytes([MEMBER, 1]) + b"s\0"
    at = next(i for i in range(0, len(fields), 8) if fields[i:i + 4] == mark) + 4
    length = struct.unpack_from("<I", fields, at)[0]
    return fields[at + 4:at + 4 + length].decode()


class Bus:
    def __init__(self, path: str):
        self.address = f"unix:path={path}"
        self.asked: list[str] = []
        self._server = socket.socket(socket.AF_UNIX)
        self._server.bind(path)
        self._server.listen()
        # What is handed over is this pipe's writing end: once every copy of
        # it is closed, its reading end says so.
        self.reading, self._writing = os.pipe()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._server.shutdown(socket.SHUT_RDWR)
        self._server.close()
        self._thread.join(5)
        os.close(self.reading)
        os.close(self._writing)

    def _serve(self) -> None:
        while True:
            try:
                client, _address = self._server.accept()
            except OSError:
                return
            with client, contextlib.suppress(OSError, EOFError):
                self._greet(client)
                self._answer(client)

    @staticmethod
    def _exactly(client: socket.socket, size: int) -> bytes:
        data = b""
        while len(data) < size:
            piece = client.recv(size - len(data))
            if not piece:
                raise EOFError
            data += piece
        return data

    def _greet(self, client: socket.socket) -> None:
        line = b""
        while True:
            line += self._exactly(client, 1)
            if not line.endswith(b"\r\n"):
                continue
            if line.startswith(b"BEGIN"):
                return
            client.sendall(b"AGREE_UNIX_FD\r\n" if line.startswith(b"NEGOTIATE")
                           else b"OK " + b"0" * 32 + b"\r\n")
            line = b""

    def _answer(self, client: socket.socket) -> None:
        serial = 0
        while True:
            _order, _kind, _flags, _version, body, call, fields = struct.unpack(
                "<cBBBIII", self._exactly(client, 16))
            member = _member(self._exactly(client, fields + -fields % 8))
            self._exactly(client, body)
            self.asked.append(member)
            serial += 1
            if member == "Inhibit":
                client.sendmsg([_message(RETURN, serial, call, "h", struct.pack("<I", 0), 1)],
                               [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                                 array.array("i", [self._writing]))])
            elif member in ("Hello", "GetNameOwner"):
                client.sendall(_message(RETURN, serial, call, "s", _text(
                    CLIENT if member == "Hello" else LOGIND)))
            elif member in ("AddMatch", "RemoveMatch"):
                client.sendall(_message(RETURN, serial, call))
            else:
                client.sendall(_message(ERROR, serial, call))


@contextlib.contextmanager
def running():
    with tempfile.TemporaryDirectory(prefix="silux-bus-") as tmp:
        bus = Bus(str(pathlib.Path(tmp) / "bus"))
        try:
            yield bus
        finally:
            bus.close()
