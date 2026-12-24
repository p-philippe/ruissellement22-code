// Avis des visiteurs, gardés dans l'espace de stockage privé du projet Vercel (un fichier par avis).
//   POST : enregistre un avis. Aucune adresse, aucun cookie, aucun identifiant n'est gardé.
//   GET  : relit les avis. Répond seulement à l'adresse technique du déploiement, que Vercel
//          réserve aux personnes connectées au projet ; l'adresse publique répond 404.
import {put, list, get, del} from '@vercel/blob';

const NOTES = ['utile', 'moyen', 'pas utile'];
const SUJETS = ['idée', 'erreur sur la carte', 'difficile à comprendre', 'autre'];
const MAX_JOUR = 200, GARDE_MOIS = 12;
const rep = (o, status = 200) => Response.json(o, {status, headers: {'cache-control': 'no-store'}});
const net = (t, n) => String(t ?? '').replace(/[\u0000-\u0009\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, ' ').trim().slice(0, n);
const hote = r => r.headers.get('host') || '';

export async function POST(r) {
  let o = ''; try { o = new URL(r.headers.get('origin')).host; } catch {}
  if (o !== hote(r)) return rep({erreur: 'origine refusée'}, 403);
  if (!(r.headers.get('content-type') || '').startsWith('application/json')) return rep({erreur: 'format refusé'}, 415);
  const brut = await r.text(); if (brut.length > 6000) return rep({erreur: 'avis trop long'}, 413);
  let d; try { d = JSON.parse(brut); } catch { return rep({erreur: 'format refusé'}, 400); }
  if (!d || typeof d !== 'object') return rep({erreur: 'format refusé'}, 400);
  if (d.site) return rep({ok: true});                      // champ invisible : rempli par des robots
  const a = {date: new Date().toISOString(), note: NOTES.includes(d.note) ? d.note : null,
    sujet: SUJETS.includes(d.sujet) ? d.sujet : 'autre', texte: net(d.texte, 1500), reglages: net(d.reglages, 300), ecran: net(d.ecran, 20)};
  if (!a.note && !a.texte) return rep({erreur: 'avis vide'}, 400);
  const jour = `avis/${a.date.slice(0, 10)}/`;
  try {
    if ((await list({prefix: jour, limit: MAX_JOUR})).blobs.length >= MAX_JOUR) return rep({erreur: 'trop d’avis aujourd’hui'}, 429);
    await put(`${jour}${a.date.slice(11, 19).replaceAll(':', '')}.json`, JSON.stringify(a), {access: 'private', addRandomSuffix: true, contentType: 'application/json'});
  } catch (e) { console.error('avis non enregistré', e?.message); return rep({erreur: 'avis non enregistré'}, 500); }
  return rep({ok: true});
}

export async function GET(r) {
  if (!process.env.VERCEL_URL || hote(r) !== process.env.VERCEL_URL) return rep({erreur: 'introuvable'}, 404);
  const depuis = new URL(r.url, 'https://x').searchParams.get('depuis') || '';
  const fin = new Date(); fin.setMonth(fin.getMonth() - GARDE_MOIS); const vieux = fin.toISOString().slice(0, 10);
  const garde = [], perimes = []; let cursor;
  do {
    const p = await list({prefix: 'avis/', cursor, limit: 1000}); cursor = p.hasMore ? p.cursor : undefined;
    for (const b of p.blobs) { const j = b.pathname.slice(5, 15); if (j < vieux) perimes.push(b.pathname); else if (j >= depuis) garde.push(b.pathname); }
  } while (cursor);
  if (perimes.length) await del(perimes);
  const der = garde.sort().slice(-300), avis = [];
  for (let i = 0; i < der.length; i += 20)
    avis.push(...await Promise.all(der.slice(i, i + 20).map(async n => {
      const f = await get(n, {access: 'private'}); if (!f) return null;
      const a = await new Response(f.stream).json();
      if (a.texte?.startsWith('ESSAI TECHNIQUE')) await del(n);      // essai de bon fonctionnement : relu une fois, puis effacé
      return a;
    })));
  return rep({total: garde.length, avis: avis.filter(Boolean)});
}
