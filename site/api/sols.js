// État des sols, de 0 (sec) à 1 (détrempé), recalculé une fois par heure avec la pluie tombée.
// Point de départ : l'indice des sols de Météo-France (SIM2) donné par le connecteur Crues 22, le
// même que sur Crues 22 et Eau 22 (champ « indice » du périmètre) ; la suite, jusqu'à l'heure en
// cours, est calculée avec la réserve ci-dessous. Sans cet indice (connecteur muet, plus de 7 jours
// de retard, autre commune), tout le calcul part des mesures du poste le plus proche :
// Une réserve en eau se remplit avec la pluie et se vide avec l'évaporation et le drainage :
// réservoir de sol du modèle GR4J (INRAE), évaporation d'après la température (formule d'Oudin).
// Données : pluies et températures mesurées par Météo-France au poste le plus proche (fichier
// public, une fois par jour : la réserve à la fin des mesures est gardée) ; la suite, jusqu'à
// l'heure en cours, vient de la lecture horaire du modèle météo (_commune.js).
import {gunzipSync} from 'node:zlib';
import {put, get} from '@vercel/blob';
import {meteoDuLieu} from './_commune.js';
import lieu from '../lieu.json' with {type: 'json'};

const NOM = 'prevision/reserve.json', H = 36e5, J = 24 * H;
const L = lieu.sols;
const BASE = 'https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/QUOT/';
const iso = t => new Date(t).toISOString().slice(0, 10), nb = v => v === '' || v == null ? null : +v;
let base = null, essai = 0;

async function fichier() {
  const a = new Date().getUTCFullYear();                // le nom du fichier change avec l'année
  for (const y of [a, a - 1]) {
    const r = await fetch(`${BASE}Q_${L.departement}_latest-${y - 1}-${y}_RR-T-Vent.csv.gz`, {signal: AbortSignal.timeout(20000)});
    if (r.ok) return gunzipSync(Buffer.from(await r.arrayBuffer())).toString('latin1');
  }
  throw Error('fichier Météo-France introuvable');
}
// pluie (mm) et température (°C) de chaque jour ; un trou est comblé par la moyenne des postes à moins de 25 km
function mesures(txt) {
  const l = txt.split('\n'), c = l[0].trim().split(';'), k = Object.fromEntries(c.map((n, i) => [n, i])), ici = new Map(), v = new Map();
  for (let i = 1; i < l.length; i++) {
    const x = l[i].split(';'); if (x.length < c.length) continue;
    const j = x[k.AAAAMMJJ], p = nb(x[k.RR]), t = nb(x[k.TM]) ?? nb(x[k.TNTXM]);
    if (x[k.NUM_POSTE].trim() === L.poste) ici.set(j, [p, t]);
    else if (Math.hypot((x[k.LAT] - L.lat) * 111, (x[k.LON] - L.lon) * 74) < 25) {
      const o = v.get(j) || [0, 0, 0, 0]; if (p != null) { o[0] += p; o[1]++; } if (t != null) { o[2] += t; o[3]++; } v.set(j, o);
    }
  }
  const js = [...ici.keys()].sort(), out = []; if (js.length < 200) throw Error('trop peu de mesures');
  const t0 = Date.parse(js[0].replace(/(....)(..)(..)/, '$1-$2-$3')), t1 = Date.parse(js.at(-1).replace(/(....)(..)(..)/, '$1-$2-$3'));
  for (let t = t0; t <= t1; t += J) {
    const q = iso(t).replaceAll('-', ''), a = ici.get(q) || [null, null], o = v.get(q) || [0, 0, 0, 0];
    const p = a[0] ?? (o[1] ? o[0] / o[1] : null), T = a[1] ?? (o[3] ? o[2] / o[3] : null);
    if (p == null || T == null) { if (t > t1 - 15 * J) break; out.push([t, 0, out.at(-1)?.[2] ?? 11]); continue; }  // trou récent : on s'arrête là
    out.push([t, p, T]);
  }
  return out;
}
// un jour de réservoir (f = 1), ou la part f déjà écoulée du jour en cours
function pas(s, [t, p, T], f = 1) {
  const X = L.x1, la = L.lat * Math.PI / 180;
  const j = Math.round((t - Date.UTC(new Date(t).getUTCFullYear(), 0, 0)) / J), dr = 1 + .033 * Math.cos(2 * Math.PI * j / 365), de = .409 * Math.sin(2 * Math.PI * j / 365 - 1.39);
  const ws = Math.acos(-Math.tan(la) * Math.tan(de)), re = 1440 / Math.PI * .082 * dr * (ws * Math.sin(la) * Math.sin(de) + Math.cos(la) * Math.cos(de) * Math.sin(ws));
  const e = f * (T > -5 ? re / 2.45 * (T + 5) / 100 : 0);
  if (p >= e) { const w = Math.tanh((p - e) / X); s += X * (1 - (s / X) ** 2) * w / (1 + s / X * w); }
  else { const w = Math.tanh((e - p) / X); s -= s * (2 - s / X) * w / (1 + (1 - s / X) * w); }
  return s - f * s * (1 - (1 + (4 / 9 * s / X) ** 4) ** -.25);
}
export const reserve = (d, s = L.x1 * .5) => d.reduce((r, x) => pas(r, x), s);

// de la fin des mesures à l'heure en cours (une journée de pluie va de 6 h à 6 h, temps universel)
export function prolonger({s, fin}, {time, precipitation: P, temperature_2m: T}, maintenant = Date.now()) {
  let jusqua = fin + J + 6 * H;
  for (let t = fin + J; t + 6 * H < maintenant; t += J) {
    const bout = Math.min(t + 30 * H, Math.floor(maintenant / H) * H), n = Math.round((bout - t) / H) - 6;
    let p = 0, np = 0, c = 0, m = 0;
    for (let i = 0; i < time.length; i++) {
      const h = time[i] * 1e3;
      if (h > t + 6 * H && h <= bout && P[i] != null) { p += P[i]; np++; }
      if (h >= t && h < t + J && T[i] != null) { c += T[i]; m++; }
    }
    if (!n || np < n || m < 20) break;   // une heure manquante ne veut pas dire « pas de pluie » : on s'arrête là
    s = pas(s, [t, p, c / m], n / 24); jusqua = bout;
  }
  return {s, jusqua};
}
// repères : réserve dépassée 9 fois sur 10 (sec), 1 fois sur 2 (moyen), 1 fois sur 10 (détrempé), d'octobre à mars
export function echelle(f, [a, b, c] = L.reperes) { return Math.max(0, Math.min(1, f <= b ? (f - a) / (b - a) / 2 : .5 + (f - b) / (c - b) / 2)); }

// réserve (mm) qui a la même place parmi les hivers passés que l'indice de Météo-France ; au-delà des
// repères, la droite est prolongée, sans vider ni remplir tout à fait la réserve
export function depuisIndice(indice, X = L.x1, [a, b, c] = L.reperes, [p, q, r] = L.indice.reperes) {
  const f = indice <= q ? a + (indice - p) / (q - p) * (b - a) : b + (indice - q) / (r - q) * (c - b);
  return X * Math.max(.02, Math.min(.95, f));
}
// dernier jour publié pour la commune ; null s'il manque ou date de plus de 7 jours
export function dernierIndice({jours, swi, communes}, commune, maintenant = Date.now()) {
  const serie = swi[communes[commune]] ?? [];
  let k = Math.min(serie.length, jours.length) - 1;
  while (k >= 0 && !Number.isFinite(serie[k])) k--;
  const fin = k < 0 ? NaN : Date.parse(jours[k]);
  return maintenant - fin < 8 * J ? {fin, indice: serie[k]} : null;
}
let lu = null, vu = 0;
async function indiceCommun() {
  if (!L.indice) return null;
  if (Date.now() - vu > 10 * 60e3) {
    vu = Date.now();
    try {
      const r = await fetch(L.indice.url, {signal: AbortSignal.timeout(8000)});
      if (!r.ok) throw Error('HTTP ' + r.status);
      const n = dernierIndice(await r.json(), L.indice.commune);
      if (!n) throw Error('indice absent ou trop ancien');
      lu = {...n, s: depuisIndice(n.indice), recu: Date.now()};
    } catch (e) { console.error('indice des sols non repris', e?.message); }
  }
  return lu && Date.now() - lu.fin < 8 * J ? lu : null;
}

async function mesurer() {
  const d = mesures(await fichier());
  return {s: reserve(d), fin: d.at(-1)[0], recu: Date.now()};
}
async function gardee() {
  try { const f = await get(NOM, {access: 'private', useCache: false}); return f ? await new Response(f.stream).json() : null; }
  catch (e) { console.error('réserve gardée illisible', e?.message); return null; }
}
const garder = b => put(NOM, JSON.stringify(b), {access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json'})
  .catch(e => console.error('réserve non gardée', e?.message));

export async function GET(r) {
  if (!L) return Response.json({erreur: 'non prévu pour ce lieu'}, {status: 404});
  const passage = new URL(r.url, 'https://x').searchParams.has('maj');
  let depart = await indiceCommun();
  if (!depart || passage) {   // un passage programmé tient aussi le secours à jour
    // une visite ne relit les mesures que si aucun passage n'a réussi depuis un jour
    const frais = b => b && Date.now() - b.recu < (passage ? 50 * 60e3 : 26 * H);
    if (!frais(base)) { const g = await gardee(); if (g && (!base || g.recu > base.recu)) base = g; }
    if (!frais(base) && Date.now() - essai > 5 * 60e3) {
      essai = Date.now();
      try { const n = await mesurer(); if (!base || n.fin >= base.fin) { base = n; await garder(n); } }
      catch (e) { console.error('mesures non lues', e?.message); }
    }
    depart ??= base;
  }
  if (!depart) return Response.json({erreur: 'état des sols indisponible'}, {status: 503, headers: {'cache-control': 'no-store'}});
  let e = {s: depart.s, jusqua: depart.fin + J + 6 * H}, recu = depart.recu;
  try { const m = await meteoDuLieu(); e = prolonger(depart, m.hourly); recu = Math.max(recu, m.recu); }
  catch (x) { console.error('sols : heures récentes non ajoutées', x?.message); }
  // indice : celui de Météo-France au jour « mesures » (absent : calcul de secours)
  // date : dernier jour compté (de 6 h à 6 h) ; jusqua : dernière heure de pluie comptée
  const etat = {valeur: Math.round(echelle(e.s / L.x1) * 100) / 100, date: iso(e.jusqua - 6 * H - 1), jusqua: e.jusqua, mesures: iso(depart.fin), poste: L.poste_nom, recu,
    ...(depart.indice != null ? {indice: depart.indice} : {})};
  if (passage) console.log('état des sols', JSON.stringify(etat));
  return Response.json(etat, {headers: {'cache-control': passage ? 'no-store' : 'public, max-age=0, s-maxage=300'}});
}
