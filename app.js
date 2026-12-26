(() => {
  'use strict';

  const SEEN_KEY = 'nexusDossierSeenV1'; const HIDDEN_KEY = 'nexusHiddenLinksV1';
  const STATUS_KEY = 'nexusSourcesStatusV1';
  const URLS = { news: './news.json', events: './events.json', memory: './event_history.json' };
  const KEYS = {
    articles: 'nexusCleanArticlesV1', favorites: 'nexusCleanFavoritesV1', later: 'nexusCleanLaterV2',
    history: 'nexusCleanHistoryV1', read: 'nexusCleanReadV2', settings: 'nexusCleanSettingsV1',
    profiles: 'nexusCleanProfilesV2', savedArticles: 'nexusCleanSavedSnapshotsV2',
    laterArticles: 'nexusCleanLaterSnapshotsV2', lastUpdate: 'nexusCleanLastUpdateV1',
    sourceUpdate: 'nexusCleanSourceUpdateV1', events: 'nexusCleanEventsV1', memory: 'nexusCleanMemoryV1'
  };
  const CATEGORIES = ['France', 'Monde', 'Technologie', 'Sciences', 'Économie', 'Environnement', 'Défense', 'Exploration', 'Autres'];
  const DEFAULT_SETTINGS = {
    mode: 'dark', intensity: 'balanced', density: 'comfortable', cards: 'mat', accent: '#c5d0c8',
    fontSize: 15, width: 'standard', motion: 'subtle', topics: [], sources: [], palette: 'monolithe', customAccent: '', style: 'organic', fx: {}
  };
  const ICONS = { star: '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3.6 2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg>', plus: '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>', check: '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>' };
  const PALETTES = {monolithe:['#c5d0c8','#43564a'],ambre:['#e8b45a','#7a5200'],ocean:['#6cc3e8','#0b5f86'],corail:['#ff8f7a','#a63522'],violet:['#b7a2ff','#5a3fb0'],emeraude:['#63d6a3','#106645'],aurore:['#b9a8ff','#4c3aa6'],argile:['#f0a077','#8f3f1f'],lagon:['#5fd8d0','#0a6660'],pivoine:['#ff9ec0','#9d2355'],sauge:['#b5d3a4','#3d6130']};
  const SECOND = {monolithe:['#aeb9c4','#3d4a59'],ambre:['#f08e6a','#8f3a1c'],ocean:['#9aa8ff','#3a449c'],corail:['#ffc27a','#8a4a08'],violet:['#f0a0e0','#8c2f7d'],emeraude:['#a9e07a','#3f6212'],aurore:['#86e3ce','#0d665a'],argile:['#f2d19b','#735012'],lagon:['#8db8ff','#2b50a8'],pivoine:['#ffc59a','#8a4413'],sauge:['#e6d9a8','#655516']};
  const FX_DEFAULTS = { press: true, haptic: false, progress: true, top: true, glow: false, ambient: true, sound: true };
  const fx = () => ({ ...FX_DEFAULTS, ...(settings.fx || {}) });
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const readJSON = (key, fallback) => {
    try { const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) : fallback; }
    catch (_) { return fallback; }
  };
  const writeJSON = (key, value) => {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; }
    catch (_) { toast('Le stockage local est plein ou indisponible. Exportez vos données puis libérez de la place.'); return false; }
  };
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[char]));
  const safeURL = value => {
    if (!value) return '';
    try { const url = new URL(String(value), location.href); return ['http:', 'https:'].includes(url.protocol) ? url.href : ''; }
    catch (_) { return ''; }
  };
  const parseDate = value => {
    const date = value ? new Date(value) : null;
    return date && !Number.isNaN(date.getTime()) ? date : null;
  };
  const timestamp = value => parseDate(value)?.getTime() || 0;
  const formatDate = value => {
    const date = parseDate(value);
    return date ? date.toLocaleString('fr-FR', { day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit' }) : 'Date non précisée';
  };
  const formatTime = value => {
    const date = parseDate(value);
    return date ? date.toLocaleTimeString('fr-FR', { hour:'2-digit', minute:'2-digit' }) : '—';
  };
  const normalizeText = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const articleSummary = article => {
    let text = String(article?.description || '').replace(/\s+/g, ' ').trim();
    if (!text) return 'Ce média n’a pas transmis de résumé dans le flux NEXUS.';
    const title = String(article?.title || '').trim();
    if (title && normalizeText(text).startsWith(normalizeText(title))) text = text.slice(title.length).replace(/^[\s:;,.—–-]+/, '').trim();
    text = text
      .replace(/\s*(?:The post|Le post|Le poste|Le message|L['’]article)\s.{0,240}?apparu en premier sur[\s\S]*$/i, '')
      .replace(/\s*The post\s.{0,240}?appeared first on[\s\S]*$/i, '')
      .replace(/\s*\[(?:…|\.\.\.)\]\s*$/, '…').trim();
    return text.replace(/^(?:Résumé|Description|À retenir|En bref)\s*[:—-]\s*/i, '').replace(/\s*(?:Lire la suite|En savoir plus|Read more|Continue reading|Click here)\s*$/i, '').trim();
  };
  const isTranslated = article => Boolean(article?.originalTitle && article.originalTitle !== article.title);
  // Ignore aussi l'adresse du site enregistrée par erreur dans d'anciennes copies locales.
  const mediaURL = value => { const url = safeURL(value); return url && url.split(/[?#]/)[0] !== location.href.split(/[?#]/)[0] ? url : ''; };
  function normalizeArticle(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const link = safeURL(raw.link);
    if (!link) return null;
    return {
      id: link, link,
      title: String(raw.title || raw.originalTitle || 'Article sans titre').trim().slice(0, 500),
      originalTitle: String(raw.originalTitle || raw.title || '').trim().slice(0, 500),
      description: String(raw.description || raw.originalDescription || '').trim().slice(0, 10000),
      originalDescription: String(raw.originalDescription || '').trim().slice(0, 10000),
      date: String(raw.date || raw.published || raw.publishedAt || ''),
      source: String(raw.source || 'Source inconnue').slice(0, 120),
      category: String(raw.category || 'Autres').slice(0, 60),
      imageUrl: mediaURL(raw.imageUrl || raw.image_url || raw.image || raw.thumbnail || ''),
      audioUrl: mediaURL(raw.audioUrl || raw.audio_url || raw.audio || raw.podcastUrl || raw.podcast_url || ''),
      videoUrl: mediaURL(raw.videoUrl || raw.video_url || raw.video || ''),
      mediaUrl: mediaURL(raw.mediaUrl || raw.media_url || '')
    };
  }
  function uniqueArticles(items) {
    const found = new Map();
    for (const raw of Array.isArray(items) ? items : []) {
      const item = normalizeArticle(raw);
      if (item && !found.has(item.id)) found.set(item.id, item);
    }
    return [...found.values()].sort((a, b) => timestamp(b.date) - timestamp(a.date));
  }

  let settings = { ...DEFAULT_SETTINGS, ...readJSON(KEYS.settings, {}) };
  settings.topics = Array.isArray(settings.topics) ? settings.topics : [];
  settings.sources = Array.isArray(settings.sources) ? settings.sources : [];
  let articles = uniqueArticles(readJSON(KEYS.articles, []));
  let eventsData = readJSON(KEYS.events, { events: [] });
  let memoryData = readJSON(KEYS.memory, { events: [] });
  let favorites = readJSON(KEYS.favorites, []); if (!Array.isArray(favorites)) favorites = [];
  let later = readJSON(KEYS.later, []); if (!Array.isArray(later)) later = [];
  let readIds = readJSON(KEYS.read, []); if (!Array.isArray(readIds)) readIds = [];
  let readHistory = readJSON(KEYS.history, []); if (!Array.isArray(readHistory)) readHistory = [];
  let savedSnapshots = readJSON(KEYS.savedArticles, []); if (!Array.isArray(savedSnapshots)) savedSnapshots = [];
  let laterSnapshots = readJSON(KEYS.laterArticles, []); if (!Array.isArray(laterSnapshots)) laterSnapshots = [];
  let profiles = readJSON(KEYS.profiles, []); if (!Array.isArray(profiles)) profiles = [];
  let activePage = 'home';
  let libraryTab = 'saved';
  let activeCategory = 'Tous';
  let searchQuery = '';
  let sourceFilter = 'all';
  let statusFilter = 'all';
  let sortFilter = 'newest';
  let periodFilter = 'all';
  let pageLimit = 14;
  let currentArticle = null;
  let previousFocus = null;
  let showingOriginal = false;
  let refreshing = false;
  let audioQueue = [];
  let audioIndex = 0;
  let audioChunk = 0;
  let currentUtterance = null;
  let audioMode = '';
  let audioPaused = false;
  let audioToken = 0;
  let audioRate = Number(readJSON('nexusCleanAudioSpeedV2', 1)) || 1;
  let memoryRequest = null;
  let offline = false;
  const VISIT_KEY = 'nexusLastVisitV1';
  const FOLLOW_KEY = 'nexusFollowedV1';
  let followed = readJSON(FOLLOW_KEY, []); if (!Array.isArray(followed)) followed = [];
  let currentDossier = null;
  let dossierDelta = [];
  let hiddenLinks = readJSON(HIDDEN_KEY, {}) || {};
  let previousVisit = Number(readJSON(VISIT_KEY, 0)) || 0;
  let lastCheckAt = 0;
  let memoryLoadedAt = 0;

  function setStatus(label, state = 'normal') {
    $('#statusText').textContent = label;
    $('#connectionStatus').classList.toggle('online', state === 'online');
    $('#connectionStatus').classList.toggle('warning', state === 'warning');
  }
  function toast(message) {
    const node = $('#toast'); node.textContent = message; node.classList.add('show');
    window.clearTimeout(toast.timer);
    toast.timer = window.setTimeout(() => node.classList.remove('show'), 2600);
  }
  function persistLibrary() {
    writeJSON(KEYS.favorites, favorites); writeJSON(KEYS.later, later); writeJSON(KEYS.read, readIds);
    writeJSON(KEYS.history, readHistory); writeJSON(KEYS.savedArticles, savedSnapshots); writeJSON(KEYS.laterArticles, laterSnapshots);
  }
  function articleById(id) { return articles.find(item => item.id === id) || savedSnapshots.find(item => item.id === id) || laterSnapshots.find(item => item.id === id) || readHistory.map(item => item.article).find(item => item && item.id === id) || null; }
  function isSaved(id) { return favorites.includes(id); }
  function isLater(id) { return later.includes(id); }
  function isRead(id) { return readIds.includes(id); }
  function upsertSnapshot(list, article) { return [article, ...list.filter(item => item && item.id !== article.id)].slice(0, 500); }
  function markRead(id, value = true) {
    readIds = value ? [id, ...readIds.filter(item => item !== id)].slice(0, 900) : readIds.filter(item => item !== id);
    persistLibrary();
  }
  function toggleFavorite(id) {
    const article = articleById(id); if (!article) return;
    if (isSaved(id)) { favorites = favorites.filter(item => item !== id); savedSnapshots = savedSnapshots.filter(item => item.id !== id); }
    else { favorites = [id, ...favorites]; savedSnapshots = upsertSnapshot(savedSnapshots, article); }
    persistLibrary(); renderAll(); updateReaderActions();
  }
  function toggleLater(id) {
    const article = articleById(id); if (!article) return;
    if (isLater(id)) { later = later.filter(item => item !== id); laterSnapshots = laterSnapshots.filter(item => item.id !== id); }
    else { later = [id, ...later]; laterSnapshots = upsertSnapshot(laterSnapshots, article); }
    persistLibrary(); renderAll(); updateReaderActions();
    toast(isLater(id) ? 'Ajouté à « À lire plus tard ».' : 'Retiré de « À lire plus tard ».');
  }
  function rememberArticle(article) {
    readHistory = [{ id: article.id, article, readAt: Date.now() }, ...readHistory.filter(item => item.id !== article.id)].slice(0, 120);
    writeJSON('nexusCleanLastOpenedV1', { id: article.id, title: article.title, source: article.source, link: article.link, savedAt: Date.now() });
    markRead(article.id, true); persistLibrary();
  }
  function getSavedList(type) {
    const snapshots = type === 'saved' ? savedSnapshots : type === 'later' ? laterSnapshots : readHistory.map(item => item.article).filter(Boolean);
    const ids = type === 'saved' ? favorites : type === 'later' ? later : readHistory.map(item => item.id);
    const map = new Map();
    [...snapshots, ...ids.map(articleById).filter(Boolean)].forEach(item => { if (item && item.id && !map.has(item.id)) map.set(item.id, item); });
    return [...map.values()].sort((a, b) => timestamp(b.date) - timestamp(a.date));
  }

  function prioritizedArticles() {
    return [...articles].sort((a, b) => {
      const score = item => (settings.topics.includes(item.category) ? 2 : 0) + (settings.sources.includes(item.source) ? 1 : 0);
      return score(b) - score(a) || timestamp(b.date) - timestamp(a.date);
    });
  }
  function eventByLink() {
    const map = new Map();
    for (const event of Array.isArray(eventsData?.events) ? eventsData.events : []) {
      for (const item of Array.isArray(event.articles) ? event.articles : []) {
        const link = safeURL(item.link); if (link) map.set(link, event);
      }
    }
    return map;
  }
  function briefingArticles() {
    const events = eventByLink(); const now = Date.now();
    const preference = item => (settings.topics.includes(item.category) ? 2 : 0) + (settings.sources.includes(item.source) ? 1 : 0);
    const coverage = item => Number(events.get(item.link)?.source_count || 0);
    const recent = articles.filter(item => now - timestamp(item.date) <= 36 * 3600000);
    const candidates = [...(recent.length >= 5 ? recent : articles)]
      .sort((a, b) => preference(b) - preference(a) || coverage(b) - coverage(a) || timestamp(b.date) - timestamp(a.date));
    const selected = []; const cats = new Map(); const sources = new Map(); const seen = new Set();
    const take = (item, limited) => {
      const event = events.get(item.link); const category = item.category || 'Autres'; const source = item.source || 'Source inconnue';
      if (selected.length >= 5 || selected.includes(item) || (event && seen.has(event))) return;
      if (limited && ((cats.get(category) || 0) >= 2 || (sources.get(source) || 0) >= 2)) return;
      selected.push(item); if (event) seen.add(event);
      cats.set(category, (cats.get(category) || 0) + 1); sources.set(source, (sources.get(source) || 0) + 1);
    };
    candidates.forEach(item => take(item, true));
    candidates.forEach(item => take(item, false));
    return selected;
  }
  function estimateMinutes(items) {
    const words = items.reduce((sum, item) => sum + (item.title + ' ' + articleSummary(item)).trim().split(/\s+/).filter(Boolean).length, 0);
    return Math.max(1, Math.ceil(words / 145));
  }
  function ageLabel(age) {
    const minutes = Math.max(0, Math.round(age / 60000));
    return minutes < 60 ? `il y a ${minutes} min` : minutes < 2880 ? `il y a ${Math.round(minutes / 60)} h` : `il y a ${Math.round(minutes / 1440)} j`;
  }
  function freshnessInfo() {
    const collected = readJSON(KEYS.sourceUpdate, null);
    const verified = readJSON(KEYS.lastUpdate, null);
    const age = collected ? Date.now() - timestamp(collected) : Infinity;
    const state = age <= 6 * 3600000 ? 'fresh' : age <= 12 * 3600000 ? 'warning' : 'danger';
    return { collected, verified, state, age };
  }
  function renderFreshness() {
    const info = freshnessInfo();
    const collection = $('#collectionLabel'); const verification = $('#verificationLabel');
    collection.textContent = info.collected ? `Collecte : ${parseDate(info.collected)?.toDateString() === new Date().toDateString() ? formatTime(info.collected) : formatDate(info.collected)}` : 'Collecte inconnue';
    verification.hidden = !offline;
    verification.textContent = info.verified ? `Vérifié ici : ${formatDate(info.verified)}` : 'Vérification locale : —';
    collection.classList.toggle('freshness', info.state === 'fresh');
    collection.classList.toggle('warning', info.state === 'warning');
    collection.classList.toggle('danger', info.state === 'danger');
    if (offline) setStatus(articles.length ? 'Hors ligne' : 'Indisponible', 'warning');
    else if (info.collected) setStatus(`Maj ${ageLabel(info.age)}`, info.state === 'fresh' ? 'online' : 'warning');
    else setStatus('En attente', 'normal');
  }

  const shortDate = value => {
    const date = parseDate(value);
    if (!date) return formatDate(value);
    return date.toDateString() === new Date().toDateString() ? formatTime(value) : date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
  };
  function storyCard(article) {
    const image = mediaURL(article.imageUrl);
    const saved = isSaved(article.id); const queued = isLater(article.id); const read = isRead(article.id);
    return `<article class="story surface ${image ? '' : 'no-image'}">
      <div class="story-main">
        <div class="meta"><span class="tag">${escapeHTML(article.category || 'Autres')}</span><span>${escapeHTML(article.source || 'Source inconnue')} · ${escapeHTML(shortDate(article.date))}</span></div>
        <button class="story-title" type="button" data-open="${escapeHTML(article.id)}">${escapeHTML(article.title)}</button>
        <p class="story-desc">${escapeHTML(articleSummary(article))}</p>
        <div class="story-actions">
          <button class="action-button ${saved ? 'active' : ''}" type="button" data-favorite="${escapeHTML(article.id)}" aria-label="${saved ? 'Retirer des enregistrés' : 'Enregistrer cet article'}" aria-pressed="${saved}">${ICONS.star}</button>
          <button class="action-button ${queued ? 'active' : ''}" type="button" data-later="${escapeHTML(article.id)}" aria-label="${queued ? 'Retirer de la liste à lire' : 'Ajouter à lire plus tard'}" aria-pressed="${queued}">${queued ? ICONS.check : ICONS.plus}</button>
          ${read ? '<span class="meta">Lu</span>' : ''}
        </div>
      </div>
      ${image ? `<img class="story-image" src="${escapeHTML(image)}" alt="" loading="lazy" decoding="async">` : ''}
    </article>`;
  }
  function renderBriefing() {
    const items = briefingArticles(); const sources = new Set(articles.map(item => item.source).filter(Boolean));
    const fresh = articles.filter(item => { const time = timestamp(item.date); return time > 0 && time <= Date.now() && Date.now() - time <= 86400000; }).length;
    $('#briefingEdition').textContent = `ÉDITION DU ${new Date().toLocaleDateString('fr-FR', { weekday:'long', day:'numeric', month:'long' })}`.toUpperCase();
    $('#briefingCount').textContent = `${items.length} sujets`; $('#briefingSourceCount').textContent = `${sources.size} médias`; $('#briefingFreshCount').textContent = `${fresh} sur 24 h`;
    $('#briefingSummary').textContent = articles.length ? 'Choisi selon vos préférences, les sujets repris par plusieurs médias, puis la fraîcheur.' : 'Les actualités apparaîtront ici dès que news.json sera disponible.';
    const lead = items[0];
    const leadSources = Number(lead ? eventByLink().get(lead.link)?.source_count || 0 : 0);
    $('#briefingLead').innerHTML = lead ? `${mediaURL(lead.imageUrl) ? `<img class="lead-image" src="${escapeHTML(mediaURL(lead.imageUrl))}" alt="">` : ''}<div class="briefing-kicker">À LA UNE · ${escapeHTML(lead.category || 'Autres')}</div><div class="meta">${escapeHTML(lead.source)} · ${escapeHTML(shortDate(lead.date))}${leadSources > 1 ? ` · sujet proche dans ${leadSources} médias` : ''}${isTranslated(lead) ? ' · traduit' : ''}</div><button class="briefing-lead-title" type="button" data-open="${escapeHTML(lead.id)}">${escapeHTML(lead.title)}</button><p class="briefing-lead-summary">${escapeHTML(articleSummary(lead))}</p>${dossierButton(dossierForLink(lead.link), 'Suivre l’histoire')}` : '<div class="empty">Aucune publication disponible pour préparer le briefing.</div>';
    $('#briefingList').innerHTML = items.slice(1).map((item, index) => `<div class="briefing-item"><span class="briefing-index">0${index + 2}</span><div><button type="button" data-open="${escapeHTML(item.id)}">${escapeHTML(item.title)}</button><small>${escapeHTML(item.source)} · ${escapeHTML(articleSummary(item))}</small></div></div>`).join('');
    $('#flipOpen').hidden = !items.length;
    renderEdition(items);
    $('#briefingDuration').textContent = items.length ? `≈ ${estimateMinutes(items)} min` : '';
    $('#briefingPlay').disabled = !items.length || !('speechSynthesis' in window);
    if (!('speechSynthesis' in window)) $('#briefingStatus').textContent = 'Synthèse vocale non prise en charge par ce navigateur.';
    else if (!items.length) $('#briefingStatus').textContent = 'Le briefing sera disponible après le chargement des actualités.';
    else if (!audioMode) $('#briefingStatus').textContent = 'Lecture des titres et résumés transmis par les médias.';
  }
  /* Bandeau de l'édition : uniquement des faits vérifiables (heure de collecte, nombre de titres). */
  let editionKey = '';
  function renderEdition(items) {
    const at = freshnessInfo().collected;
    const collected = !at ? 'Collecte inconnue' : parseDate(at)?.toDateString() === new Date().toDateString() ? `Collecte de ${formatTime(at)}` : `Collecte du ${formatDate(at)}`;
    $('#editionLine').textContent = items.length ? `${collected} · ${items.length} titres à la une` : 'Édition en préparation';
    const images = items.map(item => mediaURL(item.imageUrl)).filter(Boolean);
    const key = collected + images.join('|');
    if (!items.length || key === editionKey) return;
    editionKey = key; keepEdition(images);
  }
  async function keepEdition(images) {
    const line = $('#offlineLine');
    if (!('serviceWorker' in navigator) || !('caches' in window)) return;
    try {
      const registration = await navigator.serviceWorker.ready;
      const kept = await new Promise(resolve => {
        const channel = new MessageChannel();
        channel.port1.onmessage = event => resolve(event.data);
        window.setTimeout(() => resolve(null), 30000);
        registration.active.postMessage({ type: 'keep-edition', images }, [channel.port2]);
      });
      line.hidden = !kept?.data;
      if (kept?.data) line.textContent = navigator.onLine ? '✓ Gardée pour le hors ligne' : '✓ Hors ligne : édition gardée';
    } catch (error) { line.hidden = true; }
  }
  function renderResume() {
    const wrap = $('#resumeWrap'); const recent = readJSON('nexusCleanLastOpenedV1', null);
    if (!recent || !recent.id) { wrap.hidden = true; wrap.replaceChildren(); return; }
    const article = articleById(recent.id);
    if (!article) { wrap.hidden = true; wrap.replaceChildren(); return; }
    wrap.hidden = false;
    wrap.innerHTML = `<section class="resume-card surface"><span class="resume-mark" aria-hidden="true">↗</span><div class="resume-copy"><small>REPRENDRE VOTRE LECTURE · ${escapeHTML(article.source || 'Source inconnue')}</small><button type="button" data-resume-open="${escapeHTML(article.id)}">${escapeHTML(article.title)}</button></div><button class="resume-dismiss" type="button" data-resume-dismiss aria-label="Masquer le rappel de lecture">×</button></section>`;
  }
  const rememberVisit = () => writeJSON(VISIT_KEY, Date.now());
  function renderSince() {
    const button = $('#sinceLast');
    const fresh = previousVisit ? articles.filter(item => timestamp(item.date) > previousVisit).length : 0;
    const updated = previousVisit ? (Array.isArray(memoryData?.events) ? memoryData.events : [])
      .filter(event => (event.snapshots || []).some(item => Number(item.new_article_count) > 0 && timestamp(item.observed_at) > previousVisit)).length : 0;
    button.hidden = !fresh && !updated;
    if (button.hidden) return;
    const parts = [];
    if (fresh) parts.push(`${fresh} nouvelle${fresh > 1 ? 's' : ''} publication${fresh > 1 ? 's' : ''}`);
    if (updated) parts.push(`${updated} dossier${updated > 1 ? 's' : ''} mis à jour`);
    button.dataset.since = updated ? 'dossiers' : 'news';
    button.innerHTML = `<span><strong>Depuis votre dernière visite</strong><br>${escapeHTML(parts.join(' · '))}</span><span aria-hidden="true">→</span>`;
  }
  function renderHome() {
    const hour = new Date().getHours();
    $('#homeTitle').textContent = hour >= 5 && hour < 12 ? 'L’essentiel ce matin' : hour < 18 && hour >= 12 ? 'L’essentiel du jour' : 'L’essentiel ce soir';
    renderSince(); renderFollowed();
    $('#todayLabel').textContent = new Date().toLocaleDateString('fr-FR', { weekday:'long', day:'numeric', month:'long' }).toUpperCase();
    $('#articleCountLabel').textContent = `${articles.length} publication${articles.length === 1 ? '' : 's'}`;
    const inBriefing = new Set(briefingArticles().map(item => item.id));
    $('#caughtUp').hidden = !articles.length;
    renderResume(); renderBriefing(); renderFreshness(); renderDiscoverHome();
  }
  function renderCategories() {
    const categories = ['Tous', ...new Set([...CATEGORIES, ...articles.map(item => item.category)].filter(Boolean))];
    $('#categoryFilters').innerHTML = categories.map(category => `<button class="chip ${activeCategory === category ? 'active' : ''}" type="button" data-category="${escapeHTML(category)}" aria-pressed="${activeCategory === category}">${escapeHTML(category)}</button>`).join('');
  }
  function renderSourceFilter() {
    const select = $('#sourceFilter'); const previous = sourceFilter;
    const sources = [...new Set(articles.map(item => item.source).filter(Boolean))].sort((a,b) => a.localeCompare(b,'fr'));
    select.innerHTML = '<option value="all">Tous les médias</option>' + sources.map(source => `<option value="${escapeHTML(source)}">${escapeHTML(source)}</option>`).join('');
    sourceFilter = sources.includes(previous) ? previous : 'all'; select.value = sourceFilter;
  }
  function filteredArticles() {
    const now = Date.now(); const periods = { '24h': 86400000, '7d': 7 * 86400000, '30d': 30 * 86400000 };
    const periodMs = periods[periodFilter] || 0;
    const found = articles.filter(item => {
      const haystack = normalizeText([item.title, item.originalTitle, item.description, item.originalDescription, item.source, item.category].join(' '));
      const matchesText = !searchQuery || haystack.includes(normalizeText(searchQuery));
      const matchesStatus = statusFilter === 'all' || (statusFilter === 'read' ? isRead(item.id) : !isRead(item.id));
      const time = timestamp(item.date);
      const matchesPeriod = !periodMs || (time && now - time <= periodMs && time <= now + 86400000);
      return (activeCategory === 'Tous' || item.category === activeCategory) && matchesText && matchesStatus && (sourceFilter === 'all' || item.source === sourceFilter) && matchesPeriod;
    });
    found.sort((a,b) => sortFilter === 'oldest' ? timestamp(a.date) - timestamp(b.date) : timestamp(b.date) - timestamp(a.date));
    return found;
  }
  function renderNews() {
    renderCategories(); renderSourceFilter(); const filtered = filteredArticles();
    $('#resultsLine').textContent = `${filtered.length} publication${filtered.length === 1 ? '' : 's'}${searchQuery ? ' · recherche active' : ''}`;
    $('#newsStories').innerHTML = filtered.length ? filtered.slice(0,pageLimit).map(storyCard).join('') : '<div class="surface empty">Aucun article ne correspond à ces filtres.</div>';
    $('#loadMoreButton').hidden = filtered.length <= pageLimit;
  }
  function renderMediaDirectory() {
    const groups = new Map();
    articles.forEach(item => { const key = item.source || 'Source inconnue'; if (!groups.has(key)) groups.set(key, []); groups.get(key).push(item); });
    const sources = [...groups.entries()].sort((a,b) => b[1].length - a[1].length || a[0].localeCompare(b[0],'fr'));
    $('#mediaCatalogCount').textContent = `${sources.length} source${sources.length === 1 ? '' : 's'}`;
    $('#mediaCatalog').innerHTML = sources.length ? sources.map(([name,items]) => {
      const cats = [...new Set(items.map(item => item.category).filter(Boolean))].sort((a,b) => a.localeCompare(b,'fr'));
      const latest = items.reduce((max,item) => Math.max(max,timestamp(item.date)),0);
      return `<article class="media-card surface"><div class="media-copy"><h3>${escapeHTML(name)}</h3><p>${items.length} publications · ${escapeHTML(cats.join(' · ') || 'Rubrique non précisée')}<br>Dernière publication : ${latest ? escapeHTML(formatDate(latest)) : 'date inconnue'}</p><button class="text-button" type="button" data-open-source="${escapeHTML(name)}">Voir les articles →</button></div><span class="media-count">${items.filter(item => item.imageUrl).length} visuels</span></article>`;
    }).join('') : '<div class="surface empty">Aucune source disponible dans le flux actuel.</div>';
  }
  const MATCH_WORDS = { 'Signal textuel fort':'Textes très proches', 'Signal textuel modéré':'Textes proches', 'À vérifier':'À vérifier' };
  const openEvents = new Set();
  const mediaNames = names => { const list = [...new Set(names.filter(Boolean))]; return `<span class="media-names">${escapeHTML(list.slice(0, 4).join(' · '))}${list.length > 4 ? ` et ${list.length - 4} autre${list.length > 5 ? 's' : ''}` : ''}</span>`; };
  function renderCoverage() {
    const groups = Array.isArray(eventsData?.events) ? eventsData.events : [];
    const wide = count => count >= 8 ? '<p class="notice">Sujet large : ce dossier peut réunir plusieurs faits distincts.</p>' : '';
    $('#coverageCount').textContent = `${groups.length} dossier${groups.length === 1 ? '' : 's'}`;
    $('#coverageGroups').innerHTML = groups.length ? groups.slice(0,20).map(event => {
      const members = Array.isArray(event.articles) ? event.articles.slice(0,6) : [];
      const label = String(event.match_label || 'Rapprochement à examiner');
      const count = Number(event.article_count || members.length); const media = Number(event.source_count || event.sources?.length || 0);
      return `<details class="coverage-card surface" data-event="${escapeHTML(event.id || '')}" ${openEvents.has(event.id) ? 'open' : ''}><summary><h3>${escapeHTML(event.title || 'Événement sans titre')}</h3><span class="coverage-top">${mediaNames(event.sources || members.map(item => item.source))}<span>${media} média${media > 1 ? 's' : ''} · ${count} article${count > 1 ? 's' : ''}</span><span class="coverage-score">${escapeHTML(MATCH_WORDS[label] || 'Ressemblance à vérifier')}</span></span></summary>${dossierButton(memoryRecords().find(record => record.source_event_id === event.id))}${compareButton(memoryRecords().find(record => record.source_event_id === event.id), count)}${wide(count)}${members.map(item => `<button class="coverage-article" type="button" data-open-link="${escapeHTML(item.link || '')}"><strong>${escapeHTML(item.title || 'Ouvrir la publication')}</strong><small>${escapeHTML(item.source || 'Source inconnue')} · ${escapeHTML(formatDate(item.date))}</small></button>`).join('')}</details>`;
    }).join('') : '<div class="surface empty">Aucun dossier événementiel n’est disponible pour le moment.</div>';
  }
  const memoryRecords = () => Array.isArray(memoryData?.events) ? memoryData.events : [];
  function dossierForLink(link) {
    const event = eventByLink().get(link);
    return memoryRecords().find(record => event && record.source_event_id === event.id)
      || memoryRecords().find(record => (record.articles || []).some(item => safeURL(item.link) === link)) || null;
  }
  const dossierButton = (record, label = 'Ouvrir le dossier') => record?.stable_id ? `<button class="quiet-button dossier-open" type="button" data-dossier="${escapeHTML(record.stable_id)}">${escapeHTML(label)}</button>` : '';
  const compareButton = (record, count) => record?.stable_id && count > 1 ? `<button class="quiet-button dossier-open" type="button" data-dossier="${escapeHTML(record.stable_id)}" data-compare-open>Comparer les titres</button>` : '';
  const newSince = record => previousVisit ? (record.snapshots || []).filter(item => timestamp(item.observed_at) > previousVisit).reduce((sum, item) => sum + Number(item.new_article_count || 0), 0) : 0;
  const dossierItems = record => (record.articles || []).filter(item => safeURL(item.link) && !(hiddenLinks[record.stable_id] || []).includes(safeURL(item.link)));
  // Contexte : un extrait du premier article réuni, jamais un texte inventé.
  function dossierContext(items, media) {
    const oldest = [...items].sort((a, b) => timestamp(a.date) - timestamp(b.date));
    for (const item of oldest) {
      const article = articleById(safeURL(item.link));
      if (!article || !article.description) continue;
      const sentences = articleSummary(article).match(/[^.!?…]+[.!?…]+/g) || [articleSummary(article)];
      return `<section class="dossier-section dossier-context"><h3>Le contexte en bref</h3><p>${escapeHTML(sentences.slice(0, 2).join(' ').trim().slice(0, 360))}</p><p class="meta">Extrait de ${escapeHTML(article.source)}${isTranslated(article) ? ' (traduction automatique)' : ''} · ${media} média${media > 1 ? 's' : ''} dans ce dossier</p><button class="text-button" type="button" data-open="${escapeHTML(article.id)}">Lire cet article →</button></section>`;
    }
    return '';
  }
  function setHidden(link) {
    if (!currentDossier) return;
    if (link) hiddenLinks[currentDossier] = [...new Set([...(hiddenLinks[currentDossier] || []), link])];
    else delete hiddenLinks[currentDossier];
    writeJSON(HIDDEN_KEY, hiddenLinks); renderDossier();
  }
  function trackDossier(id) {
    const record = memoryRecords().find(item => item.stable_id === id); if (!record) return;
    const seen = readJSON(SEEN_KEY, {}) || {}; const links = dossierItems(record).map(item => safeURL(item.link));
    dossierDelta = seen[id] ? links.filter(link => !seen[id].includes(link)) : [];
    seen[id] = [...new Set([...(seen[id] || []), ...links])].slice(-60);
    writeJSON(SEEN_KEY, Object.fromEntries(Object.entries(seen).slice(-200)));
  }
  let comparing = false;
  // Les titres tels que publiés, regroupés par média : aucune analyse ajoutée.
  function compareView(items) {
    const groups = new Map();
    items.forEach(item => { const name = item.source || 'Source inconnue'; if (!groups.has(name)) groups.set(name, []); groups.get(name).push(item); });
    return `<div class="compare-list">${[...groups].sort((a, b) => a[0].localeCompare(b[0], 'fr')).map(([name, list]) => `<div class="compare-media"><h4>${escapeHTML(name)}</h4>${list.map(item => {
      const article = articleById(safeURL(item.link));
      return `<button class="compare-title" type="button" data-open-link="${escapeHTML(item.link)}"><strong>${escapeHTML(item.title || 'Ouvrir la publication')}</strong>${article && isTranslated(article) ? `<span>Titre original : ${escapeHTML(article.originalTitle)}</span>` : ''}<small>${escapeHTML(formatDate(item.date))}</small></button>`;
    }).join('')}</div>`).join('')}</div>`;
  }
  const dayLabel = value => {
    const time = timestamp(value); if (!time) return 'Date inconnue';
    const day = new Date(time), today = new Date(), yesterday = new Date(Date.now() - 86400000);
    if (day.toDateString() === today.toDateString()) return 'Aujourd’hui';
    if (day.toDateString() === yesterday.toDateString()) return 'Hier';
    const text = day.toLocaleDateString('fr-FR', { weekday:'long', day:'numeric', month:'long' });
    return text.charAt(0).toUpperCase() + text.slice(1);
  };
  const hourLabel = value => timestamp(value) ? new Date(timestamp(value)).toLocaleTimeString('fr-FR', { hour:'2-digit', minute:'2-digit' }) : '';
  let fixingDossier = false;
  function storyView(items) {
    const when = item => `${dayLabel(item.date)} · ${hourLabel(item.date)}`;
    const remove = item => fixingDossier ? `<button class="text-button wrong-link" type="button" data-wrong="${escapeHTML(safeURL(item.link))}">Retirer cet article</button>` : '';
    const row = (item, index) => `<div class="story-row"><span class="briefing-index">${String(index + 2).padStart(2, '0')}</span><div><button class="story-open" type="button" data-open-link="${escapeHTML(item.link)}"><small><b>${escapeHTML(item.source || 'Source inconnue')}</b> ${escapeHTML(when(item))}</small><strong>${escapeHTML(item.title || 'Ouvrir la publication')}</strong></button>${remove(item)}</div></div>`;
    const [lead, ...rest] = items;
    if (!lead) return '';
    const article = articleById(safeURL(lead.link));
    const image = article ? mediaURL(article.imageUrl) : '';
    const summary = article?.description ? (articleSummary(article).match(/[^.!?…]+[.!?…]+/g) || [articleSummary(article)]).slice(0, 2).join(' ').trim().slice(0, 260) : '';
    const more = rest.slice(3);
    return `<div class="story-lead"><button class="story-open" type="button" data-open-link="${escapeHTML(lead.link)}">${image ? `<img src="${escapeHTML(image)}" alt="">` : ''}<small><b>${escapeHTML(lead.source || 'Source inconnue')}</b> ${escapeHTML(when(lead))}</small><strong>${escapeHTML(lead.title || 'Ouvrir la publication')}</strong>${summary ? `<span>${escapeHTML(summary)}</span>` : ''}</button>${remove(lead)}</div>
      ${rest.slice(0, 3).map(row).join('')}
      ${more.length ? `<details class="story-more"${fixingDossier ? ' open' : ''}><summary>Voir les ${more.length} autre${more.length > 1 ? 's' : ''}</summary>${more.map((item, index) => row(item, index + 3)).join('')}</details>` : ''}
      <button class="text-button fix-toggle" type="button" data-fix-dossier aria-pressed="${fixingDossier}">${fixingDossier ? 'Terminé' : 'Un article hors sujet ?'}</button>`;
  }
  function renderDossier() {
    const record = memoryRecords().find(item => item.stable_id === currentDossier); if (!record) return;
    const fresh = newSince(record); const following = followed.includes(record.stable_id);
    const media = Number(record.source_count || record.sources?.length || 0);
    const hidden = hiddenLinks[record.stable_id] || [];
    const items = dossierItems(record).sort((a, b) => timestamp(b.date) - timestamp(a.date));
    const changes = items.filter(item => dossierDelta.includes(safeURL(item.link)));
    const history = [...(record.snapshots || [])].reverse().slice(0, 10);
    $('#dossierCategory').textContent = `${record.category || 'Autres'} · ${record.status === 'active' ? 'en suivi' : 'en veille'}`;
    $('#dossierTitle').textContent = record.title || 'Événement sans titre';
    $('#dossierBody').innerHTML = `<button class="quiet-button follow-button" type="button" data-follow="${escapeHTML(record.stable_id)}" aria-pressed="${following}">${following ? '✓ Suivi' : '＋ Suivre ce dossier'}</button>
      ${following && 'PeriodicSyncManager' in window ? '<p class="meta">Pour une alerte à chaque nouvel article : Réglages → Alertes → Activer l’alerte. L’horaire dépend d’Android.</p>' : ''}
      ${changes.length ? `<section class="dossier-section dossier-changes"><h3>Ce qui a changé</h3><p class="dossier-new">${changes.length} article${changes.length > 1 ? 's' : ''} de plus depuis votre dernière ouverture</p><ul>${changes.slice(0,5).map(item => `<li><strong>${escapeHTML(item.source || 'Source inconnue')}</strong> — ${escapeHTML(item.title || '')}</li>`).join('')}</ul></section>` : fresh ? `<p class="dossier-new">${fresh} nouvel${fresh > 1 ? 's' : ''} article${fresh > 1 ? 's' : ''} depuis votre dernière visite.</p>` : ''}
      ${dossierContext(items, media)}
      <p class="memory-meta">${media} média${media > 1 ? 's' : ''} · repéré le ${escapeHTML(formatDate(record.tracked_since || record.first_seen))}</p>
      <section class="dossier-section"><h3>Les articles</h3>${items.length > 1 ? `<div class="compare-switch" role="group" aria-label="Présentation des titres"><button class="chip" type="button" data-compare="off" aria-pressed="${!comparing}">À lire</button><button class="chip" type="button" data-compare="on" aria-pressed="${comparing}">Comparer les titres</button></div>` : ''}${items.length >= 8 ? '<p class="notice">Sujet large : ce dossier peut réunir plusieurs faits distincts.</p>' : ''}<p class="notice">Rapprochement automatique : ce n’est pas une vérification des faits.</p>
      ${comparing ? compareView(items) : storyView(items)}${hidden.length ? `<p class="notice">${hidden.length} article${hidden.length > 1 ? 's' : ''} retiré${hidden.length > 1 ? 's' : ''} par vous sur cet appareil.</p><button class="quiet-button" type="button" data-restore-links>Les remettre</button>` : ''}</section>
      <details class="dossier-section memory-history"><summary>Historique du suivi (${history.length})</summary><ol>${history.map(item => { const added = Number(item.new_article_count || 0); const sources = Array.isArray(item.new_sources) ? item.new_sources : []; return `<li><strong>${escapeHTML(dayLabel(item.observed_at))} · ${escapeHTML(hourLabel(item.observed_at))}</strong><br>${added ? `${added} nouvel${added > 1 ? 's' : ''} article${added > 1 ? 's' : ''}` : 'Point de suivi'}${sources.length ? ` · ${escapeHTML(sources.join(', '))}` : ''}</li>`; }).join('')}</ol></details>`;
  }
  const dossierRow = (record, note) => `<button class="followed-row" type="button" data-dossier="${escapeHTML(record.stable_id)}"><strong>${escapeHTML(record.title || 'Événement sans titre')}</strong><small>${escapeHTML(note)}</small></button>`;
  const plural = (count, word) => `${count} ${word}${count > 1 ? 's' : ''}`;
  function fill(id, html) { const node = $(id); node.hidden = !html; return node; }
  function section(id, title, note, rows) {
    fill(id, rows).innerHTML = rows ? `<div class="section-head"><h2>${title}</h2></div>${note ? `<p class="meta">${note}</p>` : ''}${rows}` : '';
  }
  // Rubriques de l'accueil : elles n'apparaissent que lorsqu'il y a quelque chose à montrer.
  function renderDiscoverHome() {
    const records = memoryRecords(), now = Date.now();
    const followedUp = NexusDecouverte.suite(readHistory, records, now);
    section('#suiteWrap', 'La suite de ce que vous avez lu', '', followedUp.map(({ record, added }) => dossierRow(record, `${plural(added, 'article')} depuis votre lecture`)).join(''));
    section('#soirWrap', 'Édition du soir', 'Ce qui a bougé depuis ce matin.', NexusDecouverte.soir(records, now, followedUp.map(entry => entry.record)).map(({ record, added }) => dossierRow(record, `${plural(added, 'article')} aujourd’hui · ${plural(Number(record.source_count || 0), 'média')}`)).join(''));
    const day = new Date().toDateString();
    let pick = readJSON('nexusHabitV1', null);
    if (pick?.day !== day) {
      const found = NexusDecouverte.habitude(articles, readHistory, day);
      pick = found ? { day, id: found.id } : null;
      if (pick) writeJSON('nexusHabitV1', pick);
    }
    const article = pick && articleById(pick.id);
    section('#habitWrap', 'Hors de vos habitudes', '', article ? `<button class="followed-row" type="button" data-open="${escapeHTML(article.id)}"><strong>${escapeHTML(article.title)}</strong><small>${escapeHTML(article.source)} · ${escapeHTML(article.category || 'Autres')}</small></button>` : '');
  }
  function renderDiscoverDossiers() {
    const records = memoryRecords(), now = Date.now();
    const back = NexusDecouverte.retour(records, now);
    fill('#backBrief', back.length ? 'x' : '');
    $('#backList').innerHTML = back.map(({ record, days }) => dossierRow(record, `de retour après ${plural(days, 'jour')}`)).join('');
    const { abroad, french } = NexusDecouverte.ailleurs(records);
    const group = (title, list) => list.length ? `<h3>${title}</h3>${list.map(record => dossierRow(record, [...new Set((record.articles || []).map(item => item.source))].join(' · '))).join('')}` : '';
    fill('#elsewhereBrief', abroad.length || french.length ? 'x' : '');
    $('#elsewhereList').innerHTML = group('Aucun article français rapproché', abroad) + group('Aucun article étranger rapproché', french);
    const quiet = NexusDecouverte.silence(records, now);
    fill('#quietBrief', quiet.length ? 'x' : '');
    $('#quietList').innerHTML = quiet.map(({ record, days }) => dossierRow(record, `depuis ${plural(days, 'jour')} · ${plural(Number(record.source_count || 0), 'média')}`)).join('');
    renderPastSearch();
  }
  function renderPastSearch() {
    const query = $('#pastSearch').value.trim();
    const found = NexusDecouverte.recherche(memoryRecords(), query);
    $('#pastResults').innerHTML = query.length < 2 ? '' : found.length ? found.map(record => dossierRow(record, `dernier signal ${formatDate(record.last_seen)}`)).join('') : '<p class="notice">Aucun dossier trouvé dans l’historique gardé.</p>';
  }
  function renderFollowed() {
    const wrap = $('#followedWrap');
    const records = followed.map(id => memoryRecords().find(item => item.stable_id === id)).filter(Boolean);
    wrap.hidden = !records.length;
    wrap.innerHTML = records.length ? '<div class="section-head"><h2>Vos dossiers suivis</h2></div>' + records.map(record => { const fresh = newSince(record); return `<button class="followed-row" type="button" data-dossier="${escapeHTML(record.stable_id)}"><strong>${escapeHTML(record.title || 'Événement sans titre')}</strong><small>${fresh ? `${fresh} nouveau${fresh > 1 ? 'x' : ''} · ` : ''}dernier signal ${escapeHTML(formatDate(record.last_seen))}</small></button>`; }).join('') : '';
  }
  // Le service worker ne lit pas localStorage : on lui laisse les dossiers suivis et les liens déjà connus.
  async function syncFollowed() {
    if (!('caches' in window)) return;
    try {
      const known = {};
      followed.forEach(id => { const record = memoryRecords().find(item => item.stable_id === id); known[id] = record ? [...(record.articles || []).map(item => item.link), ...(hiddenLinks[id] || [])] : null; });
      const meta = await caches.open('meta-nexus');
      await meta.put(new URL('followed', location.href).href, new Response(JSON.stringify(known)));
    } catch (_) { /* Sans cache disponible, pas d'alerte de suivi. */ }
  }
  let linkedDossier = new URLSearchParams(location.search).get('dossier');
  function openLinkedDossier() {
    if (!linkedDossier || !memoryRecords().some(item => item.stable_id === linkedDossier)) return;
    const id = linkedDossier; linkedDossier = null;
    history.replaceState(history.state, '', location.pathname);
    openDossier(id);
  }
  function openDossier(id) {
    if (!memoryRecords().some(item => item.stable_id === id)) return;
    if ($('#readerBackdrop').classList.contains('open')) {
      // Depuis un article : on referme le lecteur et le dossier prend sa place dans l'historique.
      hideReader(); history.replaceState({ page: activePage, dossier: id }, '');
    } else history.pushState({ page: activePage, dossier: id }, '');
    showDossier(id);
  }
  function showDossier(id) {
    fixingDossier = false; currentDossier = id; trackDossier(id); renderDossier();
    $('#dossierBackdrop').classList.add('open'); document.body.style.overflow = 'hidden';
    $('#dossierPanel').scrollTop = 0; $('#dossierPanel').focus();
  }
  function hideDossier() {
    $('#dossierBackdrop').classList.remove('open'); currentDossier = null; document.body.style.overflow = '';
  }
  function closeDossier() {
    hideDossier();
    if (history.state?.dossier) history.back();
  }
  function toggleFollow(id) {
    followed = followed.includes(id) ? followed.filter(item => item !== id) : [id, ...followed].slice(0, 30);
    writeJSON(FOLLOW_KEY, followed); renderDossier(); renderFollowed(); syncFollowed();
    toast(followed.includes(id) ? 'Dossier suivi : il apparaît sur l’accueil.' : 'Dossier retiré du suivi.');
  }
  function memoryCard(event) {
    const snapshots = Array.isArray(event.snapshots) ? event.snapshots.slice(-8).reverse() : [];
    const items = Array.isArray(event.articles) ? event.articles.slice(-4).reverse() : [];
    const links = items.map(item => { const url = safeURL(item.link); return url ? `<a href="${escapeHTML(url)}" target="_blank" rel="noopener noreferrer">${escapeHTML(item.title || 'Ouvrir la publication')} · ${escapeHTML(item.source || 'Source')} ↗</a>` : ''; }).join('');
    const timeline = snapshots.map(item => {
      const additions = Number(item.new_article_count || 0); const sources = Array.isArray(item.new_sources) ? item.new_sources : [];
      return `<li><strong>${escapeHTML(formatDate(item.observed_at))}</strong> — ${escapeHTML(item.title || 'Mise à jour')}<br>${additions ? `${additions} nouvel article${additions > 1 ? 's' : ''}` : 'Point de suivi'}${sources.length ? ` · nouveaux médias : ${escapeHTML(sources.join(', '))}` : ''}</li>`;
    }).join('');
    return `<article class="memory-card surface"><div class="memory-top"><span class="tag">${escapeHTML(event.category || 'Autres')}</span><span class="memory-status">${event.status === 'active' ? 'EN SUIVI' : 'EN VEILLE'}</span></div><h3>${escapeHTML(event.title || 'Événement sans titre')}</h3><p class="memory-meta">Repéré le ${escapeHTML(formatDate(event.tracked_since || event.first_seen))} · Dernier signal ${escapeHTML(formatDate(event.last_seen))}</p><p class="memory-meta">${Number(event.total_articles_seen || 0)} articles conservés · ${Number(event.source_count || 0)} médias${event.sources?.length ? ` · ${escapeHTML(event.sources.slice(0,8).join(' · '))}` : ''}</p>${links ? `<div class="memory-links">${links}</div>` : ''}${timeline ? `<details class="memory-history"><summary>Historique : ${snapshots.length} observation${snapshots.length > 1 ? 's' : ''}</summary><ol>${timeline}</ol></details>` : ''}${dossierButton(event)}</article>`;
  }
  function renderMemory(data = memoryData) {
    const records = Array.isArray(data?.events) ? data.events : [];
    const dormant = records.filter(item => item.status !== 'active');
    $('#memoryUpdated').textContent = data?.updated_at ? `Mis à jour · ${formatDate(data.updated_at)}` : 'Date inconnue';
    $('#memoryEvents').innerHTML = dormant.length ? dormant.slice(0,20).map(memoryCard).join('') : '<div class="surface empty">Aucun dossier passé pour le moment.</div>';
  }
  async function loadMemory() {
    if (memoryRequest) return memoryRequest;
    if (memoryLoadedAt && Date.now() - memoryLoadedAt < 60000) { renderMemory(memoryData); return Promise.resolve(); }
    memoryRequest = fetch(URLS.memory + '?t=' + Date.now(), { cache:'no-store' }).then(response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json();
    }).then(data => {
      if (!data || !Array.isArray(data.events)) throw new Error('Format de mémoire invalide');
      memoryData = data; memoryLoadedAt = Date.now(); writeJSON(KEYS.memory, data); renderMemory(data); renderWeek(); renderFollowed(); renderDiscoverHome(); renderDiscoverDossiers(); syncFollowed(); openLinkedDossier();
    }).catch(error => {
      renderMemory(memoryData);
      $('#memoryEvents').insertAdjacentHTML('afterbegin', `<div class="notice">Mémoire distante indisponible : ${escapeHTML(error.message)}. Les données locales éventuellement conservées restent affichées.</div>`);
    }).finally(() => { memoryRequest = null; });
    return memoryRequest;
  }
  // Durée = écart entre la première publication réunie et le dernier signal observé.
  function weekTop(records, now = Date.now()) {
    return records.map(record => ({ record, span: timestamp(record.last_seen) - timestamp(record.first_seen) }))
      .filter(item => now - timestamp(item.record.last_seen) <= 7 * 86400000 && item.span >= 86400000 && Number(item.record.source_count || 0) > 1)
      .sort((a, b) => b.span - a.span || Number(b.record.source_count || 0) - Number(a.record.source_count || 0)).slice(0, 5);
  }
  function renderWeek() {
    const top = weekTop(memoryRecords());
    $('#weekBrief').hidden = !top.length;
    $('#weekList').innerHTML = top.map(({ record, span }, index) => { const days = Math.round(span / 86400000); return `<button class="followed-row week-row" type="button" data-dossier="${escapeHTML(record.stable_id)}"><strong>${index + 1}. ${escapeHTML(record.title || 'Événement sans titre')}</strong><small>sur ${days} jour${days > 1 ? 's' : ''} · ${Number(record.source_count || 0)} médias</small></button>`; }).join('');
  }
  function renderDossiers() { renderCoverage(); renderWeek(); renderDiscoverDossiers(); renderMemory(memoryData); loadMemory(); }
  function renderSettings() {
    renderPreferences(); renderMediaDirectory(); renderVoices(); updateReminderLink(); renderAlertState();
    const status = readJSON(STATUS_KEY, []);
    const down = Array.isArray(status) ? status.filter(item => !item.ok) : [];
    $('#sourceStatus').innerHTML = !Array.isArray(status) || !status.length ? '<p class="notice">L’état des sources apparaîtra après la prochaine collecte.</p>'
      : `<p class="notice">${status.length - down.length} flux sur ${status.length} ont répondu à la dernière collecte.</p>` + down.map(item => `<p class="source-down">⚠ ${escapeHTML(item.source)} · ${escapeHTML(item.category)} : pas de réponse</p>`).join('');
  }
  const VOICE_KEY = 'nexusVoiceV1';
  const frenchVoices = () => ('speechSynthesis' in window ? speechSynthesis.getVoices() : []).filter(voice => /^fr/i.test(voice.lang));
  function renderVoices() {
    const chosen = readJSON(VOICE_KEY, ''); const voices = frenchVoices();
    $('#voiceSelect').innerHTML = '<option value="">Voix du téléphone</option>' + voices.map(voice => `<option value="${escapeHTML(voice.voiceURI)}">${escapeHTML(voice.name)}</option>`).join('');
    $('#voiceSelect').value = voices.some(voice => voice.voiceURI === chosen) ? chosen : '';
    $('#speedSetting').value = String(audioRate);
    $('#voiceTest').disabled = !('speechSynthesis' in window);
  }
  function setSpeed(value) {
    const next = Number(value); if (!Number.isFinite(next) || next < .7 || next > 1.6) return;
    audioRate = next; writeJSON('nexusCleanAudioSpeedV2', audioRate);
    $('#audioSpeed').value = $('#speedSetting').value = String(next);
    if (audioMode && !audioPaused) restartSpeech();
  }
  const chosenVoice = () => frenchVoices().find(voice => voice.voiceURI === readJSON(VOICE_KEY, '')) || null;
  function renderLibrary() {
    $$('[data-library-tab]').forEach(button => {
      const selected = button.dataset.libraryTab === libraryTab;
      button.setAttribute('aria-selected', String(selected)); button.tabIndex = selected ? 0 : -1;
    });
    const items = getSavedList(libraryTab);
    $('#libraryStories').innerHTML = items.length ? items.map(storyCard).join('') : `<div class="surface empty">${libraryTab === 'saved' ? 'Vous n’avez pas encore enregistré d’article.' : libraryTab === 'later' ? 'Votre liste « À lire plus tard » est vide.' : 'Votre historique de lecture est vide.'}</div>`;
    $('#library-panel').setAttribute('aria-labelledby', `library-tab-${libraryTab}`);
  }
  function renderPreferences() {
    const topics = [...new Set([...CATEGORIES, ...articles.map(item => item.category).filter(Boolean)])];
    const sources = [...new Set(articles.map(item => item.source).filter(Boolean))].sort((a,b) => a.localeCompare(b,'fr'));
    $('#topicPreferences').innerHTML = topics.map(topic => `<button class="pref-chip" type="button" data-topic-preference="${escapeHTML(topic)}" aria-pressed="${settings.topics.includes(topic)}">${escapeHTML(topic)}</button>`).join('') || '<span class="notice">Aucun thème disponible.</span>';
    $('#sourcePreferences').innerHTML = sources.map(source => `<button class="pref-chip" type="button" data-source-preference="${escapeHTML(source)}" aria-pressed="${settings.sources.includes(source)}">${escapeHTML(source)}</button>`).join('') || '<span class="notice">Aucun média disponible.</span>';
  }
  function renderAll() {
    renderHome(); renderNews(); renderPreferences();
    if (activePage === 'dossiers') renderDossiers();
    if (activePage === 'library') renderLibrary();
    if (activePage === 'studio') renderSettings();
  }
  function transition(update) {
    const still = settings.motion === 'off' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!still && document.startViewTransition) return document.startViewTransition(update);
    update(); return null;
  }
  let turningPage = false;
  // La page apparaît comme une encre qui se fixe, puis ses blocs arrivent l'un après l'autre.
  function cascade(section) {
    if (!section || !canAnimate()) return;
    const blocks = node => [...node.children].flatMap(child => {
      const box = child.getBoundingClientRect();
      if (!box.height || box.top > window.innerHeight) return [];
      return box.height > window.innerHeight * .45 && child.children.length > 1 && !child.matches('.story, .briefing-lead, .coverage-card') ? blocks(child) : [child];
    });
    section.animate([{ opacity: 0, filter: 'blur(3px)' }, { opacity: 1, filter: 'blur(0)' }], { duration: 420, easing: 'ease-out' });
    blocks(section).slice(0, 9).forEach((node, index) => node.animate([{ opacity: 0, transform: 'translateY(18px)' }, { opacity: 1, transform: 'none' }], { duration: 340, delay: 90 + index * 80, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'backwards' }));
  }
  function navigate(page, record = true) {
    if (!['home','dossiers','news','library','studio'].includes(page)) page = 'home';
    if (record && page !== activePage) history.pushState({ page }, '');
    const changed = page !== activePage;
    activePage = page;
    const show = () => {
      $$('.page').forEach(section => section.classList.toggle('active', section.id === `page-${page}`));
      $$('.nav-button').forEach(button => {
        const selected = button.dataset.page === page;
        if (selected) button.setAttribute('aria-current','page'); else button.removeAttribute('aria-current');
      });
      if (page === 'home') renderDiscoverHome();
      if (page === 'dossiers') renderDossiers();
      if (page === 'library') renderLibrary();
      if (page === 'studio') renderSettings();
      if (page === 'news') setTimeout(showSwipeDemo, 500);
      window.scrollTo({ top:0, behavior:'instant' });
    };
    if (!changed) { show(); return; }
    playPaper('turn');
    turningPage = true; show(); cascade($(`#page-${page}`));
    setTimeout(() => { turningPage = false; });
  }

  function openReader(id) {
    const article = articleById(id); if (!article) return;
    if (!$('#readerBackdrop').classList.contains('open')) previousFocus = document.activeElement;
    currentArticle = article; showingOriginal = false;
    playPaper('open');
    if (!history.state?.reader) history.pushState({ page: activePage, reader: true, dossier: currentDossier }, '');
    rememberArticle(article);
    $('#readerCategory').textContent = article.category || 'ARTICLE';
    $('#readerMeta').textContent = `${article.source || 'Source inconnue'} · ${formatDate(article.date)}`;
    $('#readerTitle').textContent = article.title;
    if (isTranslated(article)) $('#readerMeta').textContent += ' · Traduction automatique';
    $('#readerDescription').textContent = articleSummary(article);
    const media = $('#readerMedia'); let mediaHTML = '';
    const videoUrl = mediaURL(article.videoUrl), audioUrl = mediaURL(article.audioUrl), mediaLink = mediaURL(article.mediaUrl), imageUrl = mediaURL(article.imageUrl);
    if (videoUrl) mediaHTML += `<video controls preload="none" playsinline src="${escapeHTML(videoUrl)}">Votre navigateur ne prend pas en charge la vidéo.</video>`;
    if (audioUrl) mediaHTML += `<audio controls preload="none" src="${escapeHTML(audioUrl)}">Votre navigateur ne prend pas en charge l’audio.</audio>`;
    if (mediaLink && !audioUrl && !videoUrl) mediaHTML += `<a href="${escapeHTML(mediaLink)}" target="_blank" rel="noopener noreferrer">Ouvrir le média fourni ↗</a>`;
    media.innerHTML = mediaHTML; media.hidden = !mediaHTML;
    $('#readerImage').hidden = !imageUrl;
    if (imageUrl) $('#readerImage').src = imageUrl; else $('#readerImage').removeAttribute('src');
    const originalAvailable = (article.originalTitle && article.originalTitle !== article.title) || (article.originalDescription && article.originalDescription !== article.description);
    $('#readerOriginal').hidden = !originalAvailable; $('#readerOriginal').textContent = 'Voir l’original';
    $('#originalLink').href = safeURL(article.link) || '#'; $('#originalLink').hidden = !safeURL(article.link);
    $('#readerMore').open = false; $('#readerBackdrop').classList.add('open'); document.body.style.overflow = 'hidden';
    renderRelated(article);
    updateReaderActions(); renderAll(); $('#readerPanel').focus(); $('#readerPanel').scrollTop = 0;
  }
  function renderRelated(article) {
    const box = $('#readerRelated');
    const others = (eventByLink().get(article.link)?.articles || []).filter(item => safeURL(item.link) && safeURL(item.link) !== article.link);
    box.hidden = !others.length;
    box.innerHTML = others.length ? '<h3>Même sujet ailleurs</h3><p class="notice">Rapprochement automatique, à vérifier.</p>' + others.slice(0,5).map(item => `<button class="coverage-article" type="button" data-open-link="${escapeHTML(item.link)}"><strong>${escapeHTML(item.title || 'Ouvrir la publication')}</strong><small>${escapeHTML(item.source || 'Source inconnue')}</small></button>`).join('') + dossierButton(dossierForLink(article.link)) : '';
  }
  function toggleOriginal() {
    if (!currentArticle) return;
    showingOriginal = !showingOriginal;
    $('#readerTitle').textContent = showingOriginal ? (currentArticle.originalTitle || currentArticle.title) : currentArticle.title;
    $('#readerDescription').textContent = showingOriginal ? (currentArticle.originalDescription || articleSummary(currentArticle)) : articleSummary(currentArticle);
    $('#readerOriginal').textContent = showingOriginal ? 'Voir la traduction' : 'Voir l’original';
    $('#readerMeta').textContent = `${currentArticle.source || 'Source inconnue'} · ${formatDate(currentArticle.date)} · ${showingOriginal ? 'Texte original' : 'Traduction automatique'}`;
  }
  function closeReader() {
    hideReader();
    if (history.state?.reader) history.back();
  }
  function hideReader() {
    if (audioMode === 'article') stopAudio(); $('#readerBackdrop').classList.remove('open'); document.body.style.overflow = $('#dossierBackdrop').classList.contains('open') ? 'hidden' : ''; currentArticle = null;
    if (previousFocus && typeof previousFocus.focus === 'function') previousFocus.focus();
  }
  function updateReaderActions() {
    if (!currentArticle) return;
    $('#readerFavorite').textContent = isSaved(currentArticle.id) ? '★ Enregistré' : '☆ Enregistrer';
    $('#readerLater').textContent = isLater(currentArticle.id) ? '✓ Dans À lire' : '＋ À lire plus tard';
    $('#readerReadState').textContent = isRead(currentArticle.id) ? 'Marquer comme non lu' : 'Marquer comme lu';
    $('#speakButton').textContent = audioMode === 'article' ? 'Lecture en cours' : 'Écouter le résumé';
  }

  function setAudioUI(state, label = '') {
    const active = Boolean(audioMode); $('#audioDock').hidden = !active;
    $('#audioDockState').textContent = state === 'paused' ? 'EN PAUSE' : state === 'playing' ? 'EN COURS' : 'PRÊT';
    $('#audioToggle').textContent = state === 'paused' ? '▶' : 'Ⅱ';
    $('#audioToggle').setAttribute('aria-label', state === 'paused' ? 'Reprendre' : 'Mettre en pause');
    $('#audioPrevious').disabled = !audioQueue.length || audioIndex <= 0;
    $('#audioNext').disabled = !audioQueue.length || audioIndex >= audioQueue.length - 1;
    $('#audioDockTitle').textContent = audioQueue[audioIndex]?.title || 'Aucune lecture en cours';
    $('#audioDockMeta').textContent = audioQueue[audioIndex] ? `${audioQueue[audioIndex].source} · ${audioIndex + 1}/${audioQueue.length}` : 'Briefing quotidien';
    if (audioMode === 'briefing') {
      $('#briefingPlay').hidden = state === 'playing' || state === 'paused';
      $('#briefingPause').hidden = !active;
      $('#briefingPause').textContent = state === 'paused' ? 'Reprendre' : 'Pause';
      $('#briefingStop').hidden = !active;
      $('#briefingStatus').textContent = label || (state === 'paused' ? 'Lecture en pause' : state === 'playing' ? 'Lecture en cours' : '');
    }
    if (audioMode === 'article' && currentArticle) $('#speakButton').textContent = state === 'playing' ? 'Lecture en cours' : 'Écouter le résumé';
  }
  function updateMediaSession() {
    if (!('mediaSession' in navigator) || !audioQueue[audioIndex] || !('MediaMetadata' in window)) return;
    try {
      const item = audioQueue[audioIndex];
      navigator.mediaSession.metadata = new MediaMetadata({ title:item.title, artist:item.source || 'NEXUS', album:audioMode === 'briefing' ? 'Briefing quotidien' : 'Résumé d’article' });
      navigator.mediaSession.playbackState = audioPaused ? 'paused' : 'playing';
      navigator.mediaSession.setActionHandler('play', () => { if (audioMode && audioPaused) pauseAudio(); });
      navigator.mediaSession.setActionHandler('pause', () => { if (audioMode && !audioPaused) pauseAudio(); });
      navigator.mediaSession.setActionHandler('previoustrack', () => skipAudio(-1));
      navigator.mediaSession.setActionHandler('nexttrack', () => skipAudio(1));
    } catch (_) { /* Media Session is optional. */ }
  }
  function stopAudio() {
    const previousMode = audioMode; audioToken++; audioMode = ''; audioPaused = false; audioQueue = []; audioIndex = 0; audioChunk = 0;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    if ('mediaSession' in navigator) { try { navigator.mediaSession.playbackState = 'none'; navigator.mediaSession.metadata = null; } catch (_) {} }
    $('#audioDock').hidden = true; $('#briefingPlay').hidden = false; $('#briefingPause').hidden = true; $('#briefingStop').hidden = true;
    $('#briefingPause').textContent = 'Pause'; $('#briefingStatus').textContent = '';
    if (previousMode === 'article') $('#speakButton').textContent = 'Écouter le résumé';
  }
  function splitSpeech(text, max = 180) {
    const chunks = [];
    for (const sentence of String(text).match(/[^.!?…]+[.!?…]*\s*/g) || [String(text)]) {
      let current = '';
      for (const word of sentence.trim().split(/\s+/)) {
        if (current && current.length + word.length + 1 > max) { chunks.push(current); current = word; }
        else current = current ? `${current} ${word}` : word;
      }
      if (current) chunks.push(current);
    }
    return chunks;
  }
  function speakNext(token) {
    if (token !== audioToken) return;
    if (audioIndex >= audioQueue.length) {
      const finishedBriefing = audioMode === 'briefing'; stopAudio();
      if (finishedBriefing) $('#briefingStatus').textContent = 'Briefing terminé.';
      return;
    }
    const item = audioQueue[audioIndex]; const utterance = new SpeechSynthesisUtterance(item.chunks[audioChunk]);
    currentUtterance = utterance;
    utterance.lang = 'fr-FR'; utterance.rate = audioRate; const voice = chosenVoice(); if (voice) utterance.voice = voice;
    utterance.onstart = () => { if (token === audioToken) { setAudioUI('playing', `Lecture · ${audioIndex + 1}/${audioQueue.length} — ${item.source}`); updateMediaSession(); } };
    utterance.onend = () => {
      if (token !== audioToken || audioPaused) return;
      audioChunk++;
      if (audioChunk >= item.chunks.length) { audioChunk = 0; audioIndex++; }
      speakNext(token);
    };
    utterance.onerror = event => {
      if (token !== audioToken || ['canceled','interrupted'].includes(event.error)) return;
      const failedMode = audioMode; stopAudio();
      const message = 'La synthèse vocale a rencontré un problème. Vérifiez le moteur vocal de votre appareil.';
      if (failedMode === 'briefing') $('#briefingStatus').textContent = message; toast(message);
    };
    window.speechSynthesis.speak(utterance);
  }
  function startAudio(items, mode) {
    if (!('speechSynthesis' in window)) { toast('Lecture audio non prise en charge par ce navigateur.'); return; }
    if (!items.length) { toast('Aucun contenu à lire.'); return; }
    stopAudio(); audioMode = mode;
    audioQueue = items.map(item => {
      const summary = articleSummary(item);
      const text = [item.title, item.source ? `Source : ${item.source}` : '', summary !== 'Ce média n’a pas transmis de résumé dans le flux NEXUS.' ? summary : ''].filter(Boolean).join('. ');
      return { title:item.title, source:item.source || 'Article', text, chunks:splitSpeech(text) };
    }).filter(item => item.text.trim());
    audioIndex = 0; audioChunk = 0; audioPaused = false;
    if (!audioQueue.length) { stopAudio(); return; }
    const token = ++audioToken; setAudioUI('playing','Préparation de la lecture…'); speakNext(token);
  }
  function restartSpeech() {
    const token = ++audioToken; window.speechSynthesis.cancel(); speakNext(token);
  }
  function pauseAudio() {
    if (!('speechSynthesis' in window) || !audioMode) return;
    // Sur Android, pause() interrompt la lecture : on coupe puis on reprend à la phrase en cours.
    if (audioPaused) { audioPaused = false; setAudioUI('playing', `Lecture · ${audioIndex + 1}/${audioQueue.length}`); restartSpeech(); }
    else { audioPaused = true; audioToken++; window.speechSynthesis.cancel(); setAudioUI('paused', 'Lecture en pause · reprise à la phrase en cours'); }
    updateMediaSession();
  }
  function skipAudio(direction) {
    if (!audioMode || !audioQueue.length) return;
    const next = audioIndex + direction; if (next < 0 || next >= audioQueue.length) return;
    audioIndex = next; audioChunk = 0; audioPaused = false;
    setAudioUI('playing'); restartSpeech();
  }
  function startBriefing() { startAudio(briefingArticles(),'briefing'); }
  function speakArticle() { if (currentArticle) startAudio([currentArticle],'article'); }

  /* Couleur d'accent utilisée en texte : assombrie ou éclaircie jusqu'à 4,5:1 sur le fond. */
  function readableAccent(rgb, mode) {
    const lum = color => color.map(value => { const c = value / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; }).reduce((sum, c, i) => sum + c * [.2126, .7152, .0722][i], 0);
    const back = lum(mode === 'light' ? [226, 231, 225] : [34, 40, 36]);
    const toward = mode === 'light' ? 0 : 255;
    let color = rgb.slice();
    for (let step = 0; step < 40; step++) {
      const front = lum(color);
      if ((Math.max(front, back) + .05) / (Math.min(front, back) + .05) >= 4.5) break;
      color = color.map(value => Math.round(value + (toward - value) * .08));
    }
    return `rgb(${color.join(',')})`;
  }
  function applySettings() {
    const root = document.documentElement;
    const mode = settings.mode === 'auto' ? (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark') : settings.mode;
    root.dataset.mode = mode === 'light' ? 'light' : 'dark';
    root.dataset.intensity = 'balanced'; root.dataset.density = 'comfortable'; root.dataset.cards = 'mat';
    root.dataset.motion = settings.motion === 'off' ? 'off' : 'subtle';
    const fontSize = Math.max(14, Math.min(18, Number(settings.fontSize) || 15));
    root.style.setProperty('--type-scale', String(fontSize / 15));
    root.style.setProperty('--page-gutter', '16px');
    root.style.setProperty('--shell-width', '980px');
    const palette = PALETTES[settings.palette] ? settings.palette : 'monolithe';
    root.dataset.palette = palette;
    const custom = /^#[0-9a-f]{6}$/i.test(settings.customAccent) ? settings.customAccent : '';
    const accent = custom || PALETTES[palette][root.dataset.mode === 'light' ? 1 : 0];
    const effects = fx(); root.dataset.press = effects.press ? 'on' : 'off'; root.dataset.glow = effects.glow ? 'on' : 'off';
    root.style.setProperty('--accent', accent);
    const rgb = accent.match(/[0-9a-f]{2}/gi).map(value => parseInt(value,16));
    root.style.setProperty('--accent-rgb', rgb.join(','));
    root.style.setProperty('--accent-2', custom ? `color-mix(in srgb, ${accent} 72%, ${root.dataset.mode === 'light' ? '#000' : '#fff'})` : SECOND[palette][root.dataset.mode === 'light' ? 1 : 0]);
    root.dataset.ambient = effects.ambient ? 'on' : 'off';
    root.dataset.style = settings.style === 'archi' ? 'archi' : 'organic';
    if (root.dataset.style === 'archi') root.style.setProperty('--accent-2', accent);
    $$('[data-style-choice]').forEach(button => { const on = button.dataset.styleChoice === root.dataset.style; button.classList.toggle('active', on); button.setAttribute('aria-pressed', String(on)); });
    const luminance = rgb.map(value => { const channel = value / 255; return channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4; });
    const perceived = .2126 * luminance[0] + .7152 * luminance[1] + .0722 * luminance[2];
    root.style.setProperty('--accent-ink', perceived > .2 ? '#101513' : '#ffffff');
    root.style.setProperty('--accent-text', readableAccent(rgb, root.dataset.mode));
    $('#fontSizeRange').value = String(fontSize); $('#fontSizeValue').textContent = `${fontSize} px`;
    $('#motionSelect').value = settings.motion || 'subtle';
    $('#accentColor').value = accent;
    $$('[data-palette-choice]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.paletteChoice === palette)));
    $$('[data-fx]').forEach(input => { input.checked = Boolean(effects[input.dataset.fx]); });
    $('[data-fx="haptic"]').disabled = !navigator.vibrate;
    updateScrollEffects();
    $('#modeChoices').querySelectorAll('[data-mode]').forEach(button => button.classList.toggle('active', button.dataset.mode === (settings.mode === 'auto' ? 'auto' : root.dataset.mode)));
    writeJSON(KEYS.settings, settings);
  }
  let lastScrollY = 0;
  function updateScrollEffects() {
    const effects = fx(); const max = document.documentElement.scrollHeight - window.innerHeight;
    $('#readProgress').style.transform = `scaleX(${effects.progress && max > 0 ? Math.min(1, window.scrollY / max) : 0})`;
    $('#toTop').hidden = !(effects.top && window.scrollY > 600 && window.scrollY < lastScrollY);
    lastScrollY = window.scrollY;
  }
  /* Bruits de journal : du souffle filtré, calculé sur place. */
  let soundContext = null;
  const soundBuffers = {};
  function paperSamples(kind, rate) {
    const length = Math.round(rate * ({ turn: .35, open: .22, stamp: .13 }[kind]));
    const data = new Float32Array(length);
    let low = 0, grain = 1;
    for (let i = 0; i < length; i++) {
      const t = i / length, white = Math.random() * 2 - 1;
      if (kind === 'stamp') { low += (white - low) * .06; data[i] = low * 2.4 * Math.exp(-t * 7) * Math.min(1, t * 60); continue; }
      if (i % Math.round(rate * .004) === 0) grain = .35 + Math.random() * .65;
      low += (white - low) * (.12 + .3 * t);
      const swell = Math.sin(Math.PI * Math.min(1, t * 1.08)) ** 1.6;
      const snap = kind === 'turn' && t > .72 && t < .86 ? 1.7 : 1;
      data[i] = (white - low) * .5 * swell * grain * snap;
    }
    return data;
  }
  function playPaper(kind) {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!fx().sound || !Context || audioMode || (navigator.userActivation && !navigator.userActivation.hasBeenActive)) return;
    try {
      soundContext ||= new Context();
      if (soundContext.state === 'suspended') soundContext.resume();
      if (!soundBuffers[kind]) {
        const samples = paperSamples(kind, soundContext.sampleRate);
        soundBuffers[kind] = soundContext.createBuffer(1, samples.length, soundContext.sampleRate);
        soundBuffers[kind].getChannelData(0).set(samples);
      }
      const source = soundContext.createBufferSource(), gain = soundContext.createGain();
      source.buffer = soundBuffers[kind];
      source.playbackRate.value = .92 + Math.random() * .16;
      gain.gain.value = kind === 'stamp' ? .38 : .2;
      source.connect(gain).connect(soundContext.destination);
      source.start();
    } catch (error) { /* son indisponible : la page reste utilisable */ }
  }
  const stillness = () => settings.motion === 'off' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const calendarTime = () => /^\d\d:\d\d$/.test($('#reminderTime').value) ? $('#reminderTime').value : '07:00';
  function reminderStart() {
    const [hour, minute] = calendarTime().split(':').map(Number);
    const start = new Date(); start.setHours(hour, minute, 0, 0); if (start <= new Date()) start.setDate(start.getDate() + 1);
    const end = new Date(start.getTime() + 600000);
    const stamp = date => [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(n => String(n).padStart(2, '0')).join('') + 'T' + [date.getHours(), date.getMinutes(), 0].map(n => String(n).padStart(2, '0')).join('');
    return [stamp(start), stamp(end)];
  }
  const appAddress = () => location.href.split(/[?#]/)[0];
  function updateReminderLink() {
    const query = new URLSearchParams({ action:'TEMPLATE', text:'Lire NEXUS', details:`Votre journal : ${appAddress()}`, dates:reminderStart().join('/'), recur:'RRULE:FREQ=DAILY', ctz:Intl.DateTimeFormat().resolvedOptions().timeZone });
    $('#reminderGoogle').href = 'https://calendar.google.com/calendar/render?' + query;
  }
  function downloadReminder() {
    const [start, end] = reminderStart();
    const lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//NEXUS//FR','BEGIN:VEVENT',`UID:nexus-rappel-${Date.now()}`,`DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d{3}/g,'')}`,`DTSTART:${start}`,`DTEND:${end}`,'RRULE:FREQ=DAILY','SUMMARY:Lire NEXUS',`DESCRIPTION:${appAddress()}`,'BEGIN:VALARM','TRIGGER:PT0M','ACTION:DISPLAY','DESCRIPTION:Lire NEXUS','END:VALARM','END:VEVENT','END:VCALENDAR'];
    const url = URL.createObjectURL(new Blob([lines.join('\r\n')], { type:'text/calendar' }));
    const link = document.createElement('a'); link.href = url; link.download = 'nexus-rappel.ics'; document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
  }
  async function allowNotifications() {
    if (!('serviceWorker' in navigator) || !('Notification' in window)) { $('#notifStatus').textContent = 'Ce navigateur ne prend pas en charge les notifications.'; return null; }
    if (await Notification.requestPermission() !== 'granted') { $('#notifStatus').textContent = 'Autorisation refusée. Modifiez-la dans les réglages du téléphone.'; return null; }
    return navigator.serviceWorker.ready;
  }
  async function toggleAutoAlert() {
    try {
      const registration = await allowNotifications(); if (!registration) return;
      if (!registration.periodicSync) { $('#notifStatus').textContent = 'Alerte automatique impossible ici. Utilisez le rappel à heure fixe.'; return; }
      const active = (await registration.periodicSync.getTags()).includes('nexus-morning');
      if (active) await registration.periodicSync.unregister('nexus-morning');
      else await registration.periodicSync.register('nexus-morning', { minInterval: 12 * 3600000 });
      await renderAlertState();
    } catch (_) { $('#notifStatus').textContent = 'Android refuse pour l’instant : installez NEXUS sur l’écran d’accueil avec Chrome, ou utilisez le rappel à heure fixe.'; }
  }
  async function renderAlertState() {
    try {
      const registration = await navigator.serviceWorker?.getRegistration();
      const active = Boolean(registration?.periodicSync) && (await registration.periodicSync.getTags()).includes('nexus-morning');
      $('#autoAlert').textContent = active ? 'Désactiver l’alerte' : 'Activer l’alerte';
      if (active) $('#notifStatus').textContent = 'Alerte automatique activée.';
      else if ($('#notifStatus').textContent === 'Alerte automatique activée.') $('#notifStatus').textContent = '';
    } catch (_) { /* L'état reste inconnu : le bouton propose l'activation. */ }
  }
  function setPreference(kind, value) {
    const key = kind === 'topic' ? 'topics' : 'sources';
    settings[key] = settings[key].includes(value) ? settings[key].filter(item => item !== value) : [...settings[key], value];
    writeJSON(KEYS.settings, settings); renderPreferences(); renderHome();
  }
  function exportData() {
    const data = { version:1, exportedAt:new Date().toISOString(), favorites, later, readIds, readHistory, savedSnapshots, laterSnapshots, settings, profiles, followed, hiddenLinks };
    const blob = new Blob([JSON.stringify(data,null,2)], { type:'application/json' });
    const url = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = url; link.download = `nexus-sauvegarde-${new Date().toISOString().slice(0,10)}.json`;
    document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url); $('#backupStatus').textContent = 'Sauvegarde exportée sur cet appareil.';
  }
  async function importData(file) {
    try {
      const data = JSON.parse(await file.text());
      if (!data || typeof data !== 'object') throw new Error('Fichier invalide');
      favorites = Array.isArray(data.favorites) ? data.favorites : [];
      later = Array.isArray(data.later) ? data.later : [];
      readIds = Array.isArray(data.readIds) ? data.readIds : [];
      readHistory = Array.isArray(data.readHistory) ? data.readHistory : [];
      savedSnapshots = Array.isArray(data.savedSnapshots) ? data.savedSnapshots : [];
      laterSnapshots = Array.isArray(data.laterSnapshots) ? data.laterSnapshots : [];
      settings = { ...DEFAULT_SETTINGS, ...(data.settings || {}) };
      settings.topics = Array.isArray(settings.topics) ? settings.topics : [];
      settings.sources = Array.isArray(settings.sources) ? settings.sources : [];
      profiles = Array.isArray(data.profiles) ? data.profiles : [];
      if (Array.isArray(data.followed)) { followed = data.followed; writeJSON(FOLLOW_KEY, followed); }
      if (data.hiddenLinks && typeof data.hiddenLinks === 'object') { hiddenLinks = data.hiddenLinks; writeJSON(HIDDEN_KEY, hiddenLinks); }
      persistLibrary(); writeJSON(KEYS.settings,settings); writeJSON(KEYS.profiles,profiles);
      applySettings(); renderAll(); $('#backupStatus').textContent = 'Sauvegarde restaurée.';
    } catch (error) { $('#backupStatus').textContent = `Impossible de restaurer cette sauvegarde : ${error.message}`; }
  }

  async function fetchJSON(url) {
    const response = await fetch(url + '?t=' + Date.now(), { cache:'no-store' });
    if (!response.ok) throw new Error(`${url} · HTTP ${response.status}`);
    if (url === URLS.news) offline = response.headers.get('X-Nexus-Cache') === '1';
    return response.json();
  }
  async function refreshNews() {
    if (refreshing) return;
    refreshing = true;
    setStatus('Synchronisation'); $('#refreshButton').disabled = true;
    try {
      const [news, events, memory] = await Promise.all([
        fetchJSON(URLS.news), fetchJSON(URLS.events).catch(() => eventsData), fetchJSON(URLS.memory).catch(() => memoryData)
      ]);
      if (!news || !Array.isArray(news.articles)) throw new Error('Format news.json invalide');
      const nextArticles = uniqueArticles(news.articles).slice(0,300);
      if (!nextArticles.length && news.articles.length) throw new Error('Aucun article valide dans news.json');
      articles = nextArticles; eventsData = events || { events:[] }; memoryData = memory || { events:[] };
      writeJSON(KEYS.articles, articles); writeJSON(KEYS.events, eventsData); writeJSON(KEYS.memory, memoryData);
      if (news.updated_at) writeJSON(KEYS.sourceUpdate, news.updated_at);
      if (Array.isArray(news.sources_status)) writeJSON(STATUS_KEY, news.sources_status);
      if (!offline) writeJSON(KEYS.lastUpdate, new Date().toISOString());
      lastCheckAt = Date.now();
    } catch (error) {
      console.warn('NEXUS : synchronisation impossible', error);
      offline = true;
      toast(articles.length ? 'Connexion indisponible : affichage des dernières données enregistrées.' : 'Les actualités ne sont pas disponibles pour le moment.');
    } finally {
      if (refreshing) {
        refreshing = false; $('#refreshButton').disabled = false; renderAll(); syncFollowed(); openLinkedDossier();
      }
    }
  }

  document.addEventListener('click', event => {
    const target = event.target.closest('button, a'); if (!target) return;
    if (target.dataset.compare) { comparing = target.dataset.compare === 'on'; renderDossier(); $(`[data-compare="${target.dataset.compare}"]`)?.focus({ preventScroll:true }); return; }
    if (target.dataset.dossier) { comparing = target.hasAttribute('data-compare-open'); openDossier(target.dataset.dossier); if (comparing) $('.compare-switch')?.scrollIntoView({ block:'start' }); return; }
    if (target.dataset.follow) { toggleFollow(target.dataset.follow); return; }
    if (target.dataset.since) { navigate(target.dataset.since); return; }
    if (target.hasAttribute('data-fix-dossier')) { fixingDossier = !fixingDossier; renderDossier(); $('[data-fix-dossier]')?.focus({ preventScroll:true }); return; }
    if (target.dataset.wrong) { setHidden(target.dataset.wrong); return; }
    if (target.hasAttribute('data-restore-links')) { setHidden(null); return; }
    if (target.dataset.copy) {
      navigator.clipboard.writeText(target.dataset.copy).then(() => { target.textContent = 'Copié ✓'; }).catch(() => toast('Copie impossible sur ce navigateur.'));
      return;
    }
    if (target.dataset.toggleOriginal) {
      const article = articleById(target.dataset.toggleOriginal); const card = target.closest('.story'); if (!article || !card) return;
      const original = target.dataset.shown !== 'original'; target.dataset.shown = original ? 'original' : '';
      card.querySelector('.story-title').textContent = original ? article.originalTitle : article.title;
      card.querySelector('.story-desc').textContent = original && article.originalDescription ? article.originalDescription.slice(0, 600) : articleSummary(article);
      target.textContent = original ? 'Original' : 'Traduit'; target.setAttribute('aria-label', original ? 'Texte original : revenir à la traduction' : 'Traduction automatique : afficher le texte original');
      return;
    }
    if (target.dataset.page) { navigate(target.dataset.page); return; }
    if (target.dataset.go) { navigate(target.dataset.go); return; }
    if (target.dataset.open) { openReader(target.dataset.open); return; }
    if (target.dataset.resumeOpen) { openReader(target.dataset.resumeOpen); return; }
    if (target.hasAttribute('data-resume-dismiss')) { localStorage.removeItem('nexusCleanLastOpenedV1'); renderResume(); return; }
    if (target.dataset.openLink) {
      const link = safeURL(target.dataset.openLink); const article = articles.find(item => item.link === link);
      if (article) openReader(article.id); else if (link) window.open(link,'_blank','noopener,noreferrer');
      return;
    }
    if (target.dataset.openSource) { sourceFilter = target.dataset.openSource; navigate('news'); renderNews(); return; }
    if (target.dataset.favorite) { toggleFavorite(target.dataset.favorite); return; }
    if (target.dataset.later) { toggleLater(target.dataset.later); return; }
    if (target.dataset.category) { activeCategory = target.dataset.category; pageLimit = 14; renderNews(); return; }
    if (target.dataset.libraryTab) { libraryTab = target.dataset.libraryTab; renderLibrary(); target.focus(); return; }
    if (target.dataset.topicPreference) { setPreference('topic', target.dataset.topicPreference); return; }
    if (target.dataset.sourcePreference) { setPreference('source', target.dataset.sourcePreference); return; }
  });
  document.addEventListener('keydown', event => {
    const tab = event.target.closest('[role="tab"]');
    if (tab && (event.key === 'ArrowRight' || event.key === 'ArrowLeft')) {
      const list = [...tab.parentElement.querySelectorAll('[role="tab"]')]; const index = list.indexOf(tab);
      const next = list[(index + (event.key === 'ArrowRight' ? 1 : -1) + list.length) % list.length];
      event.preventDefault(); next.focus(); next.click(); return;
    }
    if (event.key !== 'Escape') return;
    if ($('#readerBackdrop').classList.contains('open')) closeReader(); else if ($('#dossierBackdrop').classList.contains('open')) closeDossier();
  });
  $('#pastSearch').addEventListener('input', renderPastSearch);
  $('#searchInput').addEventListener('input', event => { searchQuery = event.target.value; pageLimit = 14; renderNews(); });
  $('#statusFilter').addEventListener('change', event => { statusFilter = event.target.value; renderNews(); });
  $('#sourceFilter').addEventListener('change', event => { sourceFilter = event.target.value; renderNews(); });
  $('#sortFilter').addEventListener('change', event => { sortFilter = event.target.value; renderNews(); });
  $('#periodFilter').addEventListener('change', event => { periodFilter = event.target.value; renderNews(); });
  $('#loadMoreButton').addEventListener('click', () => { pageLimit += 14; renderNews(); });
  $('#refreshButton').addEventListener('click', refreshNews);
  $('#closeReader').addEventListener('click', closeReader); $('#closeReaderBottom').addEventListener('click', closeReader);
  $('#closeDossier').addEventListener('click', closeDossier);
  $('#dossierBackdrop').addEventListener('click', event => { if (event.target === $('#dossierBackdrop')) closeDossier(); });
  $('#shareButton').hidden = !navigator.share;
  $('#shareButton').addEventListener('click', () => {
    if (currentArticle && navigator.share) navigator.share({ title: currentArticle.title, url: currentArticle.link }).catch(() => {});
  });
  $('#readerBackdrop').addEventListener('click', event => { if (event.target === $('#readerBackdrop')) closeReader(); });
  $('#readerFavorite').addEventListener('click', () => { if (currentArticle) { toggleFavorite(currentArticle.id); updateReaderActions(); } });
  $('#readerLater').addEventListener('click', () => { if (currentArticle) { toggleLater(currentArticle.id); updateReaderActions(); } });
  $('#readerReadState').addEventListener('click', () => { if (currentArticle) { markRead(currentArticle.id, !isRead(currentArticle.id)); renderAll(); updateReaderActions(); } });
  $('#readerOriginal').addEventListener('click', toggleOriginal);
  $('#speakButton').addEventListener('click', speakArticle);
  $('#briefingPlay').addEventListener('click', startBriefing);
  $('#briefingPause').addEventListener('click', pauseAudio);
  $('#briefingStop').addEventListener('click', stopAudio);
  $('#audioToggle').addEventListener('click', pauseAudio);
  $('#audioSpeed').addEventListener('change', event => setSpeed(event.target.value));
  $('#speedSetting').addEventListener('change', event => setSpeed(event.target.value));
  $('#voiceSelect').addEventListener('change', event => writeJSON(VOICE_KEY, event.target.value));
  if ('speechSynthesis' in window) speechSynthesis.addEventListener?.('voiceschanged', renderVoices);
  $('#voiceTest').addEventListener('click', () => {
    stopAudio(); speechSynthesis.cancel();
    const sample = new SpeechSynthesisUtterance('Bonjour, voici la voix de votre briefing NEXUS.');
    sample.lang = 'fr-FR'; sample.rate = audioRate; const voice = chosenVoice(); if (voice) sample.voice = voice;
    speechSynthesis.speak(sample);
  });
  window.matchMedia('(prefers-color-scheme: light)').addEventListener?.('change', () => { if (settings.mode === 'auto') applySettings(); });
  $('#reminderTime').addEventListener('change', updateReminderLink);
  $('#reminderFile').addEventListener('click', downloadReminder);
  $('#autoAlert').addEventListener('click', toggleAutoAlert);
  $('#testAlert').addEventListener('click', async () => {
    const registration = await allowNotifications(); if (!registration) return;
    await registration.showNotification('NEXUS', { body:'Voici à quoi ressemblera l’alerte.', icon:'./icon-192.png', badge:'./icon-192.png', data:{ url:'./' } });
    $('#notifStatus').textContent = 'Notification d’essai envoyée.';
  });
  $('#coverageGroups').addEventListener('toggle', event => { const id = event.target.dataset?.event; if (!id) return; if (event.target.open) openEvents.add(id); else openEvents.delete(id); }, true);
  $('#clearPrefs').addEventListener('click', () => { settings.topics = []; settings.sources = []; writeJSON(KEYS.settings, settings); renderPreferences(); renderHome(); toast('Préférences effacées.'); });
  $('#clearHistory').addEventListener('click', () => {
    if (!confirm('Effacer l’historique de lecture ? Vos articles enregistrés sont conservés.')) return;
    readHistory = []; readIds = []; localStorage.removeItem('nexusCleanLastOpenedV1'); persistLibrary(); renderAll(); toast('Historique effacé.');
  });
  $('#wipeData').addEventListener('click', () => {
    if (!confirm('Tout effacer sur ce téléphone : favoris, historique, réglages et dossiers suivis ? Cette action est définitive.')) return;
    Object.keys(localStorage).filter(key => key.startsWith('nexus')).forEach(key => localStorage.removeItem(key));
    location.reload();
  });
  $('#updateApp').addEventListener('click', async () => {
    if (!navigator.onLine) { toast('Connexion indisponible.'); return; }
    try { await (await navigator.serviceWorker?.getRegistration())?.update(); } catch (_) {}
    location.reload();
  });
  $('#shareApp').addEventListener('click', () => {
    const url = location.href.split(/[?#]/)[0];
    if (navigator.share) navigator.share({ title:'NEXUS', url }).catch(() => {});
    else navigator.clipboard?.writeText(url).then(() => toast('Lien copié.'));
  });
  $('#audioPrevious').addEventListener('click', () => skipAudio(-1));
  $('#audioNext').addEventListener('click', () => skipAudio(1));
  $('#audioClose').addEventListener('click', stopAudio);
  $('#exportDataButton').addEventListener('click', exportData);
  $('#importDataButton').addEventListener('click', () => $('#importDataInput').click());
  $('#importDataInput').addEventListener('change', event => { const file = event.target.files?.[0]; if (file) importData(file); event.target.value = ''; });
  $('#fontSizeRange').addEventListener('input', event => { settings.fontSize = Number(event.target.value); applySettings(); });
  $('#motionSelect').addEventListener('change', event => { settings.motion = event.target.value; applySettings(); });
  $('#styleChoices').addEventListener('click', event => { const button = event.target.closest('[data-style-choice]'); if (!button) return; settings.style = button.dataset.styleChoice; transition(applySettings); });
  $('#modeChoices').addEventListener('click', event => { const button = event.target.closest('[data-mode]'); if (!button) return; settings.mode = button.dataset.mode; applySettings(); });
  $('#paletteChoices').addEventListener('click', event => { const button = event.target.closest('[data-palette-choice]'); if (!button) return; const root = document.documentElement; root.style.setProperty('--px', `${event.clientX}px`); root.style.setProperty('--py', `${event.clientY}px`); const update = () => { settings.palette = button.dataset.paletteChoice; settings.customAccent = ''; applySettings(); }; if (!stillness() && document.startViewTransition) { root.dataset.paint = 'on'; document.startViewTransition(update).finished.finally(() => delete root.dataset.paint); } else update(); });
  $('#accentColor').addEventListener('input', event => { settings.customAccent = event.target.value; applySettings(); });
  $('#accentReset').addEventListener('click', () => { settings.customAccent = ''; applySettings(); });
  $$('[data-fx]').forEach(input => input.addEventListener('change', () => { settings.fx = { ...fx(), [input.dataset.fx]: input.checked }; applySettings(); if (input.dataset.fx === 'haptic' && input.checked) navigator.vibrate?.(30); if (input.dataset.fx === 'sound' && input.checked) playPaper('turn'); }));
  window.addEventListener('scroll', updateScrollEffects, { passive: true });
  $('#toTop').addEventListener('click', () => window.scrollTo({ top: 0, behavior: stillness() ? 'instant' : 'smooth' }));
  document.addEventListener('pointerup', event => {
    const target = event.target.closest?.('button, a.primary-button, a.quiet-button'); if (!target || target.disabled) return;
    const effects = fx();
    if (effects.haptic) navigator.vibrate?.(8);
    if (!effects.press || stillness()) return;
    const dot = document.createElement('span'); dot.className = 'ripple'; dot.style.left = `${event.clientX}px`; dot.style.top = `${event.clientY}px`;
    document.body.appendChild(dot); window.setTimeout(() => dot.remove(), 500);
  }, { passive: true });

  // Image indisponible : on retire le cadre vide.
  document.addEventListener('error', event => {
    const image = event.target;
    if (!(image instanceof HTMLImageElement)) return;
    if (image.classList.contains('story-image')) { image.closest('.story')?.classList.add('no-image'); image.remove(); }
    else if (image.id === 'readerImage') image.hidden = true;
    else if (image.matches('.lead-image, .flip-image')) image.remove();
  }, true);

  window.addEventListener('popstate', event => {
    if ($('#readerBackdrop').classList.contains('open') && !event.state?.reader) hideReader();
    const dossier = event.state?.dossier;
    if (!dossier && $('#dossierBackdrop').classList.contains('open')) hideDossier();
    else if (dossier && !$('#dossierBackdrop').classList.contains('open')) showDossier(dossier);
    const page = event.state?.page || 'home';
    if (page !== activePage) navigate(page, false);
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') { rememberVisit(); return; }
    const stored = Number(readJSON(VISIT_KEY, 0)) || 0;
    if (stored && Date.now() - stored > 30 * 60000) { previousVisit = stored; renderSince(); }
    if (Date.now() - lastCheckAt > 5 * 60000) refreshNews();
  });

  window.addEventListener('pagehide', rememberVisit);

  /* Feuilleter l'essentiel : défilement horizontal natif, fin explicite. */
  const flip = $('#flip'), track = $('#flipTrack');
  let flipPage = 0;
  function turnLeaves() {
    const width = track.clientWidth || 1, position = track.scrollLeft / width, move = !stillness();
    const curl = $('#flipCurl'), slant = 24;
    let fold = null;
    [...track.children].forEach((slide, i) => {
      const offset = i - position, leaf = slide.firstElementChild;
      const turning = move && offset < -.002 && offset > -.998;
      slide.style.zIndex = track.children.length - i;
      // La feuille reste en place et se replie ; la suivante attend dessous.
      leaf.style.transform = move && Math.abs(offset) < .998 && Math.abs(offset) > .002 ? `translateX(${-offset * width}px)` : '';
      if (!turning) { leaf.style.clipPath = ''; return; }
      fold = width + slant - (-offset) * (width + slant + 30);
      leaf.style.clipPath = `polygon(0 0, ${fold}px 0, ${fold - slant}px 100%, 0 100%)`;
    });
    curl.style.display = fold === null ? 'none' : 'block';
    if (fold !== null) { curl.style.top = `${track.offsetTop}px`; curl.style.transform = `translateX(${fold - 30}px)`; }
  }
  function flipUpdate() {
    turnLeaves();
    const total = track.children.length - 1; const at = Math.round(track.scrollLeft / (track.clientWidth || 1));
    if (at !== flipPage) { flipPage = at; playPaper('turn'); }
    $$('#flipBars i').forEach((bar, i) => bar.classList.toggle('on', i <= at));
    $('#flipCount').textContent = at < total ? `${at + 1} / ${total}` : 'Terminé';
    [...track.children].forEach((slide, i) => slide.classList.toggle('current', i === at));
  }
  function openFlip() {
    const items = briefingArticles(); if (!items.length) return;
    track.innerHTML = items.map(item => `<section class="flip-slide"><div class="leaf">${mediaURL(item.imageUrl) ? `<img class="flip-image" src="${escapeHTML(mediaURL(item.imageUrl))}" alt="">` : ''}<div class="flip-copy"><div class="meta"><span class="tag">${escapeHTML(item.category || 'Autres')}</span><span>${escapeHTML(item.source || 'Source inconnue')} · ${escapeHTML(shortDate(item.date))}${isTranslated(item) ? ' · traduit' : ''}</span></div><h2>${escapeHTML(item.title)}</h2><p>${escapeHTML(articleSummary(item))}</p><button class="primary-button" type="button" data-flip-read="${escapeHTML(item.id)}">Lire</button></div></div></section>`).join('')
      + '<section class="flip-slide flip-end"><div class="leaf"><div class="flip-copy"><span class="flip-check" aria-hidden="true">✓</span><h2>Vous êtes à jour</h2><p>Vous avez fait le tour de l’essentiel.</p><button class="quiet-button" type="button" data-flip-close>Revenir à l’accueil</button></div></div></section>';
    $('#flipBars').innerHTML = items.map(() => '<i></i>').join('');
    flipPage = 0; flip.showModal(); track.scrollLeft = 0; flipUpdate();
  }
  $('#flipOpen').addEventListener('click', openFlip);
  $('#flipClose').addEventListener('click', () => flip.close());
  track.addEventListener('scroll', flipUpdate, { passive: true });
  track.addEventListener('click', event => {
    const read = event.target.closest('[data-flip-read]');
    if (read) { flip.close(); openReader(read.dataset.flipRead); return; }
    if (event.target.closest('[data-flip-close]')) flip.close();
  });

  /* Glisser une carte : à droite enregistre, à gauche met de côté. Les boutons restent disponibles. */
  let swipe = null, swiped = false;
  document.addEventListener('pointerdown', event => {
    swiped = false;
    const card = event.target.closest('#newsStories .story, #libraryStories .story');
    swipe = card && event.isPrimary && !event.target.closest('.story-actions') ? { card, x: event.clientX, y: event.clientY, dx: 0, on: false } : null;
  });
  document.addEventListener('pointermove', event => {
    if (!swipe) return;
    const dx = event.clientX - swipe.x, dy = event.clientY - swipe.y;
    if (!swipe.on) { if (Math.abs(dy) > 12) { swipe = null; return; } if (Math.abs(dx) < 14) return; swipe.on = true; }
    swipe.dx = Math.max(-130, Math.min(130, dx));
    swipe.card.style.translate = `${swipe.dx}px 0`;
    swipe.card.dataset.swipe = swipe.dx > 80 ? 'save' : swipe.dx < -80 ? 'later' : '';
  });
  const endSwipe = event => {
    if (!swipe) return;
    const { card, dx, on } = swipe; swipe = null;
    card.style.translate = ''; delete card.dataset.swipe;
    if (!on) return;
    swiped = true;
    if (event.type === 'pointercancel' || Math.abs(dx) <= 80) return;
    const button = card.querySelector(dx > 0 ? '[data-favorite]' : '[data-later]');
    const was = button?.getAttribute('aria-pressed') === 'true';
    if (!button) return;
    setTimeout(() => { swiped = false; button.click(); toast(dx > 0 ? (was ? 'Retiré des enregistrés' : 'Enregistré') : (was ? 'Retiré de « À lire »' : 'Ajouté à « À lire »')); }, 0);
  };
  document.addEventListener('pointerup', endSwipe);
  document.addEventListener('pointercancel', endSwipe);
  document.addEventListener('click', event => { if (swiped) { swiped = false; event.stopPropagation(); event.preventDefault(); } }, true);

  /* Première visite des Actualités : la première carte montre ses deux gestes, une seule fois. */
  function showSwipeDemo() {
    if (activePage !== 'news' || readJSON('nexusSwipeDemoV1', false)) return;
    const card = $('#newsStories .story');
    if (!card) return;
    writeJSON('nexusSwipeDemoV1', true);
    toast('Glissez une carte : à droite pour enregistrer, à gauche pour lire plus tard.');
    if (!canAnimate()) return;
    const steps = [['save', 70], ['', 0], ['later', -70], ['', 0]];
    const next = index => {
      if (index >= steps.length || swipe) { delete card.dataset.swipe; card.style.translate = ''; card.style.transition = ''; return; }
      const [name, x] = steps[index];
      card.style.transition = 'translate .35s ease'; card.dataset.swipe = name; card.style.translate = `${x}px 0`;
      setTimeout(() => next(index + 1), name ? 900 : 400);
    };
    setTimeout(() => next(0), 700);
  }

  /* Tirer l'en-tête d'un article vers le bas pour le fermer. */
  (() => {
    const top = $('#readerPanel .reader-top'), panel = $('#readerPanel'); let start = null, pull = 0;
    top.addEventListener('pointerdown', event => { if (event.target.closest('button')) return; start = event.clientY; pull = 0; top.setPointerCapture(event.pointerId); });
    top.addEventListener('pointermove', event => { if (start === null) return; pull = Math.max(0, event.clientY - start); panel.style.translate = `0 ${pull}px`; });
    const end = () => { if (start === null) return; start = null; panel.style.translate = ''; if (pull > 110) closeReader(); };
    top.addEventListener('pointerup', end); top.addEventListener('pointercancel', end);
  })();

  /* Animations : apparition en cascade au défilement, rebond sur les actions. Sans bibliothèque. */
  const REVEAL = '.story, .briefing-item, .followed-row, .media-card, .coverage-card';
  const revealed = new Set();
  const canAnimate = () => settings.motion !== 'off' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches && 'animate' in Element.prototype;
  const revealKey = node => (node.parentElement?.id || '') + '|' + (node.querySelector('h2,h3,strong,button')?.textContent || node.textContent).trim().slice(0, 90);
  const waiting = new WeakMap();
  const revealObserver = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
    entries.filter(entry => entry.isIntersecting).forEach((entry, index) => {
      const animation = waiting.get(entry.target);
      revealObserver.unobserve(entry.target);
      revealed.add(revealKey(entry.target));
      if (!animation) return;
      animation.effect.updateTiming({ delay: Math.min(index, 5) * 70 });
      animation.play();
    });
  }) : null;
  function prepareReveal() {
    if (!revealObserver || !canAnimate()) return;
    $$(REVEAL).forEach(node => {
      if (turningPage) { revealed.add(revealKey(node)); return; }
      if (waiting.has(node) || revealed.has(revealKey(node))) return;
      const animation = node.animate([{ opacity: 0, transform: 'translateY(22px) scale(.96)' }, { opacity: 1, transform: 'none' }], { duration: 520, easing: 'cubic-bezier(.22,1.25,.36,1)', fill: 'backwards' });
      animation.pause();
      waiting.set(node, animation);
      revealObserver.observe(node);
    });
  }
  new MutationObserver(prepareReveal).observe(document.querySelector('main'), { childList: true, subtree: true });
  document.addEventListener('click', event => { if (event.target.closest('[data-favorite], [data-later], #readerFavorite, #readerLater, [data-follow]')) playPaper('stamp'); }, true);
  document.addEventListener('click', event => {
    const hit = event.target.closest('[data-follow], #readerFavorite, #readerLater');
    if (!hit) return;
    const selector = hit.id ? '#' + hit.id : '#dossierBody [data-follow]';
    requestAnimationFrame(() => {
      const button = document.querySelector(selector);
      if (button && canAnimate()) button.animate([{ transform: 'scale(.92)' }, { transform: 'scale(1.06)', offset: .55 }, { transform: 'scale(1)' }], { duration: 360, easing: 'ease-out' });
    });
  }, true);

  function init() {
    history.replaceState({ page: activePage }, '');
    applySettings(); renderAll(); setStatus(articles.length ? 'Données en cache' : 'Connexion', articles.length ? 'warning' : 'normal');
    refreshNews();
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('./sw.js').catch(error => console.warn('Service worker indisponible', error));
  }
  init();
})();

