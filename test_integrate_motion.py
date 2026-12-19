import unittest
from integrate_motion import (
    STYLE_START, STYLE_END, SCRIPT_START, SCRIPT_END, CSS, SCRIPT, patch_index,
)


FIXTURE = '''<!doctype html>
<html><head><title>NEXUS</title></head><body>
<section class="page active" id="page-home"></section>
<section class="page" id="page-analysis"></section>
<button data-page="analysis">Analyses</button>
</body></html>'''


class MotionIntegrationTests(unittest.TestCase):
    def test_adds_motion_layer_without_adding_layout_components(self):
        result = patch_index(FIXTURE)
        self.assertIn(STYLE_START, result)
        self.assertIn(STYLE_END, result)
        self.assertIn(SCRIPT_START, result)
        self.assertIn(SCRIPT_END, result)
        self.assertIn("nexus-motion-spotlight", result)
        self.assertIn("prefers-reduced-motion", result)
        self.assertEqual(result.count("<section"), FIXTURE.count("<section"))
        self.assertEqual(result.count("<button"), FIXTURE.count("<button"))

    def test_integration_is_idempotent(self):
        first = patch_index(FIXTURE)
        second = patch_index(first)
        self.assertEqual(first, second)
        self.assertEqual(second.count(STYLE_START), 1)
        self.assertEqual(second.count(SCRIPT_START), 1)

    def test_existing_motion_block_is_replaced_not_duplicated(self):
        first = patch_index(FIXTURE)
        changed = first.replace("Same NEXUS design and layout", "Old wording")
        updated = patch_index(changed)
        self.assertIn("Same NEXUS design and layout", updated)
        self.assertEqual(updated.count(STYLE_START), 1)
        self.assertEqual(updated.count(SCRIPT_START), 1)

    def test_interruptible_animation_and_motion_off_are_present(self):
        self.assertIn("getAnimations().forEach(animation => animation.cancel())", SCRIPT)
        self.assertIn("dataset.motion !== 'off'", SCRIPT)
        self.assertIn("data-motion=\"off\"", CSS)

    def test_unexpected_html_is_rejected(self):
        with self.assertRaises(ValueError):
            patch_index("<html><head></head><body></body></html>")


if __name__ == "__main__":
    unittest.main()
