const test = require('node:test');
const assert = require('node:assert');
const d = require('./decouverte.js');

const DAY = 86400000, NOW = new Date(2026, 11, 26, 20, 0).getTime();
const art = (link, source, ago) => ({ link, source, title: `Titre ${link}`, date: new Date(NOW - ago).toUTCString(), category: 'Monde' });
const dossier = (articles, extra = {}) => ({ stable_id: 'x', status: 'active', title: 'Trêve à Kiev', articles, source_count: new Set(articles.map(a => a.source)).size, last_seen: new Date(NOW).toISOString(), ...extra });

test('la suite ne compte que les articles publiés après la lecture', () => {
  const record = dossier([art('a', 'RFI', 2 * DAY), art('b', 'NPR', 3600000)]);
  assert.strictEqual(d.suite([{ article: { link: 'a' }, readAt: NOW - DAY }], [record], NOW)[0].added, 1);
  assert.strictEqual(d.suite([{ article: { link: 'a' }, readAt: NOW }], [record], NOW).length, 0);
  assert.strictEqual(d.suite([], [record], NOW).length, 0);
});

test('vu d’ailleurs sépare médias français et étrangers', () => {
  const abroad = dossier([art('a', 'NPR', 0), art('b', 'BBC News', 0)]);
  const french = dossier([art('c', 'RFI', 0), art('d', 'Le Monde', 0)]);
  const mixed = dossier([art('e', 'RFI', 0), art('f', 'NPR', 0)]);
  const result = d.ailleurs([abroad, french, mixed]);
  assert.deepStrictEqual([result.abroad, result.french], [[abroad], [french]]);
});

test('on n’en parle plus : au moins 3 médias et 3 jours sans article', () => {
  const quiet = dossier([art('a', 'NPR', 4 * DAY), art('b', 'RFI', 5 * DAY), art('c', 'CNBC', 5 * DAY)]);
  assert.strictEqual(d.silence([quiet], NOW)[0].days, 4);
  assert.strictEqual(d.silence([dossier([art('a', 'NPR', DAY), art('b', 'RFI', DAY), art('c', 'CNBC', DAY)])], NOW).length, 0);
});

test('le retour demande deux jours de silence puis un article récent', () => {
  assert.strictEqual(d.retour([dossier([art('a', 'NPR', 4 * DAY), art('b', 'RFI', 3600000)])], NOW)[0].days, 3);
  assert.strictEqual(d.retour([dossier([art('a', 'NPR', DAY), art('b', 'RFI', 3600000)])], NOW).length, 0);
});

test('hors des habitudes évite ce qui est le plus lu, et reste stable', () => {
  const history = [1, 2, 3, 4, 5].map(n => ({ article: { link: `r${n}`, source: 'RFI', category: 'Monde' } }));
  const pool = [art('a', 'RFI', 0), { ...art('b', 'Nature', 0), category: 'Sciences' }];
  assert.strictEqual(d.habitude(pool, history, '2026-12-26').link, 'b');
  assert.strictEqual(d.habitude(pool, history.slice(0, 2), '2026-12-26'), null);
});

test('la recherche ignore les accents et demande tous les mots', () => {
  const record = dossier([art('a', 'NPR', 0)]);
  assert.strictEqual(d.recherche([record], 'treve kiev').length, 1);
  assert.strictEqual(d.recherche([record], 'treve paris').length, 0);
  assert.strictEqual(d.recherche([record], ' ').length, 0);
});

test('l’édition du soir n’apparaît qu’à partir de 17 h', () => {
  const record = dossier([art('a', 'NPR', 3600000)]);
  assert.strictEqual(d.soir([record], NOW)[0].added, 1);
  assert.strictEqual(d.soir([record], new Date(2026, 11, 26, 12, 0).getTime()).length, 0);
});

test('deux dossiers qui partagent un article ne sont montrés qu’une fois', () => {
  const one = dossier([art('a', 'NPR', 3600000)]), two = dossier([art('a', 'NPR', 3600000), art('b', 'RFI', 3600000)]);
  assert.strictEqual(d.soir([one, two], NOW).length, 1);
  assert.strictEqual(d.soir([one], NOW, [two]).length, 0);
});
