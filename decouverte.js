/* NEXUS — calculs des rubriques « découverte ». Fonctions sans affichage, testées à part.
   Elles ne disent que ce que les données montrent, parmi les médias suivis. */
(function (root) {
  const DAY = 86400000;
  const FRENCH = new Set(['France 24', 'RFI', 'franceinfo', 'Le Monde', 'Libération', 'Le Figaro']);
  const time = value => { const t = Date.parse(value); return Number.isNaN(t) ? 0 : t; };
  const plain = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const items = record => record.articles || [];
  const lastPublished = record => Math.max(0, ...items(record).map(item => time(item.date)));

  // L'historique peut garder deux dossiers qui partagent des articles : on n'en montre qu'un.
  function distinct(list, record = entry => entry.record, taken = []) {
    const links = new Set(taken.flatMap(entry => items(entry).map(item => item.link)));
    return list.filter(entry => {
      const own = items(record(entry)).map(item => item.link);
      if (own.some(link => links.has(link))) return false;
      own.forEach(link => links.add(link));
      return true;
    });
  }

  // Sujets lus qui ont reçu des articles publiés après la lecture.
  function suite(history, records, now) {
    const read = new Set(history.map(entry => entry.article?.link).filter(Boolean));
    return distinct(records.map(record => {
      const seen = history.filter(entry => items(record).some(item => item.link === entry.article?.link));
      if (!seen.length) return null;
      const since = Math.max(...seen.map(entry => entry.readAt || 0));
      const added = items(record).filter(item => !read.has(item.link) && time(item.date) > since && time(item.date) <= now);
      return added.length ? { record, added: added.length, latest: Math.max(...added.map(item => time(item.date))) } : null;
    }).filter(Boolean).sort((a, b) => b.latest - a.latest || b.added - a.added)).slice(0, 3);
  }

  // Dossiers dont tous les articles viennent de médias français, ou d'aucun.
  function ailleurs(records) {
    const usable = records.filter(record => record.status === 'active' && new Set(items(record).map(item => item.source)).size > 1);
    const top = list => distinct(list.sort((a, b) => items(b).length - items(a).length), record => record).slice(0, 5);
    return {
      abroad: top(usable.filter(record => items(record).every(item => !FRENCH.has(item.source)))),
      french: top(usable.filter(record => items(record).every(item => FRENCH.has(item.source))))
    };
  }

  // Sujets assez couverts, sans nouvel article depuis 3 à 10 jours.
  function silence(records, now) {
    return distinct(records.map(record => ({ record, days: Math.floor((now - lastPublished(record)) / DAY) }))
      .filter(entry => entry.days >= 3 && entry.days <= 10 && Number(entry.record.source_count || 0) >= 3)
      .sort((a, b) => b.record.source_count - a.record.source_count || a.days - b.days)).slice(0, 5);
  }

  // Nouvel article (moins de 24 h) après au moins 2 jours sans publication.
  function retour(records, now) {
    return distinct(records.map(record => {
      const dates = items(record).map(item => time(item.date)).filter(t => t && t <= now).sort((a, b) => a - b);
      for (let i = dates.length - 1; i > 0; i--) {
        if (now - dates[i] > DAY) break;
        const gap = dates[i] - dates[i - 1];
        if (gap >= 2 * DAY) return { record, days: Math.floor(gap / DAY), latest: dates[i] };
      }
      return null;
    }).filter(Boolean).sort((a, b) => b.latest - a.latest)).slice(0, 5);
  }

  // Un article d'une rubrique et d'un média peu lus. Le même toute la journée.
  function habitude(articles, history, dayKey) {
    if (history.length < 5) return null;
    const count = key => history.reduce((map, entry) => map.set(entry.article?.[key], (map.get(entry.article?.[key]) || 0) + 1), new Map());
    const categories = count('category'), sources = count('source'), read = new Set(history.map(entry => entry.article?.link));
    const open = articles.filter(item => !read.has(item.link));
    if (!open.length) return null;
    const score = item => (categories.get(item.category) || 0) * 3 + (sources.get(item.source) || 0);
    const lowest = Math.min(...open.map(score));
    const pool = open.filter(item => score(item) === lowest).sort((a, b) => String(a.link).localeCompare(String(b.link)));
    const seed = [...String(dayKey)].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7);
    return pool[seed % pool.length];
  }

  // Tous les mots doivent apparaître dans le titre du dossier ou de ses articles.
  function recherche(records, query) {
    const words = plain(query).split(/\s+/).filter(word => word.length > 1);
    if (!words.length) return [];
    return records.filter(record => {
      const text = plain([record.title, ...items(record).map(item => item.title)].join(' '));
      return words.every(word => text.includes(word));
    }).sort((a, b) => time(b.last_seen) - time(a.last_seen)).slice(0, 20);
  }

  // Édition du soir : dossiers ayant reçu des articles publiés depuis 5 h du matin.
  function soir(records, now, taken = []) {
    const morning = new Date(now); morning.setHours(5, 0, 0, 0);
    if (new Date(now).getHours() < 17) return [];
    return distinct(records.map(record => ({ record, added: items(record).filter(item => time(item.date) >= morning.getTime() && time(item.date) <= now).length }))
      .filter(entry => entry.added > 0).sort((a, b) => b.added - a.added), entry => entry.record, taken).slice(0, 5);
  }

  const api = { suite, ailleurs, silence, retour, habitude, recherche, soir };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.NexusDecouverte = api;
})(typeof window === 'undefined' ? globalThis : window);
