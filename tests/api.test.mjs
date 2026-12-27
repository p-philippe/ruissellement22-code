// Calculs de site/api/ : prévision et état des sols, hors réseau.
//   cd site && npm install && cd .. && node --test tests/api.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import {prevision} from '../site/api/prevision.js';
import {prolonger, reserve} from '../site/api/sols.js';

const H = 36e5, J = 24 * H, utc = s => Date.parse(s + ':00Z');
// lecture du 12 au 29/12, de 0 h à 0 h (Paris), comme la lecture commune du 26/12
const debut = utc('2026-12-11T23:00') / 1e3, time = Array.from({length: 18 * 24}, (_, i) => debut + i * 3600);
const serie = f => time.map((t, i) => f(t * 1e3, i)), NOW = utc('2026-12-26T18:20');
const meteo = mm => ({time, rain: serie(() => mm), showers: serie(() => 0), precipitation: serie(() => mm), temperature_2m: serie(() => 8)});

test('prévision : commence aujourd’hui à 0 h (Paris), pas quatorze jours plus tôt', () => {
  const p = prevision({recu: NOW, calcul: 1, hourly: {...meteo(0), rain: serie((t, i) => i)}}, NOW);
  assert.equal(p.t0, utc('2026-12-25T22:00') / 1e3);
  assert.equal(p.h[0], 14 * 24);
  assert.equal(p.h.length, 96);
  assert.throws(() => prevision({recu: NOW, hourly: {...meteo(0), rain: serie((t, i) => i < 14 * 24 + 20 ? 0 : null)}}, NOW), /incomplète/);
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
