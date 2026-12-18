#!/usr/bin/env python3
"""Safely integrate the NEXUS V5 events view into the known V4.6 index.

The script is intentionally conservative: it verifies all expected V4.6
anchors before writing, performs one atomic update, and is idempotent.
"""
from __future__ import annotations

from pathlib import Path
import sys

INDEX_PATH = Path("index.html")
MARKER = "/* NEXUS V5.0 — moteur d'événements */"

INTEGRATION_JS = r'''  /* NEXUS V5.0 — moteur d'événements */
  let nexusV5EventsCache = null;
  let nexusV5EventsPromise = null;
  let nexusV5EventsLoadedAt = 0;
  let nexusV5EventsRetryAt = 0;
  let nexusV5EventsError = '';

  function renderCoverage() {
    const target = $('#coverageGroups');
    if (!target) return;

    const cacheIsFresh = nexusV5EventsCache && (Date.now() - nexusV5EventsLoadedAt < 90000);
    if (!cacheIsFresh && !nexusV5EventsPromise && Date.now() >= nexusV5EventsRetryAt) {
      nexusV5EventsPromise = fetch(`./events.json?t=${Date.now()}`, { cache: 'no-store' })
        .then(response => {
          if (!response.ok) throw new Error(`events.json · HTTP ${response.status}`);
          return response.json();
        })
        .then(data => {
          if (!data || !Array.isArray(data.events)) throw new Error('Format events.json invalide');
          nexusV5EventsCache = data;
          nexusV5EventsLoadedAt = Date.now();
          nexusV5EventsError = '';
        })
        .catch(error => {
          nexusV5EventsError = error?.message || 'Dossiers indisponibles';
          nexusV5EventsRetryAt = Date.now() + 60000;
          console.warn('NEXUS V5 : dossiers non disponibles', error);
          setTimeout(() => { nexusV5EventsRetryAt = 0; renderCoverage(); }, 60000);
        })
        .finally(() => {
          nexusV5EventsPromise = null;
          renderCoverage();
        });
    }

    if (!nexusV5EventsCache) {
      target.innerHTML = `<div class="surface empty">${nexusV5EventsError ? 'Les dossiers ne sont pas disponibles pour le moment. La nouvelle tentative sera automatique.' : 'Chargement des dossiers documentaires…'}</div>`;
      return;
    }

    const events = nexusV5EventsCache.events.slice(0, 12);
    const count = Number(nexusV5EventsCache.event_count ?? events.length);
    const articleCount = Number(nexusV5EventsCache.article_count ?? 0);
    const generated = nexusV5EventsCache.generated_at ? new Date(nexusV5EventsCache.generated_at) : null;
    const generatedLabel = generated && !Number.isNaN(generated.getTime())
      ? generated.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
      : 'date inconnue';

    if (!events.length) {
      target.innerHTML = `<div class="surface empty">Aucun rapprochement inter-médias suffisamment solide pour le moment.<p class="notice">${articleCount} articles examinés · moteur documentaire V5 · actualisation ${escapeHTML(generatedLabel)}</p></div>`;
      return;
    }

    const cards = events.map((item, index) => {
      const sources = Array.isArray(item.sources) ? item.sources : [];
      const members = Array.isArray(item.articles) ? item.articles : [];
      const keywords = Array.isArray(item.keywords) ? item.keywords.slice(0, 5) : [];
      const rows = members.slice(0, 5).map(member => {
        const link = String(member.link || '');
        const localArticle = link ? allArticles().find(article => article.id === link || article.link === link) : null;
        const title = escapeHTML(member.title || 'Article sans titre');
        const meta = escapeHTML([member.source || 'Média', member.date && validDate(member.date) ? formatDate(member.date) : ''].filter(Boolean).join(' · '));
        if (localArticle) {
          return `<button class="coverage-article" type="button" data-open="${escapeHTML(localArticle.id)}"><strong>${title}</strong><span>${meta}</span></button>`;
        }
        const safeLink = safeURL(link);
        if (safeLink) {
          return `<a class="coverage-article" href="${escapeHTML(safeLink)}" target="_blank" rel="noopener noreferrer"><strong>${title}</strong><span>${meta} · Lire à la source ↗</span></a>`;
        }
        return `<div class="coverage-article"><strong>${title}</strong><span>${meta}</span></div>`;
      }).join('');
      const sourceLabel = `${sources.length || Number(item.source_count || 0)} média${(sources.length || Number(item.source_count || 0)) > 1 ? 's' : ''}`;
      const articleLabel = `${members.length || Number(item.article_count || 0)} article${(members.length || Number(item.article_count || 0)) > 1 ? 's' : ''}`;
      return `<section class="coverage-group surface"><div class="coverage-heading"><strong>Dossier proposé ${index + 1}</strong><small>${escapeHTML(sourceLabel)} · ${escapeHTML(articleLabel)}</small></div><h3>${escapeHTML(item.title || 'Événement sans titre')}</h3>${keywords.length ? `<p class="notice">Repères : ${escapeHTML(keywords.join(' · '))}</p>` : ''}${rows || '<p class="notice">Aucun article détaillé dans ce dossier.</p>'}</section>`;
    }).join('');

    target.innerHTML = `<p class="notice">${count} dossiers proposés · ${articleCount} articles analysés · actualisation ${escapeHTML(generatedLabel)}. Les rapprochements sont des aides à la lecture, pas des faits vérifiés.</p>${cards}`;
  }

  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    navigator.serviceWorker.register('./sw.js', { scope: './' })
      .then(registration => console.info('NEXUS : cache hors ligne activé', registration.scope))
      .catch(error => console.warn('NEXUS : enregistrement du cache impossible', error));
  }
'''


def patch_index(source: str) -> str:
    if MARKER in source:
        return source
    if "V4.6" not in source or "NOIR ARCHITECTURAL" not in source:
        raise ValueError("Le fichier fourni ne correspond pas au V4.6 NOIR ARCHITECTURAL attendu.")
    if "function renderCoverage(){" not in source:
        raise ValueError("Ancre renderCoverage() introuvable : aucun changement effectué.")

    old_description = "const description=(contentTexts[0]||'').slice(0,10000);"
    new_description = (
        "const translatedDescription=htmlToText(item.description||item.summary||item.excerpt||'');"
        "const originalDescription=htmlToText(item.originalDescription||'');"
        "const description=(translatedDescription||contentTexts[0]||originalDescription).slice(0,10000);"
    )
    if old_description not in source:
        raise ValueError("Ancre de description V4.6 introuvable : aucun changement effectué.")

    old_return = "return{id:link,title,link,description,date:String(item.date"
    new_return = (
        "return{id:link,title,originalTitle:String(item.originalTitle||item.title||'').trim().slice(0,500),"
        "link,description,originalDescription:String(item.originalDescription||'').slice(0,10000),date:String(item.date"
    )
    if old_return not in source:
        raise ValueError("Ancre de normalisation V4.6 introuvable : aucun changement effectué.")

    bootstrap_anchor = "    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();"
    if source.count(bootstrap_anchor) != 1:
        raise ValueError("Ancre d'initialisation V4.6 introuvable ou ambiguë : aucun changement effectué.")

    patched = source.replace(old_description, new_description, 1)
    patched = patched.replace(old_return, new_return, 1)
    # Variables are declared before the first renderAll() call to avoid a
    # temporal-dead-zone error when renderCoverage() is invoked at startup.
    patched = patched.replace(bootstrap_anchor, INTEGRATION_JS + "\n" + bootstrap_anchor, 1)
    if MARKER not in patched or "navigator.serviceWorker.register('./sw.js'" not in patched:
        raise ValueError("Vérification après intégration échouée : fichier original conservé.")
    if patched.index(MARKER) > patched.index("    applySettings();renderProfiles();renderAll();"):
        raise ValueError("Le moteur V5 a été injecté après l'initialisation de l'interface.")
    if patched.count("function renderCoverage()") < 2:
        raise ValueError("La fonction de couverture V5 n'a pas été ajoutée correctement.")
    return patched


def main() -> int:
    if not INDEX_PATH.exists():
        print("ERREUR : index.html introuvable. Aucun fichier modifié.", file=sys.stderr)
        return 1
    original = INDEX_PATH.read_text(encoding="utf-8")
    try:
        updated = patch_index(original)
    except ValueError as error:
        print(f"ERREUR INTÉGRATION NEXUS : {error}", file=sys.stderr)
        return 1
    if updated == original:
        print("NEXUS V5 : index.html déjà intégré, aucune modification nécessaire.")
        return 0
    temp_path = INDEX_PATH.with_suffix(".html.tmp")
    temp_path.write_text(updated, encoding="utf-8")
    temp_path.replace(INDEX_PATH)
    print("NEXUS V5 : intégration réussie dans index.html (V4.6 conservé).")
    print("- Écran Analyses connecté à events.json.")
    print("- Ouverture des articles via le lecteur NEXUS.")
    print("- Description traduite prioritaire, texte original conservé.")
    print("- Service worker enregistré sur le chemin relatif du site.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
