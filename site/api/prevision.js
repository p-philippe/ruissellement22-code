// Prévision de pluie de secours. La page demande d'abord la prévision elle-même à Open-Meteo ;
// si ce service ne lui répond pas, elle prend celle-ci, gardée dans l'espace de stockage du projet.
// Des passages programmés (vercel.json) la remettent à jour chaque jour dès la sortie des
// calculs de la nuit de Météo-France, puis plusieurs fois dans la journée.
import {put, get} from '@vercel/blob';
import lieu from '../lieu.json' with {type: 'json'};

const NOM = 'prevision/derniere.json', MIN = 60e3;
const [LAT, LON] = lieu.prevision;
const OM = 'https://api.open-meteo.com';
let memo = null, essai = 0;

const lire = async (u, ms) => { const r = await fetch(u, {signal: AbortSignal.timeout(ms)}); if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); };

async function demander() {
  const [d, c] = await Promise.all([
    lire(`${OM}/v1/forecast?latitude=${LAT}&longitude=${LON}&hourly=rain,showers&forecast_days=4&timeformat=unixtime&timezone=Europe%2FParis&models=meteofrance_seamless`, 9000),
    lire(`${OM}/data/meteofrance_arome_france0025/static/meta.json`, 4000).catch(() => null)]);
  const {time, rain, showers} = d.hourly, h = [];
  // une valeur manquante arrête la série : elle ne veut pas dire « pas de pluie »
  for (let i = 0; i < time.length && rain[i] != null; i++) h.push(Math.round((rain[i] + (showers?.[i] || 0)) * 100) / 100);
  if (h.length < 48) throw Error('prévision incomplète');
  // chaque valeur est la pluie de l'heure écoulée : la première heure commence une heure avant
  return {t0: time[0] - 3600, h, recu: Date.now(), calcul: c?.last_run_initialisation_time || null};
}
async function gardee() {
  try { const f = await get(NOM, {access: 'private', useCache: false}); return f ? await new Response(f.stream).json() : null; }
  catch (e) { console.error('prévision gardée illisible', e?.message); return null; }
}

export async function GET(r) {
  const passage = new URL(r.url, 'https://x').searchParams.has('maj'), limite = (passage ? 50 : 170) * MIN;
  const frais = p => p && Date.now() - p.recu < limite;
  if (!frais(memo)) { const g = await gardee(); if (g && (!memo || g.recu > memo.recu)) memo = g; }
  if (!frais(memo) && Date.now() - essai > 5 * MIN) {
    essai = Date.now();
    try {
      memo = await demander();
      await put(NOM, JSON.stringify(memo), {access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json'});
      console.log('prévision mise à jour, calcul', memo.calcul);
    } catch (e) { console.error('prévision non mise à jour', e?.message); }
  }
  if (!memo) return Response.json({erreur: 'prévision indisponible'}, {status: 503, headers: {'cache-control': 'no-store'}});
  return Response.json(memo, {headers: {'cache-control': passage ? 'no-store' : `public, max-age=0, s-maxage=${frais(memo) ? 600 : 120}`}});
}
