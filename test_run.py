import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(ROOT, "run.py")
TABLE = os.path.join(ROOT, "examples", "table.py")


class RunTest(unittest.TestCase):
    def test_table_renders_three_views(self):
        out = tempfile.mkdtemp(prefix="cadfast_table_")
        t0 = time.time()
        p = subprocess.run([sys.executable, "-I", RUN, TABLE, "--out", out],
                           capture_output=True, text=True, timeout=600)
        wall = time.time() - t0
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        for i in range(3):
            f = os.path.join(out, "view_%d.png" % i)
            self.assertTrue(os.path.exists(f), f)
            self.assertGreater(os.path.getsize(f), 5 * 1024, f)
        with open(os.path.join(out, "stats.json")) as f:
            stats = json.load(f)
        self.assertGreater(stats["verts"], 0)
        print("table run wall=%.2fs build=%ss render=%ss" % (
            wall, stats["seconds_build"], stats["seconds_render"]), flush=True)

    def test_broken_script_reports_error(self):
        d = tempfile.mkdtemp(prefix="cadfast_bad_")
        bad = os.path.join(d, "bad.py")
        with open(bad, "w") as f:
            f.write("import bpy\nundefined_name_xyz\n")
        out = os.path.join(d, "out")
        p = subprocess.run([sys.executable, "-I", RUN, bad, "--out", out, "--res", "64", "--samples", "1"],
                           capture_output=True, text=True, timeout=600)
        self.assertNotEqual(p.returncode, 0)
        with open(os.path.join(out, "error.txt")) as f:
            self.assertIn("NameError", f.read())


if __name__ == "__main__":
    unittest.main()
