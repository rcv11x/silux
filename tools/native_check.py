"""Check that a built AppImage measures with its native module.

Run with the AppImage's own interpreter, extracted, so that what is checked
is what ships:

    ./silux-x86_64.AppImage --appimage-extract > /dev/null
    PYTHONHOME=squashfs-root/usr PYTHONPATH=squashfs-root/usr/lib/python \\
        squashfs-root/usr/bin/python3 tools/native_check.py [FOLDER]

A short memory test, a short disk test and a short processor test, as the
window runs them (each in a child process): the module loads and all come
back with figures. The disk test reads a 64 MiB file without a name in
FOLDER (the current one by default), which has to be on a disk, not in
memory. The processor test runs once with each instruction tier this
machine has, and every unit has to give the table's fingerprint. Exits 1
with the reason if not.
"""

import os
import sys

KIB, MIB = 1024, 1024 * 1024


def fail(message: str) -> int:
    print(f"native check: {message}", file=sys.stderr)
    return 1


def main() -> int:
    from silux import memtest

    native = memtest.native_module()
    if native is None:
        return fail("silux_bench doesn't load")
    print("silux_bench", ", ".join(native.instruction_sets()))
    cpus = tuple(native.allowed_cpus()[:2])
    plan = memtest.Plan(cpu=cpus[0], cpus=cpus, sizes=memtest.curve_sizes(64 * KIB),
                        ram_block=None, ram_block_limited=False, single_bytes=2 * MIB,
                        multi_bytes=2 * MIB if len(cpus) > 1 else None,
                        caches=(("L1", 32 * KIB),))
    result = memtest.run(plan)
    if result.engine != "native" or result.reason is not None:
        return fail(f"memory test: {result.engine} {result.reason} {result.detail}")
    if not result.points or not result.rates:
        return fail("memory test: no figures")
    print(f"memory: L1 {result.level('L1').nanoseconds:.2f} ns, "
          f"read {result.rate('read', 1).bytes_per_second / 1e9:.1f} GB/s "
          f"({result.rates[0].isa})")
    return check_disk(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())


def check_disk(folder: str) -> int:
    from silux import disktest

    plan = disktest.make_plan(folder, bytes_=64 * MIB, laps=1, lap_seconds=0.2,
                              pause_seconds=0.0, write=False)
    result = disktest.run(plan)
    if result.reason is not None or not result.measured:
        return fail(f"disk test in {folder}: {result.reason} {result.detail}")
    sequential = result.measure("SEQ1M Q8T1", "read")
    print(f"disk: {result.engine}, sequential read "
          f"{sequential.median.bytes_per_second / 1e6:.0f} MB/s on {result.filesystem}")
    return check_cpu()


def check_cpu() -> int:
    import dataclasses

    from silux import cputest

    native = cputest.native_module()
    if native is None:
        return fail("silux_bench has no processor test")
    for tier in native.cpu_info()["tiers"]:
        plan = cputest.make_plan(native.allowed_cpus()[:2], seconds=1.0, isa=tier)
        result = cputest.run(dataclasses.replace(plan, warmup=0.2))
        if not result.measured or result.wrong or not result.checked:
            return fail(f"processor test with {tier}: {result.reason} {result.detail}, "
                        f"{result.wrong} wrong of {result.checked}")
        print(f"processor: {tier}, {result.checked} units checked against the "
              f"{result.table} table, {result.rays_per_s / 1e6:.1f} M rays/s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
