#!/usr/bin/env python3
"""Safely add the NEXUS V5.5 documentary-memory view to the V5 interface."""
from __future__ import annotations

from pathlib import Path
import sys

INDEX_PATH = Path("index.html")
MARKER = "/* NEXUS V5.5 — mémoire documentaire */"
BASE_MARKER = "/* NEXUS V5.0 — moteur d'événements */"
BOOTSTRAP_ANCHOR = "    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();"
TAB_ANCHOR = '<button class="analysis-tab" type="button" data-analysis-tab="coverage" role="tab" aria-selected="false">Couverture croisée</button>'
SECTION_ANCHOR = '      </div>\n    </section>\n\n    <section class="page" id="page-library"'

MEMORY_TAB = '<button class="analysis-tab" type="button" data-analysis-tab="memory" role="tab" aria-selected="false">Mémoire</button>'

MEMORY_PANEL = '''      <div data-analysis-panel="memory" hidden>
        <div class="section-head"><div><p class="eyebrow">MÉMOIRE DOCUMENTAIRE</p><h2>Les événements dans la durée</h2></div><span class="meta" id="memoryUpdated">—</span></div>
        <div class="analysis-grid v55-memory-stats">
          <div class="surface analysis-tile"><div class="eyebrow">EN SUIVI</div><div class="analysis-number" id="memoryActive">0</div><div class="analysis-label">Dossiers présents dans les flux</div></div>
          <div class="surface analysis-tile"><div class="eyebrow">EN VEILLE</div><div class="analysis-number" id="memoryDormant">0</div><div class="analysis-label">Dossiers conservés</div></div>
        </div>
        <p class="notice">NEXUS conserve les évolutions observées, les médias et les liens d’articles publics. Un rapprochement incertain crée un nouveau dossier plutôt que de fusionner deux sujets. La mémoire est conservée pendant 365 jours.</p>
        <div id="memoryEvents" class="v55-memory-list"><div class="surface empty">Chargement de la mémoire documentaire…</div></div>
      </div>'''

INTEGRATION_JS = r'''  /* NEXUS V5.5 — mémoire documentaire */
  const nexusV55MemoryStyle = document.createElement('style');
  nexusV55MemoryStyle.id = 'nexusV55MemoryStyles';
  nexusV55MemoryStyle.textContent = '.v55-memory-list{display:grid;gap:10px;margin-top:14px}.v55-memory-card{padding:14px;content-visibility:auto;contain-intrinsic-size:auto 220px}.v55-memory-top{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:8px}.v55-memory-status{padding:4px 7px;border:1px solid var(--line);border-radius:999px;color:var(--muted);font-size:calc(8px * var(--type-scale,1));font-weight:750}.v55-memory-title{margin:0 0 6px;font-size:calc(13px * var(--type-scale,1));line-height:1.4}.v55-memory-meta{margin:0;color:var(--muted);font-size:calc(9px * var(--type-scale,1));line-height:1.6}.v55-memory-sources{margin:7px 0;color:var(--muted);font-size:calc(9px * var(--type-scale,1))}.v55-memory-links{display:grid;gap:7px;margin-top:10px}.v55-memory-links a{font-size:calc(10px * var(--type-scale,1));line-height:1.45;overflow-wrap:anywhere}.v55-memory-history{margin-top:11px;border-top:1px solid var(--line);padding-top:9px}.v55-memory-history summary{cursor:pointer;color:var(--accent);font-size:calc(9px * var(--type-scale,1));font-weight:750}.v55-memory-history ol{display:grid;gap:8px;margin:10px 0 0;padding-left:17px}.v55-memory-history li{padding-left:2px;color:var(--muted);font-size:calc(9px * var(--type-scale,1));line-height:1.5}.v55-memory-empty{padding:20px;text-align:center;color:var(--muted);font-size:calc(10px * var(--type-scale,1))}.v55-memory-group{margin:18px 0 9px;color:var(--muted);font-size:calc(9px * var(--type-scale,1));font-weight:800;letter-spacing:.13em;text-transform:uppercase}.v55-memory-stats{margin-bottom:10px}';
  document.getElementById('nexusV55MemoryStyles')?.remove();
  document.head.appendChild(nexusV55MemoryStyle);

  let nexusV55HistoryCache = null;
  let nexusV55HistoryLoadedAt = 0;
  let nexusV55HistoryPromise = null;

  function nexusV55Escape(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  }

  function nexusV55Date(value) {
    const parsed = value ? new Date(value) : null;
    return parsed && !Number.isNaN(parsed.getTime())
      ? parsed.toLocaleString('fr-FR', {day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})
      : 'Date non précisée';
  }

  function nexusV55SafeLink(value) {
    try {
      const url = new URL(String(value || ''));
      return (url.protocol === 'https:' || url.protocol === 'http:') ? url.href : '';
    } catch (_) { return ''; }
  }

  function nexusV55MemoryCard(event) {
    const active = event.status === 'active';
    const snapshots = Array.isArray(event.snapshots) ? event.snapshots.slice(-8).reverse() : [];
    const articles = Array.isArray(event.articles) ? event.articles.slice(-4).reverse() : [];
    const links = articles.map(article => {
      const url = nexusV55SafeLink(article.link);
      if (!url) return '';
      const label = [article.title || 'Ouvrir la publication', article.source || 'Source'].filter(Boolean).join(' · ');
      return '<a href="' + nexusV55Escape(url) + '" target="_blank" rel="noopener noreferrer">' + nexusV55Escape(label) + ' ↗</a>';
    }).filter(Boolean).join('');
    const timeline = snapshots.map(item => {
      const additions = Number(item.new_article_count || 0);
      const sources = Array.isArray(item.new_sources) ? item.new_sources : [];
      const detail = additions ? additions + ' nouvel article' + (additions > 1 ? 's' : '') : 'Point de suivi';
      const sourceDetail = sources.length ? ' · nouveaux médias : ' + sources.map(nexusV55Escape).join(', ') : '';
      return '<li><strong>' + nexusV55Escape(nexusV55Date(item.observed_at)) + '</strong> — ' + nexusV55Escape(item.title || 'Mise à jour') + '<br>' + detail + sourceDetail + '</li>';
    }).join('');
    const sourceNames = Array.isArray(event.sources) ? event.sources.slice(0, 10).map(nexusV55Escape).join(' · ') : '';
    return '<article class="surface v55-memory-card">'
      + '<div class="v55-memory-top"><span class="tag">' + nexusV55Escape(event.category || 'Autres') + '</span><span class="v55-memory-status">' + (active ? 'EN SUIVI' : 'EN VEILLE') + '</span></div>'
      + '<h3 class="v55-memory-title">' + nexusV55Escape(event.title || 'Événement sans titre') + '</h3>'
      + '<p class="v55-memory-meta">Repéré le ' + nexusV55Escape(nexusV55Date(event.tracked_since || event.first_seen)) + ' · Dernier signal ' + nexusV55Escape(nexusV55Date(event.last_seen)) + '</p>'
      + '<p class="v55-memory-sources">' + Number(event.total_articles_seen || 0) + ' articles conservés · ' + Number(event.source_count || 0) + ' médias' + (sourceNames ? ' · ' + sourceNames : '') + '</p>'
      + (links ? '<div class="v55-memory-links">' + links + '</div>' : '')
      + (timeline ? '<details class="v55-memory-history"><summary>Voir les ' + snapshots.length + ' observations enregistrées</summary><ol>' + timeline + '</ol></details>' : '')
      + '</article>';
  }

  function nexusV55PaintMemory(data) {
    const target = document.getElementById('memoryEvents');
    if (!target) return;
    const records = Array.isArray(data.events) ? data.events : [];
    const active = records.filter(item => item.status === 'active');
    const dormant = records.filter(item => item.status !== 'active');
    const activeNode = document.getElementById('memoryActive');
    const dormantNode = document.getElementById('memoryDormant');
    const updatedNode = document.getElementById('memoryUpdated');
    if (activeNode) activeNode.textContent = String(data.active_count == null ? active.length : data.active_count);
    if (dormantNode) dormantNode.textContent = String(data.dormant_count == null ? dormant.length : data.dormant_count);
    if (updatedNode) updatedNode.textContent = 'Mis à jour · ' + nexusV55Date(data.updated_at);
    if (!records.length) {
      target.innerHTML = '<div class="surface v55-memory-empty">Aucun dossier historique disponible pour le moment. La mémoire se constitue à mesure que NEXUS observe des évolutions entre plusieurs médias.</div>';
      return;
    }
    let html = '';
    if (active.length) html += '<h3 class="v55-memory-group">Événements suivis</h3>' + active.slice(0, 12).map(nexusV55MemoryCard).join('');
    if (dormant.length) html += '<h3 class="v55-memory-group">Événements en veille</h3>' + dormant.slice(0, 12).map(nexusV55MemoryCard).join('');
    target.innerHTML = html || '<div class="surface v55-memory-empty">Aucun dossier à afficher.</div>';
  }

  function nexusV55RenderMemory() {
    const target = document.getElementById('memoryEvents');
    if (!target) return;
    if (nexusV55HistoryCache && Date.now() - nexusV55HistoryLoadedAt < 60000) {
      nexusV55PaintMemory(nexusV55HistoryCache);
      return;
    }
    if (nexusV55HistoryPromise) return;
    target.innerHTML = '<div class="surface empty">Lecture de la mémoire documentaire…</div>';
    nexusV55HistoryPromise = fetch('./event_history.json?t=' + Date.now(), {cache:'no-store'})
      .then(response => {
        if (!response.ok) throw new Error('Historique indisponible · HTTP ' + response.status);
        return response.json();
      })
      .then(data => {
        if (!data || !Array.isArray(data.events)) throw new Error('Format de mémoire invalide');
        nexusV55HistoryCache = data;
        nexusV55HistoryLoadedAt = Date.now();
        nexusV55PaintMemory(data);
      })
      .catch(error => {
        target.innerHTML = '<div class="surface v55-memory-empty">La mémoire documentaire sera disponible après la prochaine collecte complète. ' + nexusV55Escape(error && error.message ? error.message : '') + '</div>';
      })
      .finally(() => { nexusV55HistoryPromise = null; });
  }

  const nexusV55BaseRenderAnalysis = renderAnalysis;
  renderAnalysis = function() {
    nexusV55BaseRenderAnalysis();
    if (analysisTab === 'memory') nexusV55RenderMemory();
  };
'''


def patch_index(source: str) -> str:
    if BASE_MARKER not in source:
        raise ValueError("Le moteur documentaire V5 doit être présent avant l'ajout de la mémoire.")
    if "data-analysis-tab=\"coverage\"" not in source or "id=\"page-library\"" not in source:
        raise ValueError("Structure de la page Analyses inattendue : fichier inchangé.")

    patched = source
    if MEMORY_TAB not in patched:
        if patched.count(TAB_ANCHOR) != 1:
            raise ValueError("Ancre de l'onglet Couverture croisée introuvable ou ambiguë.")
        patched = patched.replace(TAB_ANCHOR, TAB_ANCHOR + "\n        " + MEMORY_TAB, 1)

    if 'data-analysis-panel="memory"' not in patched:
        if patched.count(SECTION_ANCHOR) != 1:
            raise ValueError("Ancre de fin de la page Analyses introuvable ou ambiguë.")
        replacement = "      </div>\n" + MEMORY_PANEL + "\n    </section>\n\n    <section class=\"page\" id=\"page-library\""
        patched = patched.replace(SECTION_ANCHOR, replacement, 1)

    if MARKER in patched:
        marker_position = patched.index(MARKER)
        start = patched.rfind("\n", 0, marker_position) + 1
        end = patched.find(BOOTSTRAP_ANCHOR, marker_position)
        if end < 0:
            raise ValueError("Initialisation après le bloc V5.5 introuvable.")
        patched = patched[:start] + INTEGRATION_JS + "\n" + patched[end:]
    else:
        if patched.count(BOOTSTRAP_ANCHOR) != 1:
            raise ValueError("Ancre d'initialisation introuvable ou ambiguë.")
        patched = patched.replace(BOOTSTRAP_ANCHOR, INTEGRATION_JS + "\n" + BOOTSTRAP_ANCHOR, 1)

    required = (MEMORY_TAB, 'data-analysis-panel="memory"', MARKER, "nexusV55RenderMemory", "renderAnalysis = function()")
    if any(item not in patched for item in required):
        raise ValueError("Vérification après intégration échouée : fichier original conservé.")
    if patched.index(MARKER) > patched.index(BOOTSTRAP_ANCHOR):
        raise ValueError("Le code mémoire doit être installé avant l'initialisation de l'interface.")
    return patched


def main() -> int:
    if not INDEX_PATH.exists():
        print("ERREUR : index.html introuvable. Aucun fichier modifié.", file=sys.stderr)
        return 1
    original = INDEX_PATH.read_text(encoding="utf-8")
    try:
        updated = patch_index(original)
    except ValueError as error:
        print(f"ERREUR INTÉGRATION MÉMOIRE : {error}", file=sys.stderr)
        return 1
    if updated == original:
        print("NEXUS V5.5 : mémoire documentaire déjà intégrée.")
        return 0
    temp_path = INDEX_PATH.with_suffix(".html.tmp")
    temp_path.write_text(updated, encoding="utf-8")
    temp_path.replace(INDEX_PATH)
    print("NEXUS V5.5 : onglet Mémoire documentaire intégré.")
    print("- Identifiants stables pour suivre un même dossier.")
    print("- Historique des nouvelles publications et des nouveaux médias.")
    print("- Dossiers en veille conservés pendant 365 jours.")
    print("- Rendu chargé uniquement à l'ouverture de l'onglet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
