// Ouvre Ruissellement22 dans un vrai navigateur, sur ordinateur et téléphone, et vérifie qu'il marche.
//   node tests/page.mjs site captures/                                 le dossier du dépôt
//   node tests/page.mjs https://ruissellement22.vercel.app captures/   le site en ligne, avec ses en-têtes
//                                                                      et l'âge de la prévision et des sols
import {createServer} from 'node:http';
import {mkdirSync} from 'node:fs';
import {readFile} from 'node:fs/promises';
import {extname, join, normalize} from 'node:path';
import {chromium} from 'playwright-core';

const [cible, dossier = 'captures'] = process.argv.slice(2), enLigne = /^https?:/.test(cible);
const PAGES = ['documentation.html', 'etude.html', 'procedure.html', 'licence.html'];
const TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.webmanifest': 'application/manifest+json', '.txt': 'text/plain; charset=utf-8', '.pdf': 'application/pdf'};
const defauts = [];
mkdirSync(dossier, {recursive: true});

let adresse = cible.replace(/\/$/, ''), serveur;
if (!enLigne) {
  serveur = createServer(async (q, r) => {
    const nom = normalize(decodeURIComponent(q.url.split('?')[0])).replace(/^\/$/, '/index.html');
    try { const f = await readFile(join(cible, nom)); r.writeHead(200, {'content-type': TYPES[extname(nom)] || 'application/octet-stream'}).end(f); }
    catch { r.writeHead(404).end(); }
  }).listen(0);
  await new Promise(ok => serveur.once('listening', ok));
  adresse = `http://localhost:${serveur.address().port}`;
}

if (enLigne) {
  const h = (await fetch(adresse + '/')).headers;
  for (const [nom, attendu] of [['content-security-policy', /frame-ancestors 'none'/], ['x-frame-options', /^DENY$/], ['x-content-type-options', /^nosniff$/], ['referrer-policy', /./]])
    if (!attendu.test(h.get(nom) || '')) defauts.push(`en-tête ${nom} : ${h.get(nom)}`);
  // valeurs gardées par le site : les passages programmés de vercel.json doivent les tenir à jour
  for (const [nom, heures] of [['prevision', 12], ['sols', 30]]) {
    const r = await fetch(`${adresse}/api/${nom}`), age = r.ok ? (Date.now() - (await r.json()).recu) / 36e5 : NaN;
    console.log(`api/${nom} : ${r.status}, il y a ${age.toFixed(1)} h`);
    if (!(age < heures)) defauts.push(`api/${nom} : réponse ${r.status}, reçue il y a ${age.toFixed(1)} h (${heures} h au plus)`);
  }
}

const navigateur = await chromium.launch(process.env.CHROME ? {executablePath: process.env.CHROME} : {channel: 'chrome'});
async function visiter(nom, options) {
  const contexte = await navigateur.newContext({...options, locale: 'fr-FR'});
  const ouvrir = async chemin => {
    const p = await contexte.newPage(), ici = `${nom} /${chemin}`;
    p.on('pageerror', e => defauts.push(`${ici} : ${e.message}`));
    p.on('response', r => {  // les fonctions du dossier api/ ne tournent pas en local
      if (r.status() >= 400 && r.url().startsWith(adresse) && (enLigne || !r.url().includes('/api/'))) defauts.push(`${ici} : ${r.status()} ${r.url()}`);
    });
    await p.goto(`${adresse}/${chemin}`, {waitUntil: 'load'});
    return p;
  };
  const controler = async (p, ici) => {
    if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) defauts.push(`${ici} : la page déborde en largeur`);
    const texte = await p.evaluate(() => document.body.innerText);
    for (const m of texte.matchAll(/.{0,40}\b(NaN|undefined|Infinity)\b.{0,40}/g)) defauts.push(`${ici} : texte cassé « ${m[0]} »`);
  };

  const p = await ouvrir('');
  await p.waitForSelector('#load', {state: 'detached', timeout: 90000});
  // Même sol et mêmes égouts : une forte averse doit toucher plus de rues qu'une petite (le tableau en montre 15 au plus)
  await p.evaluate(() => document.getElementById('sT').click());
  const averse = async mm => {
    await p.evaluate(v => { const e = document.getElementById('pluie'); e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }, mm);
    await p.waitForTimeout(2500);
    return p.evaluate(() => ({pluie: document.getElementById('pv').textContent, rues: document.querySelectorAll('#rtab tbody tr').length, phrase: document.getElementById('brief').textContent}));
  };
  const petite = await averse(5), forte = await averse(45);
  console.log(nom, petite, forte);
  if (petite.pluie !== '5' || forte.pluie !== '45' || forte.rues < 10 || forte.rues <= petite.rues) defauts.push(`${nom} : la carte ne suit pas la pluie choisie`);
  // Un seul curseur de travaux : à 0 % rien ne change, et plus le taux monte, plus on évite de ruissellement
  const travaux = async v => {
    await p.evaluate(v => { const e = document.getElementById('taux'); e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); }, v);
    await p.waitForTimeout(2500);
    return p.evaluate(() => ({taux: document.getElementById('tauxV').textContent, evite: parseFloat(document.getElementById('fg').textContent.replace(/[^0-9,]/g, '').replace(',', '.')), surface: document.getElementById('tauxHa').textContent,
      choix: !document.getElementById('phs').hidden, apres: document.getElementById('ph1').classList.contains('on'), phrase: document.getElementById('brief').textContent}));
  };
  const [rien, moitie, tout] = [await travaux(0), await travaux(50), await travaux(100)];
  console.log(nom, rien, moitie, tout);
  if (rien.evite !== 0 || !(moitie.evite > 0) || !(tout.evite > moitie.evite)) defauts.push(`${nom} : le curseur de désimperméabilisation ne change pas le résultat`);
  // La carte suit le curseur ; le choix avant/après n'apparaît qu'avec des travaux
  if (rien.choix || !/sans travaux$/.test(rien.phrase) || !moitie.choix || !moitie.apres || !/après travaux \(50 %\)$/.test(moitie.phrase)) defauts.push(`${nom} : la carte ne passe pas « après travaux » avec le curseur`);
  await p.evaluate(() => document.getElementById('ph0').click());
  await p.waitForTimeout(2500);
  if (!/avant travaux$/.test(await p.locator('#brief').textContent())) defauts.push(`${nom} : impossible de revoir l'avant`);
  await travaux(0);
  // Trois états des égouts : mieux ils marchent, moins il y a de bâtiments touchés
  const egouts = async id => {
    await p.evaluate(id => document.getElementById(id).click(), id);
    await p.waitForTimeout(2500);
    return p.evaluate(() => +document.getElementById('fb').textContent.replace(/\D/g, ''));
  };
  const [satures, bons, moyens] = [await egouts('e0'), await egouts('e20'), await egouts('e10')];
  console.log(nom, 'bâtiments selon les égouts', {satures, moyens, bons});
  const prets = await p.evaluate(() => ['e0', 'e20'].every(i => !document.getElementById(i).disabled));   // grisés tant que leurs cartes ne sont pas calculées
  if (prets && !(satures > moyens && moyens > bons)) defauts.push(`${nom} : le choix des égouts ne change pas le résultat`);
  // Prévision : un seul choix, les deux cadres
  const duree = async h => {
    await p.evaluate(h => { document.getElementById('sP').click(); document.querySelector(`label[for=hz${h}]`).click(); }, h);
    await p.waitForTimeout(1000);
    return p.evaluate(() => document.querySelectorAll('#hyeto i').length);
  };
  const [h48, h24] = [await duree(48), await duree(24)];
  if (h48 !== 48 || h24 !== 24) defauts.push(`${nom} : choix 24 h / 48 h sans effet (${h24}, ${h48})`);
  // L'état des sols suit la météo : affiché avec sa date, sans réglage à la main
  const sols = await p.evaluate(() => ({etat: document.getElementById('sv').textContent, info: document.getElementById('solInfo').innerText, reglage: !!document.querySelector('#sol, #pre')}));
  console.log(nom, sols);
  if (!/^(sec|plutôt sec|moyen|humide|détrempé)$/.test(sols.etat) || sols.reglage || !(enLigne ? /^À jour/ : /^(À jour|Pas à jour)/).test(sols.info)) defauts.push(`${nom} : état des sols « ${sols.etat} », « ${sols.info} »`);
  await controler(p, `${nom} /`);
  await p.screenshot({path: `${dossier}/${nom}-carte.png`});

  for (const chemin of PAGES) {
    const q = await ouvrir(chemin);
    if (!(await q.locator('h1').first().innerText())) defauts.push(`${nom} /${chemin} : page vide`);
    await controler(q, `${nom} /${chemin}`);
    await q.close();
  }
}
await Promise.all([
  visiter('ordinateur', {viewport: {width: 1440, height: 900}}),
  visiter('telephone', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}),
]);
await navigateur.close(); serveur?.close();
if (defauts.length) { console.error('Défauts :\n- ' + defauts.join('\n- ')); process.exit(1); }
console.log('Tout est bon.');
