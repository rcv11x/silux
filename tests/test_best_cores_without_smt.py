"""Without SMT, the best cores are named by their CPUs.

A Core Ultra 9 285K's star said «Core 28 and core 44»: the kernel's
`core_id`, which nothing else on the page shows. They are CPU 5 and CPU 7,
the ones its clocks call favoured. With SMT the sentence names cores and
then their threads, as before.
"""

import unittest

from silux import render
from tests import screens
from tests.test_equipos import EQUIPOS, shared_snapshot


class TestByTheirCpus(unittest.TestCase):

    def test_a_core_with_one_thread_is_its_cpu(self):
        logical = shared_snapshot(EQUIPOS / "core-ultra9-285k").cpu.logical
        self.assertEqual(render.best_cores(logical), "CPU 5 y CPU 7")
        self.assertEqual(render.starred_cpus(logical), "")

    def test_on_the_page(self):
        page = screens.section("core-ultra9-285k", "CPU")
        self.assertIn("★ CPU 5 y CPU 7: los mejores núcleos de este procesador.", page)
        self.assertNotIn("Núcleo 28", page)

    def test_with_smt_it_still_names_cores_and_threads(self):
        page = screens.section("ryzen7-9850x3d", "CPU")
        self.assertIn("★ Núcleo 4 y núcleo 5 (CPU 4, CPU 5, CPU 12 y CPU 13, que son sus hilos)",
                      page)


if __name__ == "__main__":
    unittest.main()
