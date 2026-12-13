# Engineering rules

The rules Silux's code follows, with where each one is checked. The first
list holds the design up; the second came from bugs on other people's
machines. [AGENTS.md](../AGENTS.md) summarises them; the long reasons are in
[docs/convenciones.md](convenciones.md) and [docs/arquitectura.md](arquitectura.md)
(both in Spanish).

## The design rules

They aren't style preferences: each one comes from a concrete problem.

1. **The model stores numbers, not text.** `freq_hz: int`, never
   `"2.90 GHz"`. All formatting lives in `silux/render.py` and happens when
   painting. The same for any decision: if a function already decides
   something, it isn't reimplemented beside it.
2. **`Snapshot` is immutable.** Providers write into a mutable `Draft`,
   which is frozen; the interface compares snapshots and repaints what
   changed.
3. **`cpu.types` is a list.** A hybrid Intel has P, E and LP-E cores with
   different caches and clocks ([hibridos.md](hibridos.md)).
4. **Nothing is read on the interface thread.** `ui/sampler.py` is a
   QThread; CPU affinity for CPUID is set there, and polkit's dialog opens
   there.
5. **A missing datum is explained.** A `Note` with its reason instead of
   hiding the section; each page shows only its own notes. What this
   hardware doesn't have isn't painted with a dash: it is hidden and named
   at the foot. What is missing for lack of permissions carries a padlock:
   it can be fixed. A bug in our own code is never explained as something
   the machine lacks: it is an error, and the report carries its trace
   (`silux/failures.py`).
6. **Widgets refreshed often are reused.** `ChipRow` and `Table` rewrite
   the text of what already exists; tests watch it.
7. **Budget: 200 MB of memory, with a warning past 180, and CPU on the
   reference machine for the most expensive page: 7 % of a core visible
   without smooth motion, 9 % with it and 5.5 % hidden**
   ([rendimiento.md](rendimiento.md)). `tools/medir_consumo.py` checks it,
   warns past 180 MB and exits with 1 if anything is over.
   What isn't seen isn't painted: the full snapshot goes to the open page,
   and the others keep their history (`record`).
8. **What costs memory permanently goes to another process.** OpenGL,
   Vulkan and OpenCL are asked in a child (`gpuapi.query()`) that dies after
   answering; a driver that crashes only takes the child with it.
9. **The interface responds at once.** What changes (permissions, a disk
   plugged in, a datum appearing or going) shows on the open page without
   leaving and coming back (`tests/test_al_momento.py`).
10. **Each datum goes on its part's page, and Inicio only summarises with a
    link.** No new page without proposing it first.
11. **One sizing system.** Font, control heights, margins and gaps come from
    `theme.METRICS` and the stylesheet; nothing has sizes of its own.
    Buttons are `widgets.Button` and combos `widgets.ElidingComboBox`.
    `tests/test_control_size.py` and `TestEveryFontAt720`
    (`tests/test_anchura.py`) check every page of every dump fits at 720 px
    with every font.

## What other people's machines taught

Each one came from a bug on a machine that wasn't ours. They apply to new
code.

- **What works with our dumps isn't tested.** What reads or covers the
  machine is also tested with other people's data mounted over it
  (`tests/test_annex_on_other_machines.py`).
- **A person's data** (the machine's name, the user) is searched for and
  covered as a whole word, never inside paths, drivers, models or brands. A
  name everyone has (a brand, a family, a distribution, a driver, a short
  one) isn't searched. What the anonymiser writes is never data. It is
  searched in the text as read, never in its written JSON.
- **A disk's type doesn't come from `rotational` alone**: the kernel sets it
  to 1 for virtual disks and for almost everything on USB.
- **A part's identity needs its model**, not only its family; what a
  hypervisor declares isn't looked up in the table.
- **A maker's unit or format comes from its source** (smartmontools'
  `drivedb.h`, NVML as is), not assumed; and a datum that doesn't fit
  another (less written than used) isn't shown.
- **A warning says what is known**: it doesn't blame a module if the cause
  may be the BIOS. And «doesn't have it» isn't «don't know».
- **What Silux launches gets `system_env.system_environment()`**; only its
  own Python keeps the AppImage's environment.
- **What is used from the system goes in `system_deps.py`**, with the
  package that brings it on Debian, Ubuntu, Fedora, Arch and Gentoo
  (`tests/test_system_deps.py`). A program is also looked for in
  `/usr/sbin`: Debian's `PATH` doesn't have it.
- **What watches `os` or `io` is tested on Python 3.10**: its `pathlib`
  keeps its own copies from import time.
- **No subtracting counters without a valid window.** Everything that
  divides the difference of two readings by time goes through
  `providers/counters.py`: a window shorter than half the interval, or a
  counter going backwards, gives no datum, and that reading becomes the new
  base (`tests/test_counter_windows.py`).
- **The impossible is dropped on its own**: a voltage that doesn't fit drops
  the voltage, not the good speed read beside it. A watt that is negative,
  or above what the part can draw, doesn't enter the chart, the maximum or
  the average, and the report gives its numbers.
- **If the driver doesn't give a measurement, its place isn't filled with
  another figure.** Another figure the driver publishes beside it goes
  under its own name. And **a datum only appears under its own name**: what
  comes from another source (the SPD's nominal voltage, the EDID's
  preferred resolution) says so in the field itself and in `--json`.
- **A temperature's colour comes only from the limits the part declares**
  (`silux/thermal.py`): amber from its `max`, red from its `crit`; without
  limits, no colour. The only exception is the Tjmax on AMD's sheet (Zen 2
  onwards), which only warns. Filler values (0, 0 K, 0xFFFF K) aren't
  limits.
- **Every temperature shown goes through `render`**, never «°C» by hand
  (`tests/test_fahrenheit.py`).
- **A single reading isn't the interval**: what the hardware gives as an
  instant is read between samples and its average shown. And asleep isn't
  0: it is «en reposo».
- **What is said of a part is checked on that part**, and a state that
  switches on also switches back.
- **A CPUID flag the BIOS removes doesn't say the part lacks it**: the
  maker's sheet decides. A figure the kernel computes on the firmware's
  base isn't valid if that base isn't the factory's.
- **A fix is compared with the reference tool** (`df`, `sensors`…) on a
  real machine, not with the symptom going away.
- **On screen, plain language**: no paths, nodes or hwmon. Where it was
  looked for goes to the note's `detail`, which only the report writes.
- **Logic never decides on translated text**: it uses codes, keys or raw
  values; translation comes last (`tests/test_language_independence.py`).
- **A number with its noun goes through `render.counted`**
  (`tests/test_plurals.py`).
- **What runs as root writes no file.**
- **A chart draws one series**, each point with its `Series(key, unit)`
  (`tests/test_chart_series.py`).
- **Test data for a binary format is validated against real bytes or the
  specification**, never built with what the decoder understands.
- **A datum each maker keeps its own way is read by family**; without a
  known family and with disagreeing halves there is no figure.
- **A register is decoded by the part's generation**, with the source in
  the commit; where sources disagree, no figure.
- **What two pages show is read once per snapshot** (`base.read_hwmon_once`).
- **A dump keeps what the source answered, never what Silux concluded**
  (`nvml_record.py`). What comes out of a dump with a single reading is the
  dump's, not the part's.
- **What is mounted from a device-mapper (LUKS, LVM) belongs to the
  partition under it**, following `slaves`, for a one-device chain. And
  **what the kernel registers isn't what is there**, but something did
  answer: `i2c_register_spd` only creates an SPD device that answers a read.
