// Calculs de site/api/ : prévision et état des sols, hors réseau.
//   cd site && npm install && cd .. && node --test tests/api.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {prevision} from '../site/api/prevision.js';
import {depuisIndice, dernierIndice, echelle, prolonger, reserve} from '../site/api/sols.js';

const H = 36e5, J = 24 * H, utc = s => Date.parse(s + ':00Z');
// lecture du 12 au 29/12, de 0 h à 0 h (Paris), comme la lecture commune du 26/12
const debut = utc('2026-12-11T23:00') / 1e3, time = Array.from({length: 18 * 24}, (_, i) => debut + i * 3600);
const serie = f => time.map((t, i) => f(t * 1e3, i)), NOW = utc('2026-12-26T18:20');
const meteo = mm => ({time, rain: serie(() => mm), showers: serie(() => 0), precipitation: serie(() => mm), temperature_2m: serie(() => 8)});

test('prévision : commence aujourd’hui à 0 h (Paris), pas quatorze jours plus tôt', () => {
  const p = prevision({recu: NOW, calcul: 1, hourly: {...meteo(0), precipitation: serie((t, i) => i)}}, NOW);
  assert.equal(p.t0, utc('2026-12-25T22:00') / 1e3);
  assert.equal(p.h[0], 14 * 24);
  assert.equal(p.h.length, 96);
  assert.throws(() => prevision({recu: NOW, hourly: {...meteo(0), precipitation: serie((t, i) => i < 14 * 24 + 20 ? 0 : null)}}, NOW), /incomplète/);
});

const base = {s: 150, fin: utc('2026-12-24T00:00')};
test('sols : un jour entier donne exactement le pas quotidien du modèle', () => {
  const fin = utc('2026-12-26T06:00'), {s, jusqua} = prolonger(base, meteo(.5), fin);
  assert.equal(jusqua, fin);
  assert.ok(Math.abs(s - reserve([[base.fin + J, 12, 8]], base.s)) < 1e-9);
});
test('sols : la pluie du jour compte dès qu’elle est tombée, pas la pluie à venir', () => {
  const pluie = f => ({...meteo(0), precipitation: serie(f)}), auj = utc('2026-12-26T06:00');
  const sec = prolonger(base, pluie(() => 0), NOW), tombee = prolonger(base, pluie(t => t > auj ? 2 : 0), NOW), prevue = prolonger(base, pluie(t => t > NOW ? 9 : 0), NOW);
  assert.equal(tombee.jusqua, utc('2026-12-26T18:00'));
  assert.ok(tombee.s > sec.s + 10);
  assert.equal(prevue.s, sec.s);
});
test('sols : une heure manquante arrête le calcul au dernier jour complet', () => {
  const trou = {...meteo(1), precipitation: serie(t => t === utc('2026-12-26T10:00') ? null : 1)};
  assert.equal(prolonger(base, trou, NOW).jusqua, utc('2026-12-26T06:00'));
});
test('sols : peu avant ou après 6 h, pas de saut', () => {
  const m = meteo(.3), a = prolonger(base, m, utc('2026-12-26T06:10')), b = prolonger(base, m, utc('2026-12-26T07:10'));
  assert.ok(Math.abs(a.s - b.s) < 1);
});

test('sols : l’indice de Météo-France garde sa place parmi les hivers', () => {
  const X = 260, place = i => echelle(depuisIndice(i, X, [.324, .673, .783], [.384, .821, .985]) / X, [.324, .673, .783]);
  for (const [i, v] of [[.384, 0], [.821, .5], [.985, 1], [.884, .692], [.2, 0], [1.3, 1]]) assert.ok(Math.abs(place(i) - v) < .001, `${i}`);
  assert.ok(depuisIndice(0, X) > 0 && depuisIndice(2, X) < X);
});
test('sols : dernier jour publié, jamais un jour vide ni trop ancien', () => {
  const d = {jours: ['2026-12-24', '2026-12-25', '2026-12-26'], swi: [[.8, .9, null], [null, null, null]], communes: {22278: 0, 22001: 1}};
  assert.deepEqual(dernierIndice(d, '22278', NOW), {fin: utc('2026-12-25T00:00'), indice: .9});
  assert.equal(dernierIndice(d, '22001', NOW), null);
  assert.equal(dernierIndice(d, '29019', NOW), null);
  assert.equal(dernierIndice(d, '22278', NOW + 9 * J), null);
});

// Au démarrage, la page demande la pluie et les sols en même temps : la seconde demande attend la lecture en cours.
test('deux demandes simultanées partagent la même lecture', async t => {
  const h = Math.floor(Date.now() / 36e5) * 3600;
  let lectures = 0;
  t.mock.method(globalThis, 'fetch', async () => {
    lectures++;
    await new Promise(r => setTimeout(r, 20));
    return Response.json({ville: {lu_le: new Date().toISOString(), calcul: h, hourly: {time: [h], rain: [0], showers: [0], precipitation: [0], temperature_2m: [8]}}});
  });
  const {meteoDuLieu} = await import('../site/api/_commune.js?simultanees');
  const [a, b] = await Promise.all([meteoDuLieu(), meteoDuLieu()]);
  assert.equal(a, b);
  assert.equal(lectures, 1);
});
