import unittest
from prepare_v56 import (
    NEW_THRESHOLD, OLD_THRESHOLD, NEW_IMPORT, OLD_IMPORT, REGRESSION_NAME,
    INSERT_BEFORE, patch_engine, patch_tests,
)


class PrepareV56Tests(unittest.TestCase):
    def test_engine_threshold_is_changed_once(self):
        source = "DEFAULT_THRESHOLD = 0.34\n"
        patched = patch_engine(source)
        self.assertEqual(patched, "DEFAULT_THRESHOLD = 0.265\n")
        self.assertEqual(patch_engine(patched), patched)
        self.assertIn(NEW_THRESHOLD, patched)
        self.assertNotIn(OLD_THRESHOLD, patched)

    def test_regression_test_and_import_are_inserted_idempotently(self):
        source = OLD_IMPORT + "\n\n" + INSERT_BEFORE + "\n        pass\n"
        patched = patch_tests(source)
        self.assertIn("DEFAULT_THRESHOLD, analyze_payload", patched)
        self.assertIn(REGRESSION_NAME, patched)
        self.assertEqual(patch_tests(patched), patched)
        self.assertNotIn(OLD_IMPORT, patched)

    def test_unexpected_engine_source_is_rejected(self):
        with self.assertRaises(ValueError):
            patch_engine("DEFAULT_THRESHOLD = 0.36\n")

    def test_unexpected_test_source_is_rejected(self):
        with self.assertRaises(ValueError):
            patch_tests("class Tests: pass\n")


if __name__ == "__main__":
    unittest.main()
