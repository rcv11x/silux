"""tools/medir_consumo.py measures a Silux that sees nothing of whoever runs it.

It isolated the settings (XDG_CONFIG_HOME) and not the data or the cache:
the measured window opened the runner's charts history (silux.db) and wrote
to it, and its cache too, so one machine's history changed what was
measured, and the measure changed the history.
"""

import json
import os
import subprocess
import unittest
from unittest import mock

from tools import medir_consumo


class TestIsolated(unittest.TestCase):

    def test_config_data_and_cache_in_its_own_folder(self):
        seen = {}

        def run(args, env=None, **kwargs):
            seen.update(env)
            return subprocess.CompletedProcess(args, 0, stdout=json.dumps([]), stderr="")

        with mock.patch.object(medir_consumo.subprocess, "run", run):
            medir_consumo.medir(False, ["Inicio"], 1.0)
        homes = [seen[k] for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME")]
        self.assertEqual(len(set(homes)), 3)
        common = os.path.commonpath(homes)
        self.assertTrue(os.path.basename(common).startswith("silux-consumo-"), common)
        for home in homes:
            self.assertNotEqual(home, os.environ.get("XDG_DATA_HOME"))


if __name__ == "__main__":
    unittest.main()
