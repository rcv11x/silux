"""A terminal just able to show what Silux draws: the escape sequences of
`cputest_screen` and `cli`, and an error for any other. What it holds is what
a person would see, which the bytes alone don't say."""

import re

_ESCAPE = re.compile(r"\033\[([?\d;]*)([A-Za-z])")


class Emulated:

    def __init__(self, columns: int = 80, lines: int = 24) -> None:
        self.columns, self.lines = columns, lines
        # Apart from the shell's own, as `--watch` and the test's.
        self.apart = False
        self.cursor_shown = True
        self._rest = b""
        self._style = ""
        self._kept = None
        self._clear()

    def _clear(self) -> None:
        # (character, its colour's codes) in each cell.
        self.cells = [[(" ", "")] * self.columns for _line in range(self.lines)]
        self.row = self.column = 0

    def resize(self, columns: int, lines: int) -> None:
        self.columns, self.lines = columns, lines
        self.cells = [(line + [(" ", "")] * columns)[:columns] for line in self.cells[:lines]]
        self.cells += [[(" ", "")] * columns for _line in range(lines - len(self.cells))]
        self.row, self.column = min(self.row, lines - 1), min(self.column, columns)

    def feed(self, data: bytes, encoding: str = "utf-8") -> None:
        data, self._rest = self._rest + data, b""
        # What a read cut in half waits for the next.
        if (cut := data.rfind(b"\033")) >= 0 and not _ESCAPE.match(data[cut:].decode("latin-1")):
            data, self._rest = data[:cut], data[cut:]
        while True:
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError as error:
                if error.end < len(data) or len(data) - error.start > 3:
                    raise
                data, self._rest = data[:error.start], data[error.start:] + self._rest
        at = 0
        while at < len(text):
            if text[at] == "\033":
                escape = _ESCAPE.match(text, at)
                self._escape(escape[1], escape[2])
                at = escape.end()
                continue
            self._put(text[at])
            at += 1

    def _put(self, letter: str) -> None:
        if letter == "\r":
            self.column = 0
        elif letter == "\n":
            self._down()
        else:
            if self.column >= self.columns:
                self.column = 0
                self._down()
            self.cells[self.row][self.column] = (letter, self._style)
            self.column += 1

    def _down(self) -> None:
        if self.row + 1 < self.lines:
            self.row += 1
        else:
            self.cells = self.cells[1:] + [[(" ", "")] * self.columns]

    def _escape(self, codes: str, what: str) -> None:
        if what == "m":
            self._style = ("" if codes in ("", "0") else
                           ";".join(filter(None, (self._style, codes))))
        elif what == "H":
            row, column = (int(code or 1) for code in (codes.split(";") if codes else ("1", "1")))
            self.row, self.column = min(row, self.lines) - 1, column - 1
        elif (codes, what) == ("2", "J"):
            row, column = self.row, self.column
            self._clear()
            self.row, self.column = row, column
        elif (codes, what) == ("2", "K"):
            self.cells[self.row] = [(" ", "")] * self.columns
        elif (codes, what) == ("", "K"):
            line = self.cells[self.row]
            line[self.column:] = [(" ", "")] * (self.columns - self.column)
        elif codes == "?25":
            self.cursor_shown = what == "h"
        elif (codes, what) == ("?1049", "h"):
            self._kept = self.cells, self.row, self.column
            self.apart = True
            self._clear()
        elif (codes, what) == ("?1049", "l"):
            self.apart = False
            self.cells, self.row, self.column = self._kept
            self.resize(self.columns, self.lines)
        else:
            raise AssertionError(f"an escape sequence nobody expects: {codes}{what}")

    def text(self) -> str:
        return "\n".join("".join(letter for letter, _style in line).rstrip()
                         for line in self.cells).rstrip()
