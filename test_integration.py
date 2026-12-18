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

    def test_analysis_panels_are_rendered_lazily(self):
        self.assertIn("if (analysisTab === 'overview' && nexusV54OverviewBuiltFor !== articles)", INTEGRATION_JS)
        self.assertIn("else if (analysisTab === 'media' && nexusV54MediaBuiltFor !== articles)", INTEGRATION_JS)
        self.assertIn("else if (analysisTab === 'coverage')", INTEGRATION_JS)

    def test_render_all_skips_hidden_analysis_page(self):
        self.assertIn("if ($('#page-analysis').classList.contains('active')) renderAnalysis();", INTEGRATION_JS)
        self.assertIn("if ($('#page-news').classList.contains('active')) renderNews();", INTEGRATION_JS)
        self.assertIn("if ($('#page-studio').classList.contains('active')) renderPreferences();", INTEGRATION_JS)

    def test_navigation_renders_analysis_only_when_opened(self):
        self.assertIn("if (page === 'news') renderNews();", INTEGRATION_JS)
        self.assertIn("if (page === 'analysis') renderAnalysis();", INTEGRATION_JS)

    def test_article_lookup_is_built_once_instead_of_scanning_archive_per_link(self):
        self.assertIn("nexusV5ArticleLookup = new Map();", INTEGRATION_JS)
        self.assertIn("nexusV5ArticleLookup.get(link)", INTEGRATION_JS)
        self.assertNotIn("allArticles().find(article => article.id === link", INTEGRATION_JS)

    def test_offscreen_analysis_cards_use_content_visibility(self):
        self.assertIn("content-visibility:auto", INTEGRATION_JS)
        self.assertIn("contain-intrinsic-size:auto 230px", INTEGRATION_JS)

    def test_mobile_effects_are_reduced(self):
        self.assertIn("@media(max-width:600px)", INTEGRATION_JS)
        self.assertIn("backdrop-filter:none!important", INTEGRATION_JS)
        self.assertIn("animation:none!important", INTEGRATION_JS)

    def test_analysis_panels_are_cached_by_articles_reference(self):
        self.assertIn("nexusV54OverviewBuiltFor !== articles", INTEGRATION_JS)
        self.assertIn("nexusV54MediaBuiltFor !== articles", INTEGRATION_JS)
        self.assertIn("nexusV54CoverageEventsRef === nexusV5EventsCache", INTEGRATION_JS)

    def test_article_lookup_is_rebuilt_only_when_news_array_changes(self):
        self.assertIn("if (nexusV54ArticlesRef === articles) return;", INTEGRATION_JS)
        self.assertIn("nexusV54PrepareAnalysisData();", INTEGRATION_JS)

    def test_render_all_updates_only_the_visible_page(self):
        self.assertIn("if ($('#page-home').classList.contains('active')) renderHome();", INTEGRATION_JS)
        self.assertNotIn("function renderAll() {\n    renderHome();", INTEGRATION_JS)

    def test_home_is_refreshed_when_navigating_back_to_it(self):
        self.assertIn("if (page === 'home') renderHome();", INTEGRATION_JS)

    def test_cached_dossier_markup_is_reused(self):
        self.assertIn("target.innerHTML = nexusV54CoverageMarkup", INTEGRATION_JS)
        self.assertIn("nexusV54CoverageMarkup = markup", INTEGRATION_JS)

    def test_rejects_unexpected_file_without_mutating(self):
        with self.assertRaises(ValueError):
            patch_index("<html><script>nothing here</script></html>")


if __name__ == "__main__":
    unittest.main(verbosity=2)
