"""Lo que solo lee pytest. La suite es de `unittest` y corre igual sin esto.

Marca los tests que comparan dos medidas de rendimiento. Con la suite
repartida entre todos los hilos del equipo, lo que miden es cuánto les dejan
los demás procesos: el del tamaño del bloque, que compara el ancho de banda
con 64 y con 192 MB, falló siete veces de ocho con dieciséis procesos (5,7
contra 11,2 GB/s). No es un test que falle a ratos: es un test que necesita
el equipo para él. Se pasan aparte, cuando lo demás ha terminado:

    pytest -n auto -m "not a_solas"
    pytest -m a_solas

Van aquí por nombre, y no con un decorador en cada uno, para que los
archivos de tests no tengan que importar pytest: en el Python del suelo se
ejecutan con `unittest` y sin él.

It also marks the width tests (`anchura`), which the CI runs with the normal
package only, and with `--parte N/M` keeps one part of the tests for one of
the CI's jobs (`tests/reparto.py`). `--save-durations FILE` writes what each
test took, which those parts are shared out by.

Also puts back, before every class and every test, the font, the theme and
the language a test starts with (`tests/qt.py`): with pytest the order can't hand one test
the font of another. Under `unittest` they're set once, when Qt starts.

And, when a run checked them, it ends naming the dumps whose NVML is the old
kind: today's NVML logic doesn't run on them (`tests/test_nvml_record.py`).
"""

import gc
import itertools

import pytest

A_SOLAS = (
    # Each cache level against the next: with eight processes beside it, L1
    # came out slower than L2.
    "tests/test_membench.py::TestLatencias::test_cada_nivel_tarda_mas_que_el_anterior",
)


def pytest_addoption(parser):
    parser.addoption("--parte", default=None, metavar="N/M",
                     help="only part N of M of the tests, as the CI's jobs share them out "
                          "(tests/reparto.py)")
    parser.addoption("--save-durations", default=None, metavar="FILE",
                     help="write what each test took, in seconds by node id, for the CI's "
                          "parts (tests/reparto.py)")


def pytest_configure(config):
    if config.getoption("parte"):
        config.pluginmanager.register(_Parts(), "silux-parts")
    path = config.getoption("save_durations")
    # In the process that gathers every worker's reports, not in each worker.
    if path and not hasattr(config, "workerinput"):
        config.pluginmanager.register(_Durations(path), "silux-durations")


class _Parts:
    """Keeps one part of the tests (`--parte`). Last, after `-m` has left out
    what this job doesn't run: the parts share out what runs, and the
    compat jobs leave the width tests out."""

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config, items):
        from tests import reparto

        kept = reparto.part_of([item.nodeid for item in items], config.getoption("parte"),
                               reparto.durations())
        config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in kept])
        items[:] = [i for i in items if i.nodeid in kept]


class _Durations:
    """What each test took, setup and teardown included, written at the end
    (`--save-durations`). Those under a tenth of a second are left out: the
    parts count them as `reparto.UNKNOWN_S`."""

    def __init__(self, path):
        self.path = path
        self.seconds: dict = {}

    def pytest_runtest_logreport(self, report):
        self.seconds[report.nodeid] = self.seconds.get(report.nodeid, 0.0) + report.duration

    def pytest_sessionfinish(self):
        import json

        table = {nodeid: round(s, 2) for nodeid, s in sorted(self.seconds.items()) if s >= 0.1}
        with open(self.path, "w", encoding="utf-8") as out:
            json.dump(table, out, indent=0, sort_keys=True)
            out.write("\n")


@pytest.fixture(autouse=True, scope="class")
def _default_theme_for_each_class():
    # Before the class's own setUpClass, which may apply another and keeps
    # it for all its tests.
    from silux import i18n
    from tests import qt

    qt.reset_theme()
    # And in Spanish, the original: a class that switched to English left
    # the next ones in another process reading English texts.
    if i18n.current() != "es":
        i18n.set_language("es")
    yield


_tests_done = itertools.count(1)


@pytest.fixture(autouse=True)
def _suite_font_for_each_test():
    from tests import qt

    qt.reset_font()
    # As the program does (`ui.collecting`): the collector passes here and
    # never in a thread a test starts, where a window an earlier test closed
    # and nobody deleted took the whole process down. A full pass now and
    # then: what a test leaves behind is whole windows.
    gc.disable()
    yield
    # After the test's own cleanups, which let its windows go.
    qt.flush_deletes()
    gc.collect(1 if next(_tests_done) % 20 else 2)


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """Marks the tests that measure and the width tests. First: `-m`, which
    leaves them out, reads these marks."""
    from tests import reparto

    vistos = set()
    for item in items:
        if item.nodeid in A_SOLAS:
            item.add_marker(pytest.mark.a_solas)
            vistos.add(item.nodeid)
        if reparto.is_width_test(item.nodeid):
            item.add_marker(pytest.mark.anchura)
    # Un test que cambia de nombre dejaría de pasar aparte sin que nadie lo
    # notara. Solo se exige con la suite entera: quien lanza un archivo
    # suelto no los ha recogido todos.
    recogidos = {item.nodeid.split("::")[0] for item in items}
    faltan = [n for n in A_SOLAS if n not in vistos and n.split("::")[0] in recogidos]
    if faltan and not config.getoption("keyword") and len(recogidos) > 1:
        raise pytest.UsageError(
            "tests/conftest.py nombra tests que ya no existen: " + ", ".join(faltan))


OLD_NVML_TEST = "test_nvml_record.py::TestTheOldDumps::test_the_old_dumps_are_these"


def pytest_terminal_summary(terminalreporter):
    # Only after the test that checks the list, which runs in whichever
    # worker: its report reaches this process either way.
    if not any(report.nodeid.endswith(OLD_NVML_TEST)
               for report in terminalreporter.stats.get("passed", [])):
        return
    from tests.test_nvml_record import old_nvml_dumps

    terminalreporter.write_line(
        "Dumps with the old NVML record (Silux's cards, not NVML's calls), until a new "
        "report redoes them: " + ", ".join(old_nvml_dumps()))
