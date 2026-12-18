import unittest

from integrate_v5 import MARKER, INTEGRATION_JS, patch_index


V46_FIXTURE = """<!doctype html>
<html><head><title>NEXUS — Journal d’information · V4.6</title></head>
<body><div>NOIR ARCHITECTURAL</div><script>
(()=>{
  const normalizeArticle=item=>{
    const contentTexts=[];
    const description=(contentTexts[0]||'').slice(0,10000);
    return{id:link,title,link,description,date:String(item.date||''),source:'x'};
  };
  function renderCoverage(){return null}
  function renderAnalysis(){renderCoverage()}
    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();
  })();
  </script></body></html>"""


class IntegrationTests(unittest.TestCase):
    def test_patches_known_v46_anchors(self):
        patched = patch_index(V46_FIXTURE)
        self.assertIn(MARKER, patched)
        self.assertIn("navigator.serviceWorker.register('./sw.js'", patched)
        self.assertIn("originalDescription:String(item.originalDescription||'')", patched)
        self.assertIn("translatedDescription||contentTexts[0]||originalDescription", patched)
        self.assertIn("Chronologie des publications", patched)
        self.assertIn("Comparer les couvertures", patched)

    def test_is_idempotent(self):
        once = patch_index(V46_FIXTURE)
        twice = patch_index(once)
        self.assertEqual(once, twice)

    def test_upgrades_an_existing_v5_block_without_duplicating_it(self):
        old_block = "/* NEXUS V5.0 — moteur d'événements */\n  function renderCoverage(){ return 'ancienne version'; }\n"
        legacy = V46_FIXTURE.replace(
            "    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();",
            old_block + "    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();"
        )
        upgraded = patch_index(legacy)
        self.assertIn("Comparer les couvertures", upgraded)
        self.assertIn("Chronologie des publications", upgraded)
        self.assertEqual(upgraded.count(MARKER), 1)
        self.assertNotIn("ancienne version", upgraded)

    def test_new_ui_includes_safe_source_based_comparison(self):
        self.assertIn("member.description || member.originalDescription", INTEGRATION_JS)
        self.assertIn("ne prouve pas une contradiction", INTEGRATION_JS)
        self.assertIn("pas une probabilité", INTEGRATION_JS)

    def test_rejects_unexpected_file_without_mutating(self):
        with self.assertRaises(ValueError):
            patch_index("<html><script>nothing here</script></html>")


if __name__ == "__main__":
    unittest.main(verbosity=2)
