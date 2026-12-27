"""Which functions of two builds of the native module aren't the same code.

    same_code.py BEFORE.so NOW.so

By what `objdump` reads of each, instruction by instruction, without where
things are: a constant that changes elsewhere moves every address after it,
and the code is the same. Ends with 1 if any function differs, or is only in
one of the two.
"""

import re
import subprocess
import sys

# «call 1a2b0 <name+0x10>» and «lea 0x3f2a(%rip),%rdi  # 5c100 <name>»: what
# it goes to stays, by its name, and where it is goes.
_ADDRESSES = ((re.compile(r"\s*# [0-9a-f]+(?: <[^>]*>)?$"), ""),
              (re.compile(r"-?0x[0-9a-f]+\(%rip\)"), "(%rip)"),
              # A constant without a name is numbered by what else there is.
              (re.compile(r"<(?:anon|\.L|switch\.table)[^>]*>"), "<constant>"),
              (re.compile(r"(?:\b[0-9a-f]+ )?<([^>+]+)(?:\+0x[0-9a-f]+)?>"), r"<\1>"))


def functions(path: str) -> dict[str, list[str]]:
    listing = subprocess.run(["objdump", "-d", "--no-show-raw-insn", "--no-addresses", path],
                             capture_output=True, text=True, check=True).stdout
    found: dict[str, list[str]] = {}
    lines: list[str] = []
    for line in listing.splitlines():
        if name := re.match(r"<(.+)>:$", line):
            # The linker's own steps to another library hold a number each.
            lines = [] if name[1].endswith("@plt") else found.setdefault(name[1], [])
        elif line.startswith("\t"):
            for pattern, instead in _ADDRESSES:
                line = pattern.sub(instead, line)
            # What the linker puts between two functions.
            if not re.match(r"\s*(?:nop|int3|data16|xchg\s+%ax,%ax|cs nop)", line):
                lines.append(line.strip())
    return found


if __name__ == "__main__":
    before, now = functions(sys.argv[1]), functions(sys.argv[2])
    differ = sorted(name for name in before.keys() | now.keys()
                    if before.get(name) != now.get(name))
    print(f"{len(before)} functions before, {len(now)} now, {len(differ)} not the same")
    for name in differ:
        old, new = before.get(name), now.get(name)
        if old is None or new is None:
            print(f"  {name[:150]}: only {'before' if new is None else 'now'}")
            continue
        first = next((pair for pair in zip(old, new) if pair[0] != pair[1]), ("", "one is longer"))
        print(f"  {name[:150]}: {len(old)} instructions, now {len(new)}: {first[0]} | {first[1]}")
    sys.exit(bool(differ))
