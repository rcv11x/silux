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


if __name__ == "__main__":
    unittest.main()
