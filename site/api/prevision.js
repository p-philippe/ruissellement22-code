// Prévision de pluie du lieu, relue une fois par heure (_commune.js). Si aucune lecture ne répond,
// la dernière gardée dans l'espace de stockage du projet est donnée, avec sa date ; les passages
// programmés de vercel.json l'y rangent plusieurs fois par jour.
import {put, get} from '@vercel/blob';
import {meteoDuLieu} from './_commune.js';

const NOM = 'prevision/derniere.json';
const jourParis = t => new Intl.DateTimeFormat('fr-CA', {timeZone: 'Europe/Paris'}).format(t);

// à partir d'aujourd'hui 0 h (Paris) ; chaque valeur est la pluie de l'heure écoulée : la première heure commence une heure avant
export function prevision({recu, calcul, hourly: {time, rain, showers}}, maintenant = Date.now()) {
  const auj = jourParis(maintenant), d = time.findIndex(t => jourParis(t * 1e3) >= auj), h = [];
  // une valeur manquante arrête la série : elle ne veut pas dire « pas de pluie »
  for (let i = d; d >= 0 && i < time.length && rain[i] != null; i++) h.push(Math.round((rain[i] + (showers?.[i] || 0)) * 100) / 100);
  if (h.length < 48) throw Error('prévision incomplète');
  return {t0: time[d] - 3600, h, recu, calcul};
}
async function gardee() {
  try { const f = await get(NOM, {access: 'private', useCache: false}); return f ? await new Response(f.stream).json() : null; }
  catch (e) { console.error('prévision gardée illisible', e?.message); return null; }
}

export async function GET(r) {
  const passage = new URL(r.url, 'https://x').searchParams.has('maj');
  let p = null;
  try {
    p = prevision(await meteoDuLieu());
    if (passage) {
      await put(NOM, JSON.stringify(p), {access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json'})
        .catch(e => console.error('prévision non gardée', e?.message));
      console.log('prévision gardée, lue', new Date(p.recu).toISOString(), 'calcul', p.calcul);
    }
  } catch (e) { console.error('prévision non lue', e?.message); p = await gardee(); }
  if (!p) return Response.json({erreur: 'prévision indisponible'}, {status: 503, headers: {'cache-control': 'no-store'}});
  return Response.json(p, {headers: {'cache-control': passage ? 'no-store' : `public, max-age=0, s-maxage=${Date.now() - p.recu < 36e5 ? 300 : 120}`}});
}
