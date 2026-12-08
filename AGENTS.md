# Silux: guide for contributors and coding agents

Silux is a hardware profiler for Linux in Python and PySide6: what CPU-Z,
GPU-Z and HWMonitor do on Windows, in one native program. It identifies the
hardware and monitors its sensors.

**What it is not: a task manager.** Processes are software, not hardware,
and Linux already has good process monitors. Nor does it show per-program
GPU usage (DRM `fdinfo` included), even though it can be read without
permissions.

This file is the project's technical guide, for people and for coding
agents alike. It is short on purpose; the detail lives in `docs/` (index at
the end). Before touching an area, read its entries in
[docs/pendientes.md](docs/pendientes.md). The interface and most of `docs/`
are in Spanish, the original language; see «Language» below.

## Running, building and testing

```bash
python3 -m silux.ui.app                 # the interface
python3 -m silux.cli                    # dump in the terminal
python3 -m silux.cli --json             # API for other programs
python3 -m silux.cli --sensors          # the sensor tree
python3 -m silux.cli --report FILE      # the full report, from the pages (--short for the short one)
uv sync --extra gui                     # development environment: pytest and PySide6
uv pip install ./native/silux_bench     # the native module of the memory and disk tests (needs Rust); again after each `uv sync`, which removes it: without it the suite skips its tests
(cd native/silux_bench && cargo test --release && cargo clippy --all-targets --features python -- -D warnings)
QT_QPA_PLATFORM=offscreen uv run pytest -n 4 -m "not a_solas"  # the suite, in parallel
QT_QPA_PLATFORM=offscreen uv run pytest -m a_solas  # the tests that measure, alone
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -t .  # without installing anything
```

The tools, each with `--help`:

```bash
python3 tools/gen_cpu_db.py            # regenerate the CPU database (libcpuid, the kernel, amd.com, cpuid)
python3 tools/gen_referencias_cpu.py --libcpuid DIR  # the 411 reference CPUs, from their dumps
python3 tools/gen_memory_limits.py --intel-desde DIR  # the maximum memory per model
python3 tools/gen_smart_units.py       # each SMART counter's unit, from smartmontools
python3 tools/gen_jep106.py            # memory makers (JEP106), from OpenOCD
python3 tools/gen_intel_gpus.py        # each Intel GPU's commercial name, from Mesa
python3 tools/gen_lang.py --write      # bring the language files up to date
python3 tools/measure_cpu_reference.py --write  # the processor test's reference machine (= 1000), at rest
python3 tools/add_cpu_result.py REPORTS  # those reports' standard test, to the comparison table (--write)
python3 tools/install_desktop.py       # menu entry: «Silux (desarrollo)»
python3 tools/volcar_gpu.py            # what the kernel publishes of each GPU
python3 tools/volcar_equipo.py NAME    # this machine, anonymised, to tests/fixtures/equipos/
python3 tools/montar_equipo.py NAME COMMAND…  # run something with a dump mounted, as the tests do
python3 tools/importar_informe.py REPORT NAME  # someone's report annex, to a dump
python3 tools/update_screen_references.py  # redo what each dump shows (and review the diff)
python3 tools/comprobar_privacidad.py  # before publishing anything
python3 tools/dump_fingerprint.py --save     # each dump's JSON and report, before a change
python3 tools/dump_fingerprint.py --compare  # and after: they must come out identical
python3 tools/medir_consumo.py         # what Silux costs, against its targets (rule 7)
python3 tools/capturas_readme.py       # the screenshots in capturas/, when publishing, at rest
python3 tools/build_appimage.py --container   # the AppImage that ships
python3 tools/probar_en_minimo.py --container # the suite on the floor's Python
python3 tools/agitar_ventana.py --ventanas 6  # Qt shutdowns with the window changing shape
python3 tools/probar_actualizador.py OLD NEW  # the updater against a fake GitHub
```

**Running the suite.**
- In parallel, the time is the suite's total work, not its longest test.
  **One suite at a time**: each process loads Qt, and two suites at once can
  freeze a 16 GB machine. Use `-n 4` at most.
- **Never pipe test output without `set -o pipefail`**, and never put
  `git commit` in the same command as the tests: behind a `tail`, the exit
  code is the `tail`'s, and a commit once went in with a failing test. Run
  the tests, check their code, then commit separately.
- The CI makes two passes: tests that compare performance figures run
  alone (`tests/conftest.py`). The suite reports how many tests ran; that
  number isn't written here. If it comes out well below the last run,
  something isn't being collected. Tests run in their own temporary folder
  (`tests/__init__.py`): they never touch the runner's settings or history.

**The floor is Python 3.10**, while development happens on 3.14: passing
here says nothing about the floor, and what breaks it isn't visible by
reading the code. The normal AppImage ships 3.14 and PySide6 6.12; the
compat one, 3.10 and PySide6 6.9, both from python-build-standalone. The CI
runs the suite with both pairs; the width tests only with the normal pair,
split in two (`tests/reparto.py`). **The AppImage is always built with
`--container`**: otherwise it takes the builder's glibc and instruction
set. Why, PySide6's two ceilings and the two processor guards:
[docs/empaquetado.md](docs/empaquetado.md).

A dump is mounted with `tools/montar_equipo.py`, never by pointing
`SILUX_SYSROOT` at its folder: git doesn't keep empty folders, and they
count.

**Screenshots** are taken offscreen, always outside the repository, and
only of Silux's own window, found by its title or identifier: never the
active window or the whole screen. What the command line forces (theme,
density, font, accent, size) applies to that run only and isn't saved.

```bash
QT_QPA_PLATFORM=offscreen python3 -m silux.ui.app \
  --screenshot "$(xdg-user-dir PICTURES)/silux-test/sensores.png" \
  --page Sensores --dark --compact --size 900x680 --anonymous
```

A page this machine doesn't have (Batería on a desktop) exits with code 2
instead of saving another page. It also takes `--font-scale`, `--accent`
and `--samples N` (with `--interval 1`, `--samples 65` captures after a
minute of charts). Every screenshot goes with `--anonymous`; what is
published (the repository, the README, release notes, social media) also
goes as WebP with the mark in its XMP. A change's before and after come
from clean commits, each in its own `git worktree` (before: the parent
commit; after: the change's), with the same theme, font and size, and no
«+» in the footer's build.

## The principles

With so much different hardware (desktops and laptops, dedicated and
integrated GPUs, processors from every era), the first rule is that **a fix
never breaks another machine**. Everything else here follows from it; the
reasons are in [docs/convenciones.md](docs/convenciones.md).

1. **Real data or nothing.** What isn't measured isn't shown; what is
   computed or inferred says so. When in doubt, don't show it: a missing
   datum is explained (rule 5), a false one casts doubt on all the others.
2. **General rules, not per-model patches.** A list of models only if it
   comes from a source of truth (the kernel, Mesa, `pci.ids`, the maker's
   sheet), cited in the code with its version.
3. **No fix breaks another machine.** The whole suite runs against every
   dump before a branch is pushed. Every reference in
   `tests/fixtures/screens/` that changes is explained in the commit, dump
   by dump: what changes and why. An unexpected change is a stop: it is
   understood before going on, never accepted by redoing the references.
4. **What isn't tested on real hardware says so** («experimental» in the
   CHANGELOG), and the code takes the conservative path.
5. **Every fix comes with its test, its dump and its screenshots:** the
   test seen failing without the fix; the case, in a dump; before and after
   screenshots from clean commits.
6. **What depends on time is tested with series.** Peaks, minimums,
   maximums, averages and warnings, with a recorded series or snapshots an
   interval apart (`tests/interval.py`), never with a single snapshot.
7. **One function decides each thing**, and the window, the report and the
   terminal say the same because they come from it.
8. **Silux doesn't disturb the machine:** it doesn't wake sleeping hardware
   (check `power/runtime_status` before reading, in hwmon too), doesn't
   load the system (design rule 7) and doesn't ask for permissions unless a
   datum on the page needs them.
9. **Privacy first:** nothing that identifies a person leaves their
   machine (below, «A person's data», and `tools/comprobar_privacidad.py`).
10. **Order:** one change per commit. Big things (a page, a provider,
    another architecture) are proposed first; anything that touches the
    privileged helper or the Rust code, always.

## The rules that hold the design up

They aren't style preferences: each one comes from a concrete problem.

1. **The model stores numbers, not text.** `freq_hz: int`, never
   `"2.90 GHz"`. All formatting lives in `silux/render.py` and happens when
   painting. The same for any decision: if a function already decides
   something, it isn't reimplemented beside it.
2. **`Snapshot` is immutable.** Providers write into a mutable `Draft`,
   which is frozen; the interface compares snapshots and repaints what
   changed.
3. **`cpu.types` is a list.** A hybrid Intel has P and E cores (and LP-E)
   with different caches and clocks. See [docs/hibridos.md](docs/hibridos.md).
4. **Nothing is read on the interface thread.** `ui/sampler.py` is a
   QThread; CPU affinity for CPUID is set there, and polkit's dialog opens
   there.
5. **A missing datum is explained.** A `Note` with its reason instead of
   hiding the section; each page shows only its own notes. What this
   hardware doesn't have isn't painted with a dash: it is hidden and named
   at the foot. What is missing for lack of permissions carries a padlock,
   which is another state: it can be fixed. A bug in our own code is never
   explained as something the machine lacks: it is an error, and the report
   carries its trace (`silux/failures.py`).
6. **Widgets refreshed often are reused.** `ChipRow` and `Table` rewrite
   the text of what already exists; tests watch it.
7. **Budget: 300 MB of memory, and CPU on the reference machine
   ([docs/rendimiento.md](docs/rendimiento.md)) for the most expensive
   page: 7 % of a core visible without smooth motion, 9 % with it and 5.5 %
   hidden.** It sits around 160 MB and 5.7 / 7.2 / 4.5 %.
   `tools/medir_consumo.py` checks it and exits with 1 if anything is over.
   What isn't seen isn't painted: the full snapshot goes to the open page,
   and the others keep their history (`record`). The known way out if
   memory gets close is building pages when they are visited.
8. **What costs memory permanently goes to another process.** OpenGL,
   Vulkan and OpenCL are asked in a child (`gpuapi.query()`) that dies after
   answering; a driver that crashes only takes the child with it.
9. **The interface responds at once.** What changes (permissions, a disk
   plugged in, a datum appearing or going) shows on the open page without
   leaving and coming back. Every action on a page has its visible effect
   on that page. `tests/test_al_momento.py` checks it: an open page that
   gets another snapshot ends up as one built directly with the second.
10. **Each datum goes on its part's page, and Inicio only summarises with a
    link.** Free memory slots in Memoria; PCIe and M.2 slots in Placa base
    (free M.2 recalled in Almacenamiento), with a line on Inicio. Devices
    without a driver, the fingerprint reader, the infrared camera and
    Thunderbolt or USB4 in Dispositivos. Missing firmware on the part's
    page, summarised in Sistema; kernel errors in Sistema; disk health in
    Almacenamiento. **No new page without proposing it first.**
11. **One sizing system.** Font, button, combo and check box heights,
    margins and gaps come from `theme.METRICS` and the stylesheet: no page
    has sizes of its own or a number set by hand. Everything grows with the
    font chosen in Ajustes, controls and their heights too, and nothing is
    cut or overlapping. Buttons are `widgets.Button` (it breaks its text into
    lines when it doesn't fit) and combos `widgets.ElidingComboBox`, the same
    on every page. `tests/test_control_size.py` and `TestEveryFontAt720`
    (`tests/test_anchura.py`) watch it: every page of every dump fits at
    720 px with every font.

The long reasons and the rest of the architecture:
[ARCHITECTURE.md](ARCHITECTURE.md) and [docs/arquitectura.md](docs/arquitectura.md).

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
  may be the BIOS. And «doesn't have it» isn't «don't know»: the first is
  said.
- **What Silux launches gets `system_env.system_environment()`**; only its
  own Python keeps the AppImage's environment.
- **What is used from the system goes in `system_deps.py`**, with the
  package that brings it on Debian, Ubuntu, Fedora, Arch and Gentoo; if it
  is missing, Diagnóstico says so. `docs/dependencias.md` says the same
  (`tests/test_system_deps.py`). A program is also looked for in
  `/usr/sbin`: Debian's `PATH` doesn't have it.
- **What watches `os` or `io` is tested on Python 3.10** (the compat): its
  `pathlib` keeps its own copies from import time.
- **No subtracting counters without a valid window.** Everything that
  divides the difference of two readings by time goes through
  `providers/counters.py`: a window shorter than half the interval, or a
  counter going backwards, gives no datum, and that reading becomes the new
  base (`tests/test_counter_windows.py`).
- **The impossible is dropped on its own**: a voltage that doesn't fit drops
  the voltage, not the good speed read beside it. A watt from a counter
  that is negative, or above what the part can draw, doesn't enter the
  chart, the maximum or the average, and the report gives its numbers.
- **If the driver doesn't give a measurement, its place isn't filled with
  another figure**: neither a limit nor another part's. The measurement
  shows no datum and its note, and the report says what each call
  answered. Another figure the driver publishes beside it goes **under its
  own name**, never under the measurement's or in its charts. And **a datum
  only appears under its own name**: what comes from another source (the
  SPD's nominal voltage, the EDID's preferred resolution) says so in the
  field itself, and in `--json` goes in a field named for what it is.
- **A temperature's colour comes only from the limits the part declares**
  (`silux/thermal.py`): normal, amber from its `max` and red from its
  `crit`; without limits, no colour. The only exception is the Tjmax on
  AMD's sheet (Zen 2 onwards), which only warns, never red, and says where
  it comes from. Filler values (0, 0 K, 0xFFFF K) aren't limits.
- **Every temperature shown goes through `render`** (`temperature`,
  `temperature_whole`, `temperature_difference`, `temperature_unit`): never
  «°C» by hand (`tests/test_fahrenheit.py` goes through every page of every
  dump).
- **A single reading isn't the interval**: what the hardware gives as an
  instant (an AMD's usage, an Intel's clock) is read between samples and its
  average shown. And asleep isn't 0: it is «en reposo».
- **What is said of a part is checked on that part**, and a state that
  switches on also switches back.
- **A CPUID flag the BIOS removes doesn't say the part lacks it**: the
  maker's sheet decides. And a figure the kernel computes on the
  firmware's base isn't valid if that base isn't the factory's.
- **A fix is compared with the reference tool** (`df`, `sensors`…) on a
  real machine, not with the symptom going away.
- **On screen, plain language**: no paths, nodes or hwmon. Where it was
  looked for goes to the note's `detail`, which only the report writes.
- **Logic never decides on translated text.** It compares, groups and stores
  with codes, keys or raw values; translation comes last, when painting
  (`tests/test_language_independence.py`, `tests/test_interface_language.py`).
- **A number with its noun goes through `render.counted`**: with 1, the
  singular, in both languages (`tests/test_plurals.py`).
- **What runs as root writes no file**: what leaves something in place for
  good is copied by the user.
- **A chart draws one series.** Each point comes with its
  `Series(key, unit)` (`tests/test_chart_series.py`).
- **Test data for a binary format isn't built with what the decoder
  understands**: it is validated against real bytes or the specification,
  byte by byte.
- **A datum each maker keeps its own way is read by family**, and without a
  known family and with disagreeing halves there is no figure.
- **A register is decoded by the part's generation**, with the source in
  the commit; where sources disagree, no figure.
- **What two pages show is read once per snapshot** (`base.read_hwmon_once`).
- **A dump keeps what the source answered, never what Silux concluded**
  (`nvml_record.py`). And what comes out of a dump with a single reading is
  the dump's, not the part's: check its manifest before concluding.
- **What is mounted from a device-mapper (LUKS, LVM) belongs to the
  partition under it**, following `slaves`, and only for a one-device
  chain. And **what the kernel registers isn't what is there**, but
  something did answer: `i2c_register_spd` only creates an SPD device that
  answers a read. Before saying «no chip», read the kernel's source.

## How the code is laid out

```
silux/
├─ model.py        frozen dataclasses: Snapshot, CpuType, Sensor, Board…
├─ render.py       the ONLY place a value becomes text
├─ collector.py    runs the providers; their order matters and is commented
├─ failures.py     our own code's failures, with their trace, for the report
├─ cli.py          terminal dump, JSON, sensors and report
├─ report.py       the Markdown report for bug reports
├─ privacidad.py   what identifies someone: used by the report and screenshots
├─ desktop.py      the menu entry and its icons
├─ kernel.py       which datum comes from which kernel version (docs/kernel.md)
├─ settings.py     preferences in ~/.config/silux
├─ tracking.py     minimum, maximum and average per sensor
├─ lone_readings.py  a board chip's stray readings, out of the extremes and charts
├─ charts.py       chart history, outside the widgets
├─ throttling.py   since when something has been throttling, and why
├─ registro.py     records the session to a CSV
├─ i18n.py         the interface language; the original is Spanish
├─ volcado.py      dump this machine, anonymised (tools/volcar_equipo.py)
├─ annex.py        the report's annex: that dump as text, and back
├─ system_env.py   the environment of what Silux launches, without the AppImage's
├─ system_deps.py  what is used from the system, with its package per family
├─ rawcpuid.py     CPUID from Python, without root (mmap + ctypes)
├─ gpuapi.py       OpenGL, Vulkan, OpenCL and VA-API, in another process
├─ amdgpu.py, i915.py   each vendor's DRM ioctls
├─ nvml.py         NVIDIA's proprietary driver
├─ nvml_record.py  each NVML call, recorded in the dump and answered from it
├─ gpumetrics.py   AMD's firmware telemetry, by version
├─ edid.py         the monitor's plate, with CTA-861
├─ drmmode.py      each output's current mode, through DRM ioctls
├─ spd.py          the RAM's identification chip (DDR4 and DDR5)
├─ smart.py        disk diagnostics
├─ features.py     declarative table of CPUID flags
├─ pciids.py, usbids.py   PCI and USB device names
├─ cputest.py      the processor test: the render in another process, its
│                  conditions and its score against the reference
├─ cpu_ranking.py  the comparison table: other processors' standard tests
├─ membench.py, memtest.py   the memory measurement and the memory test
├─ disktest.py     the disk test, in another process
├─ childrun.py     run a test in a child process and read what it says
├─ heap.py         glibc malloc: free memory returned to the system
├─ saved.py        a test's history, which never loses what a newer version saved
├─ history.py      where this machine's tests and reports are kept
├─ updates.py      one of the two things that go to the network: the new
│                  version when opening (off in Ajustes) and, only if asked,
│                  the checked replacement of the AppImage
├─ report_upload.py  the other, only when «Enviar» is pressed: the
│                  anonymous report, to the author's server (server/, outside
│                  the package; see SECURITY.md)
├─ providers/      one source each; none knows about the others
├─ privileged/     the minimal root helper, its client, the installer and the
│                  loader of modules from a fixed allow list
├─ db/             generated and hand-kept tables, lang/ (es.json, en.json)
│                  and THIRD_PARTY_NOTICES.md
└─ ui/             theme, sampling thread, one page per section;
                   widgets.py holds what several pages use
```

Each module, commented: [docs/arquitectura.md](docs/arquitectura.md#el-reparto-comentado).

## State

The fourteen pages are done: **Inicio, CPU, Cachés, Placa base, Memoria,
Gráficos, Almacenamiento, Red, Dispositivos, Batería, Sistema, Rendimiento,
Sensores, Ajustes** (their Spanish names). Batería only appears on machines
that have one.

- The processor test is a render: 1000 is a Ryzen 7 5800X3D
  (`db/cpu_bench.json`), and «Comparación» comes from
  `db/cpu_ranking.json` with 5 processors or more
  ([docs/benchmark.md](docs/benchmark.md)).
- What has been validated against which part, and every dump in the suite:
  [docs/equipos-probados.md](docs/equipos-probados.md). What each dump
  shows, page by page, is in `tests/fixtures/screens/`: a change that alters
  it fails `test_screen_references` until redone with
  `tools/update_screen_references.py`, and the diff is reviewed in the
  commit.
- What is read in the window carries no firmware fillers, legal company
  names or chips with their address (`tests/test_nada_en_bruto.py`). A brand
  comes from `render.maker`; a chip, from `render.chip_name`.
- What is taken from another project (libcpuid's and CPU-X's tables,
  smartmontools' drive database, OpenOCD's JEP-106 list, Mesa's Intel PCI
  tables) carries its notice in `silux/db/THIRD_PARTY_NOTICES.md`, shipped
  in pip and in the AppImages (`tests/test_avisos_de_terceros.py`). A
  processor that isn't in the table says so; nothing is made up.
- What libcpuid doesn't have comes from live sources: Intel's
  `intel-family.h` from the latest stable kernel tag, AMD's official table
  from amd.com, and the missing node from Todd Allen's `cpuid` at a fixed
  version. The table is checked against 411 real processors
  (`tests/test_referencias_cpu.py`); what doesn't yet match libcpuid is in
  `tests/fixtures/referencias_cpu_pendientes.json`, which can only shrink.
  `.github/workflows/tabla-cpu.yml` regenerates it on the 1st of each month
  and opens a PR if it changes.

## Conventions

**Language.** The interface is in **neutral Spanish** (`video`, `archivo`,
`dispositivo`, `equipo`) and English; new code is in English. Language keys
are symbols (`cpu.card.clocks`) and `_()` falls back to Spanish and then to
the key. The interface is complete in both languages: 2672 keys, none
untranslated. Three rules that aren't visible until they fail:
- **No `_()` in a module constant**: it resolves at import, before the
  language is known.
- **`_` isn't used as a throwaway** (`for _ in …`): it hides the translation
  function.
- **Providers translate only what they make up**; the machine's data goes
  through as is. Only a literal or a variable from a table in the same file
  reaches `_()`.

**Code (since 20 November 2026).** Everything new in English and in PEP 8
style: `snake_case` for functions, methods, variables, parameters,
attributes, modules and tests; `CamelCase` only for classes; constants in
`UPPER_CASE`. Also inside a module that is still in Spanish, and never both
languages in one name. Comments and docstrings in natural English. A
comment stays only if it explains what the code doesn't say (the why, a
hardware or kernel trap, a non-obvious limit). A docstring says what it does
and what isn't obvious, short, with no history or specific machines.
«Before…», «we tried…» go in the commit message; a why that doesn't fit a
comment, in `docs/decisiones/`. ruff (rules F and import order, in
`pyproject.toml`) runs in the CI and with `pre-commit`.

What exists isn't renamed in passing: it moves to English by areas, each on
its branch, with tools that understand the code (LibCST or rope, not search
and replace), the fingerprint identical and the tests as the net.

**A child widget's signal isn't connected to a `lambda` that keeps the
window or the page.** The connection lives with the child and the `lambda`
retains its creator: no closed window was freed. Use a bound method of a
`QObject`, which Qt disconnects on destruction
(`tests/test_closed_windows_go.py`).

**Tests.**
- A check nobody has seen fail isn't a check: every new test or guard runs
  against the case it means to catch.
- A new datum isn't finished until a test sees it on screen, building the
  page for real.
- No test makes up by hand a state the real run doesn't produce: it would
  also be choosing which branch runs.
- A test that reads the runner's hardware doesn't require finding something
  specific: the CI doesn't have it.
- A test that goes through the dumps goes one per dump (`tests/per_dump.py`),
  and each dump's snapshot is shared in the process (`shared_snapshot`)
  unless the test patches something.
- The suite paints with DejaVu Sans at 9 pt, the CI's font (`tests/qt.py`).
  With pytest, each class starts without a theme and each test with that
  font (`tests/conftest.py`).
- **No visual change is taken as done without looking at the screenshot**,
  and the commit message only says what is seen in it.

**Before changing something, look at what else uses it.** No fix changes
what another machine shows without saying so (the diff of
`tests/fixtures/screens/` shows it), and if an old test has to be adjusted,
the commit says why the change is on purpose.

**Nobody is named without their permission.** Acknowledgements (Ajustes →
About, «Gracias» in the READMEs and «Con informes de…» under each version in
the CHANGELOG) come from `silux/db/thanks.json`, which only the author fills
with the names each person allows, each also in `tests/test_thanks.py`.

**What touches privileges is proposed before writing it**, with what was
measured.

**What depends on someone remembering to bump a number isn't a check.**
Compare the content.

**Rolling release: the version is the date,** `YYYY.M.D` without leading
zeros (`2026.11.28`), of the day it is published, set when publishing
together with the CHANGELOG entry. A same-day correction of a published
version takes a fourth number (`2026.12.8.1`) (`tests/test_rolling_release.py`).
It is published as a normal release (not a prerelease), with the version as
tag (no «v») and as title, and the tag on the publishing commit
(`tests/test_date_versions_on_old_updaters.py`). No channels.

**Commits.** Conventional Commits, in English and short: a clear title
line; a body only when the why needs saying.

```
type(area): short lowercase description, no final period

Optional body: the why, only when the title does not say it.
```

- Standard types: `fix`, `feat`, `test`, `docs`, `refactor`, `perf`,
  `build`, `ci`, `chore`.
- The area is the module or folder: `spd`, `providers/hwmon`, `ui/widgets`,
  `privileged`, `bench`, `report`, `cli`, `i18n`, `appimage`, `ci`, `tests`.
- When a commit is written with an AI assistant, it ends with that
  assistant's `Co-Authored-By` line.
- **One commit per logical change**: one cause, with its test in the same
  commit. What only moves code goes in its own.

### How public text is written

The README and `docs/` are read by someone arriving new.
- **The idea first, then the detail.** Each document opens with two or three
  lines saying what is in it; each section, with its conclusion.
- **Short sentences.** One idea per sentence; a paragraph, one idea, five
  lines at most.
- **Tables only to compare** parts, tools, versions or measurements.
- **No diary.** No «this morning», «before», «we tried», or a session's
  date. A date, a version or a machine only when they are the datum.
- **No internal codes or names.** Hardware is named by its model.
- **Plain language.** Paths, nodes and functions only in development docs.
- **Informal, close and clear** («tú» in Spanish), without solemn phrases or
  dashes.
- **Each thing in its place.** What is missing, a line in
  `docs/pendientes.md`; a validation figure, in its test's appendix of
  figures; a why with what was ruled out, in `docs/decisiones/`.
- **An indicative size**: a user document, about 150 lines; a development
  one, about 250.

The README and the user documents go in both languages, with the same
sections and links (`tests/test_readmes.py`): `README.md` (English) and
`README.es.md`, `docs/usage.md` and `docs/uso.md`, `docs/compatibility.md`
and `docs/compatibilidad.md`. If one changes, so does the other.

**Release notes and their CHANGELOG entry.** The CHANGELOG is in Spanish,
with «### 🚀 Destacado» (only for something big), «### ✨ Mejoras»,
«### 🐛 Arreglos» and, if any, «### ⚠️ Problemas conocidos». The release
notes carry both languages: «🚀 Highlights», «✨ Improved», «🐛 Fixed» and
«⚠️ Known issues» in English, and below, in
`<details><summary>Español</summary>`, the CHANGELOG entry.
- **For intermediate and advanced users. One short line per change**, to
  the point, saying what changes for the user. The part or case may be
  named if it helps; how it's done inside (functions, files) isn't, nor
  figures in the lines. Untested things say «experimental».
- All noticeable fixes and improvements, nothing internal. A bug in
  something new in that version isn't a fix: nobody saw it published.
- In English as English is written: "" quotes, «an NVIDIA».
- The download table has two rows: the normal AppImage and the compat one.
  The template is `.github/release-notes.md`.
- **When publishing, the English part also goes to `CHANGELOG.en.md`**,
  with the same title (`tests/test_whats_new.py`).

## What is left to fix

In [docs/pendientes.md](docs/pendientes.md): one list by area with what
was measured, the most serious first. What gets fixed is removed from there
in the same commit; what is found and not fixed is written down there.

## Where things are in docs/

- [docs/arquitectura.md](docs/arquitectura.md): how a datum travels, the
  commented layout, the rules with their why.
- [docs/convenciones.md](docs/convenciones.md): how to contribute, the why
  of each convention and everything about language.
- [docs/pendientes.md](docs/pendientes.md): what is missing, in detail.
- [docs/empaquetado.md](docs/empaquetado.md): the floor, the AppImage,
  PySide6's ceilings and the guards.
- [docs/privilegios.md](docs/privilegios.md): the helper, pkexec and polkit.
- [docs/uso.md](docs/uso.md) and [docs/usage.md](docs/usage.md): the
  terminal, the report, using it from code, permissions.
- [docs/compatibilidad.md](docs/compatibilidad.md) and
  [docs/compatibility.md](docs/compatibility.md): which AppImage, and the
  tested hardware.
- [docs/equipos-probados.md](docs/equipos-probados.md): what was tested
  against which part, and the dumps.
- [docs/hibridos.md](docs/hibridos.md): each hybrid family and what Silux
  shows of its cores.
- [docs/kernel.md](docs/kernel.md): since which kernel version each datum
  exists. The minimum is 5.15.
- [docs/nvml.md](docs/nvml.md): since which NVIDIA driver each NVML datum
  exists.
- [docs/rendimiento.md](docs/rendimiento.md): what Silux costs, how it is
  measured and its targets.
- [docs/benchmark.md](docs/benchmark.md), [docs/prueba-de-memoria.md](docs/prueba-de-memoria.md)
  and [docs/prueba-de-disco.md](docs/prueba-de-disco.md): the three tests,
  how they measure and their validation.
- [docs/motores-de-graficas.md](docs/motores-de-graficas.md): which engine
  of each GPU can be measured.
- [docs/comprobar.md](docs/comprobar.md): the equivalent command for each
  datum, to check it by hand.
- [docs/decisiones/](docs/decisiones/): the why of each decision that
  doesn't fit a comment.

In the root, in English: [ARCHITECTURE.md](ARCHITECTURE.md),
[CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
