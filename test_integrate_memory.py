import unittest

from integrate_memory import MARKER, MEMORY_PANEL, MEMORY_TAB, patch_index


FIXTURE = '''<!doctype html>
<html><body>
<section class="page" id="page-analysis">
<div class="analysis-tabs">
<button class="analysis-tab" type="button" data-analysis-tab="coverage" role="tab" aria-selected="false">Couverture croisée</button>
</div>
      <div data-analysis-panel="coverage" hidden>
        <div id="coverageGroups"></div>
      </div>
    </section>

    <section class="page" id="page-library"></section>
<script>
/* NEXUS V5.0 — moteur d'événements */
function renderAnalysis() {}
let analysisTab = 'overview';
    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();
</script></body></html>'''


class MemoryIntegrationTests(unittest.TestCase):
    def test_adds_memory_tab_panel_and_runtime(self):
        result = patch_index(FIXTURE)
        self.assertIn(MEMORY_TAB, result)
        self.assertIn('data-analysis-panel="memory"', result)
        self.assertIn(MEMORY_PANEL, result)
        self.assertIn(MARKER, result)
        self.assertIn("nexusV55RenderMemory", result)

    def test_is_idempotent(self):
        first = patch_index(FIXTURE)
        second = patch_index(first)
        self.assertEqual(first, second)
        self.assertEqual(second.count(MEMORY_TAB), 1)
        self.assertEqual(second.count(MARKER), 1)

    def test_replaces_existing_memory_runtime_without_duplicate_markup(self):
        first = patch_index(FIXTURE)
        altered = first.replace("NEXUS V5.5 : onglet", "NEXUS V5.5 : ancien onglet")
        updated = patch_index(altered)
        self.assertEqual(updated.count(MEMORY_TAB), 1)
        self.assertEqual(updated.count('data-analysis-panel="memory"'), 1)
        self.assertEqual(updated.count(MARKER), 1)

    def test_rejects_unexpected_source(self):
        with self.assertRaises(ValueError):
            patch_index("<html><body></body></html>")


if __name__ == "__main__":
    unittest.main()
