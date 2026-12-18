import unittest

from integrate_v5 import MARKER, patch_index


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
  /* end of fixture */
  })();
  </script></body></html>"""


class IntegrationTests(unittest.TestCase):
    def test_patches_known_v46_anchors(self):
        patched = patch_index(V46_FIXTURE)
        self.assertIn(MARKER, patched)
        self.assertIn("navigator.serviceWorker.register('./sw.js'", patched)
        self.assertIn("originalDescription:String(item.originalDescription||'')", patched)
        self.assertIn("translatedDescription||contentTexts[0]||originalDescription", patched)

    def test_is_idempotent(self):
        once = patch_index(V46_FIXTURE)
        twice = patch_index(once)
        self.assertEqual(once, twice)

    def test_rejects_unexpected_file_without_mutating(self):
        with self.assertRaises(ValueError):
            patch_index("<html><script>nothing here</script></html>")


if __name__ == "__main__":
    unittest.main(verbosity=2)
