// Pluie et température du lieu, lues une fois par heure.
// D'abord la lecture commune (champ « lecture_commune » du périmètre) : pour Saint-Brieuc, le
// connecteur Crues 22 lit Open-Meteo une fois par heure pour Crues 22, Eau 22 et Ruissellement22.
// Si elle manque ou date de plus de 2 h, ce site interroge Open-Meteo lui-même, au même point et
// avec le même choix automatique des modèles : AROME, puis ARPEGE, puis des modèles plus larges.
import lieu from '../lieu.json' with {type: 'json'};

const H = 36e5, OM = 'https://api.open-meteo.com', [LAT, LON] = lieu.prevision;
let memo = null, essai = 0, enCours = null;

const lire = async (u, ms) => { const r = await fetch(u, {signal: AbortSignal.timeout(ms)}); if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); };

async function commune() {
  if (!lieu.lecture_commune) return null;
  try {
    const v = (await lire(lieu.lecture_commune, 7000)).ville, recu = Date.parse(v?.lu_le);
    if (!v?.hourly?.time?.length || !(Date.now() - recu < 2 * H)) throw Error('lecture absente ou ancienne');
    return {recu, calcul: v.calcul ?? null, hourly: v.hourly};
  } catch (e) { console.error('lecture commune non reprise', e?.message); return null; }
}
async function directe() {
  const [d, c] = await Promise.all([
    lire(`${OM}/v1/forecast?latitude=${LAT}&longitude=${LON}&hourly=precipitation,temperature_2m&past_days=14&forecast_days=4&timeformat=unixtime&timezone=Europe%2FParis`, 9000),
    lire(`${OM}/data/meteofrance_arome_france0025/static/meta.json`, 4000).catch(() => null)]);
  if (!d.hourly?.time?.length) throw Error('réponse incomplète');
  return {recu: Date.now(), calcul: c?.last_run_initialisation_time || null, hourly: d.hourly};
}
// {recu (ms), calcul (s), hourly: {time (s), precipitation, temperature_2m}} : de 14 jours en arrière à J+3
export async function meteoDuLieu() {
  if (memo && Date.now() - memo.recu < H) return memo;
  if (Date.now() - essai > 2 * 60e3) {   // une lecture commune de plus d'une heure va être remplacée : on la redemande, sans insister
    essai = Date.now();
    enCours = (async () => {
      const n = await commune() || await directe().catch(e => { console.error('Open-Meteo', e?.message); return null; });
      if (n && (!memo || n.recu > memo.recu)) memo = n;
    })().finally(() => { enCours = null; });
  }
  await enCours;   // une demande arrivée pendant la lecture l'attend au lieu d'échouer
  if (memo && Date.now() - memo.recu < 3 * H) return memo;
  throw Error('météo non lue');
}
