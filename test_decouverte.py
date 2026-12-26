"""Lance les tests JavaScript de decouverte.js avec la suite Python."""
import shutil
import subprocess
import unittest
from pathlib import Path


class DecouverteTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js absent")
    def test_javascript(self):
        root = Path(__file__).resolve().parent
        result = subprocess.run(["node", "--test", "test_decouverte.js"], cwd=root, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
