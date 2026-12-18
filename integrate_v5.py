#!/usr/bin/env python3
"""Safely integrate the NEXUS V5.3 mobile performance update for the V4.6 interface.

This updater can both install the first V5 block and replace an older V5 block.
It only presents data found in events.json; it does not invent summaries or
claim that lexical similarity is a probability or a fact check.
"""
from __future__ import annotations

from pathlib import Path
import sys

INDEX_PATH = Path("index.html")
MARKER = "/* NEXUS V5.0 — moteur d'événements */"
BOOTSTRAP_ANCHOR = "    applySettings();renderProfiles();renderAll();setStatus(articles.length?'Mode hors ligne':'Connexion');refreshNews();"

INTEGRATION_JS = r'''  /* NEXUS V5.0 — moteur d'événements */
  const nexusV5Style = document.createElement('style');
  nexusV5Style.id = 'nexusV5ComparisonStyles';
  nexusV5Style.textContent = `
    .v5-dossier-top{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:9px}
    .v5-signal{display:inline-flex;align-items:center;gap:6px;padding:5px 8px;border:1px solid var(--line);border-radius:999px;color:var(--muted);font-size:calc(8px * var(--type-scale,1));font-weight:750;letter-spacing:.04em}
    .v5-signal-dot{width:6px;height:6px;border-radius:50%;background:var(--accent);flex:none}
    .v5-dossier-title{margin:0 0 9px;font-size:calc(15px * var(--type-scale,1));line-height:1.35;letter-spacing:-.025em}
    .v5-shared{margin:8px 0 12px;color:var(--muted);font-size:calc(9px * var(--type-scale,1));line-height:1.6}
    .v5-detail{margin-top:9px;border-top:1px solid var(--line);padding-top:9px}
    .v5-detail summary{cursor:pointer;list-style:none;color:var(--accent);font-size:calc(10px * var(--type-scale,1));font-weight:760}
    .v5-detail summary::-webkit-details-marker{display:none}
    .v5-detail summary:after{content:'＋';float:right}
    .v5-detail[open] summary:after{content:'−'}
    .v5-timeline{position:relative;display:grid;gap:0;margin:12px 0 4px;padding:0 0 0 14px;list-style:none;border-left:1px solid var(--line)}
    .v5-timeline li{position:relative;padding:0 0 13px 10px;min-width:0}
    .v5-timeline li:before{content:'';position:absolute;left:-18px;top:5px;width:7px;height:7px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px var(--surface)}
    .v5-time{display:block;margin-bottom:3px;color:var(--muted);font-size:calc(8px * var(--type-scale,1));font-variant-numeric:tabular-nums}
    .v5-timeline-title{display:block;width:100%;padding:0;border:0;background:transparent;color:var(--text);text-align:left;font-size:calc(10px * var(--type-scale,1));font-weight:700;line-height:1.45;cursor:pointer}
    .v5-source-card{padding:10px 0;border-top:1px solid var(--line)}
    .v5-source-name{display:block;margin-bottom:4px;color:var(--accent);font-size:calc(9px * var(--type-scale,1));font-weight:800;letter-spacing:.04em}
    .v5-source-title{display:block;width:100%;padding:0;border:0;background:transparent;color:var(--text);text-align:left;font-size:calc(10px * var(--type-scale,1));font-weight:700;line-height:1.45;cursor:pointer}
    .v5-source-excerpt{margin:6px 0 0;color:var(--muted);font-size:calc(9px * var(--type-scale,1));line-height:1.6;overflow-wrap:anywhere}
    .v5-caveat{margin:10px 0 0;padding-top:8px;border-top:1px solid var(--line);color:var(--muted);font-size:calc(8px * var(--type-scale,1));line-height:1.55}
    .coverage-group,.media-card{content-visibility:auto;contain-intrinsic-size:auto 230px}
    @media(max-width:600px){.topbar,.audio-dock{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}.page.active{animation:none!important}:root[data-cards=\"glass\"] .surface{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}}
  `;
  document.getElementById('nexusV5ComparisonStyles')?.remove();
  document.head.appendChild(nexusV5Style);

  let nexusV5EventsCache = null;
  let nexusV5EventsPromise = null;
  let nexusV5EventsLoadedAt = 0;
  let nexusV5EventsRetryAt = 0;
  let nexusV5EventsError = '';
  let nexusV5ArticleLookup = new Map();

  // V5.4: keep expensive analysis output stable until a new news.json array arrives.
  let nexusV54ArticlesRef = null;
  let nexusV54AnalysisSources = [];
  let nexusV54OverviewBuiltFor = null;
  let nexusV54MediaBuiltFor = null;
  let nexusV54CoverageArticlesRef = null;
  let nexusV54CoverageEventsRef = null;
  let nexusV54CoverageMarkup = '';

  function nexusV54PrepareAnalysisData() {
    if (nexusV54ArticlesRef === articles) return;
    nexusV54ArticlesRef = articles;
    nexusV54OverviewBuiltFor = null;
    nexusV54MediaBuiltFor = null;
    nexusV54CoverageArticlesRef = null;
    nexusV54CoverageEventsRef = null;
    nexusV54CoverageMarkup = '';
    nexusV5ArticleLookup = new Map();
    const sources = new Set();
    articles.forEach(article => {
      if (article.id) nexusV5ArticleLookup.set(article.id, article);
      if (article.link) nexusV5ArticleLookup.set(article.link, article);
      if (article.source) sources.add(article.source);
    });
    nexusV54AnalysisSources = [...sources].sort((a,b) => a.localeCompare(b,'fr'));
  }

  const nexusV5StopWords = new Set((
    'a an and are as at be been being but by can could did do does for from had has have he her hers him his how i if in into is it its may might more most must my no not of on or our out over she should so than that the their theirs them then there these they this those through to too under up us was we were what when where which who will with would you your '
    + 'le la les l de du des un une et en à au aux pour par sur dans avec sans que qui quoi dont ce cette ces son sa ses leur leurs est sont être avoir a ont été se il elle ils elles nous vous on plus moins comme après avant selon alors mais ou où fait faire tout tous toute toutes pas depuis entre vers aussi bien encore très chaque plusieurs celui celle ceux celles donc car ni si ne je tu mon ma mes tes ton ta notre votre eux lui y'
  ).split(/\s+/));

  function nexusV5Tokens(value) {
    return [...new Set(String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .toLocaleLowerCase('fr').replace(/[^a-z0-9]+/g, ' ').trim().split(/\s+/)
      .filter(word => word.length > 3 && !nexusV5StopWords.has(word)))];
  }

  function nexusV5Jaccard(left, right) {
    const a = new Set(left), b = new Set(right);
    if (!a.size || !b.size) return 0;
    let common = 0;
    a.forEach(word => { if (b.has(word)) common++; });
    return common / (a.size + b.size - common);
  }

  function nexusV5Date(value) {
    const date = value ? new Date(value) : null;
    return date && !Number.isNaN(date.getTime()) ? date : null;
  }

  function nexusV5DateLabel(value) {
    const date = nexusV5Date(value);
    return date ? date.toLocaleString('fr-FR', { day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit' }) : 'Date non précisée';
  }

  function nexusV5CommonTerms(members) {
    const frequency = new Map();
    members.forEach(member => {
      const terms = new Set(nexusV5Tokens([member.title, member.description, member.originalDescription].join(' ')));
      terms.forEach(term => frequency.set(term, (frequency.get(term) || 0) + 1));
    });
    return [...frequency.entries()].filter(([, count]) => count >= 2)
      .sort((a,b) => b[1]-a[1] || b[0].length-a[0].length).slice(0,6).map(([term]) => term);
  }

  function nexusV5LexicalIndex(members) {
    const tokens = members.map(member => ({
      title: nexusV5Tokens(member.title),
      body: nexusV5Tokens([member.description, member.originalDescription].join(' '))
    }));
    const scores = [];
    for (let i=0; i<tokens.length; i++) {
      for (let j=i+1; j<tokens.length; j++) {
        const titleScore = nexusV5Jaccard(tokens[i].title, tokens[j].title);
        const bodyScore = nexusV5Jaccard(tokens[i].body, tokens[j].body);
        scores.push((titleScore * .65) + (bodyScore * .35));
      }
    }
    return scores.length ? Math.round(scores.reduce((sum,value)=>sum+value,0)/scores.length*100) : 0;
  }

  function nexusV5OpenControl(member, label, className) {
    const link = String(member.link || '');
    const localArticle = link ? nexusV5ArticleLookup.get(link) || null : null;
    const title = escapeHTML(label || member.title || 'Article sans titre');
    if (localArticle) return `<button class="${className}" type="button" data-open="${escapeHTML(localArticle.id)}">${title}</button>`;
    const safeLink = safeURL(link);
    if (safeLink) return `<a class="${className}" href="${escapeHTML(safeLink)}" target="_blank" rel="noopener noreferrer">${title} ↗</a>`;
    return `<span class="${className}">${title}</span>`;
  }

  function renderCoverage() {
    const target = $('#coverageGroups');
    if (!target) return;

    nexusV54PrepareAnalysisData();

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

    // Reuse the already-rendered dossiers when the articles and events payloads are unchanged.
    if (nexusV54CoverageArticlesRef === articles &&
        nexusV54CoverageEventsRef === nexusV5EventsCache && nexusV54CoverageMarkup) {
      if (target.innerHTML !== nexusV54CoverageMarkup) target.innerHTML = nexusV54CoverageMarkup;
      return;
    }

    const events = nexusV5EventsCache.events.slice(0, 12);
    const count = Number(nexusV5EventsCache.event_count ?? events.length);
    const articleCount = Number(nexusV5EventsCache.article_count ?? 0);
    const generated = nexusV5Date(nexusV5EventsCache.generated_at);
    const generatedLabel = generated ? generated.toLocaleString('fr-FR', { dateStyle:'short', timeStyle:'short' }) : 'date inconnue';

    if (!events.length) {
      const markup = `<div class="surface empty">Aucun rapprochement inter-médias suffisamment solide pour le moment.<p class="notice">${articleCount} articles examinés · moteur documentaire V5 · actualisation ${escapeHTML(generatedLabel)}</p></div>`;
      target.innerHTML = markup;
      nexusV54CoverageArticlesRef = articles;
      nexusV54CoverageEventsRef = nexusV5EventsCache;
      nexusV54CoverageMarkup = markup;
      return;
    }

    const cards = events.map((item, index) => {
      const members = (Array.isArray(item.articles) ? item.articles : []).slice()
        .sort((a,b) => (nexusV5Date(b.date)?.getTime() || 0) - (nexusV5Date(a.date)?.getTime() || 0));
      const sources = [...new Set(members.map(member => member.source).filter(Boolean))];
      const keywords = Array.isArray(item.keywords) ? item.keywords.slice(0,5) : [];
      const sharedTerms = nexusV5CommonTerms(members);
      const lexicalIndex = nexusV5LexicalIndex(members);
      const signalLabel = lexicalIndex >= 38 ? 'Signal textuel marqué' : lexicalIndex >= 20 ? 'Signal textuel modéré' : 'À vérifier';
      const dates = members.map(member => nexusV5Date(member.date)).filter(Boolean);
      const firstDate = dates.length ? Math.min(...dates.map(date => date.getTime())) : NaN;
      const lastDate = dates.length ? Math.max(...dates.map(date => date.getTime())) : NaN;
      const periodLabel = Number.isFinite(firstDate) && Number.isFinite(lastDate)
        ? `${new Date(firstDate).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'})} – ${new Date(lastDate).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'})}`
        : 'Période non disponible';

      const timeline = members.slice().sort((a,b)=>(nexusV5Date(a.date)?.getTime()||0)-(nexusV5Date(b.date)?.getTime()||0))
        .map(member => `<li><time class="v5-time">${escapeHTML(nexusV5DateLabel(member.date))} · ${escapeHTML(member.source || 'Média inconnu')}</time>${nexusV5OpenControl(member, member.title, 'v5-timeline-title')}</li>`).join('');

      const comparisons = members.map(member => {
        const excerpt = String(member.description || member.originalDescription || '').trim();
        const clipped = excerpt.length > 420 ? `${excerpt.slice(0,417).trim()}…` : excerpt;
        return `<article class="v5-source-card"><span class="v5-source-name">${escapeHTML(member.source || 'Média inconnu')} · ${escapeHTML(nexusV5DateLabel(member.date))}</span>${nexusV5OpenControl(member, member.title, 'v5-source-title')}${clipped ? `<p class="v5-source-excerpt">${escapeHTML(clipped)}</p>` : '<p class="v5-source-excerpt">Aucun résumé transmis par ce média dans le flux.</p>'}</article>`;
      }).join('');

      const termLine = sharedTerms.length ? sharedTerms.join(' · ') : keywords.join(' · ');
      const timelineDetails = timeline
        ? `<details class="v5-detail"><summary>Chronologie des publications (${members.length})</summary><ol class="v5-timeline">${timeline}</ol><p class="v5-caveat">Ordre établi à partir des dates transmises par les flux RSS.</p></details>` : '';
      const comparisonDetails = comparisons
        ? `<details class="v5-detail"><summary>Comparer les couvertures (${sources.length} médias)</summary><p class="v5-caveat">Titres et extraits ci-dessous : contenus transmis par chaque média, conservés dans le flux NEXUS.</p>${comparisons}<p class="v5-caveat">Une différence de formulation ou de résumé ne prouve pas une contradiction. NEXUS ne vérifie pas ici les faits dans les articles complets.</p></details>` : '';

      return `<section class="coverage-group surface">
        <div class="v5-dossier-top"><div class="coverage-heading" style="margin:0"><strong>Dossier proposé ${index + 1}</strong><small>${sources.length} média${sources.length===1?'':'s'} · ${members.length} article${members.length===1?'':'s'}</small></div><span class="v5-signal"><i class="v5-signal-dot"></i>${escapeHTML(signalLabel)} · ${lexicalIndex}/100</span></div>
        <h3 class="v5-dossier-title">${escapeHTML(item.title || 'Événement sans titre')}</h3>
        <p class="v5-shared">${termLine ? `Repères récurrents : ${escapeHTML(termLine)}` : 'Aucun terme suffisamment récurrent dans les résumés disponibles.'}<br><span>${escapeHTML(periodLabel)} · Indice lexical indicatif, pas une probabilité.</span></p>
        ${timelineDetails}${comparisonDetails}
      </section>`;
    }).join('');

    const markup = `<p class="notice">${count} dossiers proposés · ${articleCount} articles analysés · actualisation ${escapeHTML(generatedLabel)}. Les rapprochements sont des aides à la lecture, pas des faits vérifiés.</p>${cards}`;
    target.innerHTML = markup;
    nexusV54CoverageArticlesRef = articles;
    nexusV54CoverageEventsRef = nexusV5EventsCache;
    nexusV54CoverageMarkup = markup;
  }

  // NEXUS V5.4 — no hidden-page rendering and memoized analysis panels.
  function renderAnalysis() {
    nexusV54PrepareAnalysisData();
    $('#analysisArticles').textContent = articles.length;
    $('#analysisSources').textContent = nexusV54AnalysisSources.length;

    if (analysisTab === 'overview' && nexusV54OverviewBuiltFor !== articles) {
      const counts = new Map();
      articles.forEach(article => {
        const key = article.category || 'Autres';
        counts.set(key, (counts.get(key) || 0) + 1);
      });
      const sorted = [...counts.entries()].sort((a,b) => b[1] - a[1]);
      $('#categoryStats').innerHTML = sorted.length
        ? sorted.map(([name,count]) => `<div class="topic-row"><span>${escapeHTML(name)}</span><span class="topic-count">${count} publication${count===1?'':'s'}</span></div>`).join('')
        : '<div class="empty">Aucune donnée à analyser.</div>';
      $('#sourceList').innerHTML = nexusV54AnalysisSources.length
        ? nexusV54AnalysisSources.map(source => `<button class="source-pill" type="button" data-open-source="${escapeHTML(source)}">${escapeHTML(source)}</button>`).join('')
        : '<span class="notice">Aucune source disponible.</span>';
      renderWeeklyTrend();
      nexusV54OverviewBuiltFor = articles;
    } else if (analysisTab === 'media' && nexusV54MediaBuiltFor !== articles) {
      renderMediaDirectory();
      nexusV54MediaBuiltFor = articles;
    } else if (analysisTab === 'coverage') {
      renderCoverage();
    }

    $$('[data-analysis-tab]').forEach(button => {
      const active = button.dataset.analysisTab === analysisTab;
      button.classList.toggle('active', active);
      button.setAttribute('aria-selected', String(active));
    });
    $$('[data-analysis-panel]').forEach(panel => {
      panel.hidden = panel.dataset.analysisPanel !== analysisTab;
    });
  }

  function renderAll() {
    // Update only the visible page. The home briefing is intentionally not rebuilt behind other tabs.
    if ($('#page-home').classList.contains('active')) renderHome();
    if ($('#page-news').classList.contains('active')) renderNews();
    if ($('#page-studio').classList.contains('active')) renderPreferences();
    if ($('#page-library').classList.contains('active')) renderLibrary();
    if ($('#page-analysis').classList.contains('active')) renderAnalysis();
  }

  function navigate(page) {
    if (!['home','news','analysis','library','studio'].includes(page)) page = 'home';
    $$('.page').forEach(section => section.classList.toggle('active', section.id === `page-${page}`));
    $$('.nav-button').forEach(button => {
      const active = button.dataset.page === page;
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current','page');
      else button.removeAttribute('aria-current');
    });
    if (page === 'home') renderHome();
    if (page === 'news') renderNews();
    if (page === 'analysis') renderAnalysis();
    if (page === 'library') renderLibrary();
    if (page === 'studio') renderPreferences();
    window.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  }

  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    navigator.serviceWorker.register('./sw.js', { scope: './' })
      .then(registration => console.info('NEXUS : cache hors ligne activé', registration.scope))
      .catch(error => console.warn('NEXUS : enregistrement du cache impossible', error));
  }
'''


def patch_index(source: str) -> str:
    """Install V5 in a clean V4.6 file or upgrade a previously injected V5 block."""
    if MARKER in source:
        marker_position = source.index(MARKER)
        start = source.rfind("\n", 0, marker_position) + 1
        end = source.find(BOOTSTRAP_ANCHOR, marker_position)
        if end < 0:
            raise ValueError("Ancre d'initialisation après le bloc V5 introuvable : aucun changement effectué.")
        patched = source[:start] + INTEGRATION_JS + "\n" + source[end:]
    else:
        if "V4.6" not in source or "NOIR ARCHITECTURAL" not in source:
            raise ValueError("Le fichier fourni ne correspond pas au V4.6 NOIR ARCHITECTURAL attendu.")
        old_description = "const description=(contentTexts[0]||'').slice(0,10000);"
        new_description = (
            "const translatedDescription=htmlToText(item.description||item.summary||item.excerpt||'');"
            "const originalDescription=htmlToText(item.originalDescription||'');"
            "const description=(translatedDescription||contentTexts[0]||originalDescription).slice(0,10000);"
        )
        old_return = "return{id:link,title,link,description,date:String(item.date"
        new_return = (
            "return{id:link,title,originalTitle:String(item.originalTitle||item.title||'').trim().slice(0,500),"
            "link,description,originalDescription:String(item.originalDescription||'').slice(0,10000),date:String(item.date"
        )
        if old_description not in source or old_return not in source:
            raise ValueError("Ancres de normalisation V4.6 introuvables : aucun changement effectué.")
        if source.count(BOOTSTRAP_ANCHOR) != 1:
            raise ValueError("Ancre d'initialisation V4.6 introuvable ou ambiguë : aucun changement effectué.")
        patched = source.replace(old_description, new_description, 1)
        patched = patched.replace(old_return, new_return, 1)
        patched = patched.replace(BOOTSTRAP_ANCHOR, INTEGRATION_JS + "\n" + BOOTSTRAP_ANCHOR, 1)

    if MARKER not in patched or "navigator.serviceWorker.register('./sw.js'" not in patched:
        raise ValueError("Vérification après intégration échouée : fichier original conservé.")
    if patched.index(MARKER) > patched.index(BOOTSTRAP_ANCHOR):
        raise ValueError("Le moteur V5 a été injecté après l'initialisation de l'interface.")
    if "Chronologie des publications" not in patched or "Comparer les couvertures" not in patched:
        raise ValueError("Les nouvelles vues V5 ne sont pas présentes après intégration.")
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
        print("NEXUS V5.4 : optimisation déjà installée, aucune modification nécessaire.")
        return 0
    temp_path = INDEX_PATH.with_suffix(".html.tmp")
    temp_path.write_text(updated, encoding="utf-8")
    temp_path.replace(INDEX_PATH)
    print("NEXUS V5.4 : cache des analyses et rendu ciblé activés.")
    print("- Chronologie des publications ajoutée.")
    print("- Comparaison des titres et extraits de chaque média ajoutée.")
    print("- Repères communs et indice lexical indicatif ajoutés.")
    print("- Pages cachées non recalculées en arrière-plan.")
    print("- Vue Panorama et catalogue médias mémorisés tant que news.json ne change pas.")
    print("- Dossiers documentaires mémorisés tant que news.json/events.json ne changent pas.")
    print("- Liens des articles résolus via une table de correspondance unique.")
    print("- Flous et animations coûteux réduits sur mobile.")
    print("- Bloc précédent remplacé sans dupliquer l'intégration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
