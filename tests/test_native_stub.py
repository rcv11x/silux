"""silux_bench.pyi says what the native module gives.

The stub had fallen behind: no cpu_info nor render_run, no DiskFile.extents,
no margin, nor the module's constants, and nothing checked it. Here every
name the module exports, and every DiskFile method, is in the stub; a lap's
keys are checked against its TypedDict in test_disk_native.
"""

import ast
import pathlib
import types
import unittest

try:
    import silux_bench
except ImportError:
    silux_bench = None

STUB = pathlib.Path(__file__).parent.parent / "native" / "silux_bench" / "silux_bench.pyi"


def stub_names(body) -> set[str]:
    """The names a stub's statements define: functions, classes, constants."""
    names = set()
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def stub_class(name: str) -> ast.ClassDef:
    tree = ast.parse(STUB.read_text(encoding="utf-8"))
    return next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)


def typed_dict_keys(name: str) -> set[str]:
    """A TypedDict's keys as the stub declares them."""
    return {node.target.id for node in stub_class(name).body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)}


@unittest.skipIf(silux_bench is None, "silux_bench isn't built")
class TestTheStub(unittest.TestCase):

    def test_every_exported_name(self):
        declared = stub_names(ast.parse(STUB.read_text(encoding="utf-8")).body)
        # Not the compiled submodule maturin's package holds: its names are
        # the package's.
        exported = {name for name in dir(silux_bench) if not name.startswith("_")
                    and not isinstance(getattr(silux_bench, name), types.ModuleType)}
        self.assertEqual(exported - declared, set())

    def test_every_method_of_the_disk_file(self):
        declared = stub_names(stub_class("DiskFile").body)
        exported = {name for name in dir(silux_bench.DiskFile) if not name.startswith("_")}
        self.assertEqual(exported - declared, set())


@unittest.skipIf(silux_bench is None, "silux_bench isn't built")
class TestWhatEachCallGives(unittest.TestCase):
    """Each call's keys, the stub's: a point of the latency curve had three
    the stub didn't list (retaken, disturbed, interrupts_watched). Each
    measured as little as it can."""

    def test_the_latency_curve_and_its_points(self):
        curve = silux_bench.latency_curve([16 * 1024], huge_pages=False, repetitions=1)
        self.assertEqual(set(curve), typed_dict_keys("Curve"))
        for point in curve["points"]:
            self.assertEqual(set(point), typed_dict_keys("Point"))

    def test_the_bandwidth(self):
        cpu = silux_bench.allowed_cpus()[0]
        measured = silux_bench.memory_bandwidth("read", bytes=64 * 1024, cpus=[cpu],
                                                repetitions=1)
        self.assertEqual(set(measured), typed_dict_keys("Bandwidth"))

    def test_what_the_processor_test_can_run(self):
        self.assertEqual(set(silux_bench.cpu_info()), typed_dict_keys("CpuInfo"))

    def test_the_processor_test_and_its_threads(self):
        cpu = silux_bench.allowed_cpus()[0]
        render = silux_bench.render_run(seconds=0.05, cpus=[cpu], warmup=0.0)
        self.assertEqual(set(render), typed_dict_keys("Render"))
        for thread in render["threads"]:
            self.assertEqual(set(thread), typed_dict_keys("Thread"))


if __name__ == "__main__":
    unittest.main()
