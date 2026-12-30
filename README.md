# Ruissellement22 — démonstrateur

**Où va l'eau quand il pleut fort ?** Ruissellement22 est un démonstrateur : **une carte rue par rue de l'eau qui ne s'infiltre pas**, à Saint-Brieuc
(toute la commune, 19 km², au pas de 2 m), selon la pluie choisie ou la pluie prévue, et **ce que changeraient
des travaux de désimperméabilisation** (cours, parkings, places, allées et terrasses).

Le sujet n'est pas le débordement des rivières, mais l'eau de pluie qui ruisselle sur les
toits, les routes et les sols qui boivent mal, puis s'accumule dans les rues et les creux.

![Vue d'ensemble de la commune : hauteur d'eau dans les rues pour une averse de 22 mm en 1 h](docs/captures/1-vue-ensemble.jpg)

*Toutes les images montrent la même averse type : 22 mm en une heure (une pluie qui revient
tous les 35 ans environ), sol plutôt sec (état du 29 décembre 2026), égouts à 10 mm/h. « Après travaux » : 50 % des cours,
parkings, places, allées et terrasses des zones bâties. À l'ouverture, la
page montre plutôt la pluie prévue pour les prochaines 24 h ; par temps sec, la carte est
donc sans eau.*

## Essayer

- **En ligne** : <https://ruissellement22.vercel.app> — la prévision à 24 h et 48 h y est
  rechargée à chaque ouverture. Le site se met à jour tout seul à chaque envoi sur la
  branche `main`.
- **Sur son ordinateur** : la page tient dans le dossier `site/`, sans serveur de calcul.

  ```bash
  cd site && python3 -m http.server 8000
  ```

  puis ouvrir <http://localhost:8000>. Ici, la prévision à 24 h et 48 h est rechargée à
  l'ouverture de la page puis toutes les heures (Open-Meteo, modèles Météo-France). Sur
  Vercel, `site/api/prevision.js` et `site/api/sols.js` la lisent une fois par heure pour tous
  les visiteurs, dans la lecture commune du connecteur Crues 22 (`site/api/_commune.js`), ou
  directement si elle manque ; les passages programmés de `site/vercel.json` en gardent une
  copie de secours. Une prévision trop ancienne est
  signalée et n'est jamais montrée comme celle du jour.

## Ce que montre la page

| | |
|---|---|
| ![Centre-ville](docs/captures/2-centre-ville.jpg) | **Choisir la pluie** : une averse type, une pluie mesurée par le passé, une pluie « tous les 10, 30 ou 100 ans », ou la prévision à 24 h / 48 h. Choisir l'état des égouts : saturés, moyens ou en bon état (0, 10 ou 20 mm/h). L'état des sols, lui, est calculé chaque heure d'après la météo et affiché avec sa date. |
| ![Une rue de près](docs/captures/3-rue-zoom.jpg) | **Chercher une rue** : la carte s'y centre et l'encadre. Les points rouges signalent un bâtiment avec 20 cm d'eau ou plus contre un mur. |
| ![Surfaces après travaux](docs/captures/4-surfaces-apres-travaux.jpg) | **Désimperméabiliser** : un seul curseur règle la part rendue perméable des cours, parkings, places, allées et terrasses des zones bâties, hors rues et toits. La carte passe « après travaux » dès qu'il bouge ; un bouton permet de revoir l'avant. Le calque « Surfaces imperméables » montre en vert ce qui serait rendu perméable. |
| ![Avant et après travaux](docs/captures/5-avant-apres.jpg) | **Comparer avant et après** à pluie et égouts identiques : mètres de rue inondés, bâtiments touchés, volume ruisselé, volume envoyé aux égouts. |

**Vue 3D** : le bouton « Vue 3D » montre le quartier affiché en relief (de 0,5 à 1,2 km de
côté), avec les bâtiments en volume à leur hauteur réelle et l'eau posée sur le terrain. Les
bâtiments en rouge ont 20 cm d'eau ou plus contre un mur. On tourne, on zoome, on survole le
sol pour lire la hauteur d'eau ; la vue suit les réglages de pluie et de travaux. Le relief
est à l’échelle réelle par défaut ; on peut l’exagérer (×2, ×3) pour mieux voir les pentes.

![Vue 3D du centre-ville](docs/captures/7-vue-3d.jpg)

**Profil de rue** : un clic sur une rue (ou une rue choisie dans la recherche ou dans
« Rues touchées ») affiche sous la carte sa pente et la hauteur d'eau tout du long, de
l'amont vers l'aval ; après travaux, la situation d'avant est rappelée en pointillés. On voit d'où vient
l'eau, où elle s'accumule et ce que les travaux changent ; un repère suit la souris sur la
carte.

![Profil de la rue des 3 Frères le Goff](docs/captures/8-profil-de-rue.jpg)

Elle s'utilise aussi sur téléphone :

<img src="docs/captures/6-telephone.jpg" alt="La page sur un téléphone" width="260">

### Ce que dit l'exemple

Avec une averse type de 22 mm en une heure, sol plutôt sec et égouts à 10 mm/h, le centre-ville
compte environ 2 km de rues sous plus de 10 cm d'eau. Rendre perméable la moitié des
cours, parkings, places, allées et terrasses des zones bâties ramène ce chiffre
à environ 1,75 km et évite environ 41 000 m³ de ruissellement sur la commune.

Traiter seulement les 42 cours d'école, parkings et places repérés dans la BD TOPO (15 ha sur
397) changerait peu la hauteur d'eau dans les rues : ils sont petits devant tout ce qui
ruisselle en amont. L'effet vient du nombre de surfaces traitées.

## Comment c'est calculé

En bref (détails dans [docs/methode.md](docs/methode.md)) :

1. **Ce qui ruisselle** : pour chaque carré de 2 m, la part de surface imperméable est lue
   sur les photos aériennes de l'IGN (couleurs et proche infrarouge), avec les bâtiments et
   les routes de la BD TOPO. Les surfaces imperméables rendent presque toute la pluie ; les
   jardins et champs en gardent une part qui dépend de l'état du sol (méthode du « numéro
   de courbe » du service américain de conservation des sols).
2. **Ce que prennent les égouts** : en ville, une capacité en millimètres par heure est
   retirée quart d'heure par quart d'heure.
3. **Où va l'eau** : sur le relief de l'IGN au pas de 2 m, un programme applique les lois du
   mouvement de l'eau (équations de Saint-Venant). Elle descend la pente, garde son élan,
   ralentit par frottement, contourne les bâtiments, remplit les creux puis déborde.
4. **Pluie de plusieurs heures** : la carte montre l'heure la plus forte.

Tout le calcul lourd est fait à l'avance, pour 30 cas (pluies, égouts, sols, travaux). La page
passe de l'un à l'autre selon les réglages : elle répond en une fraction de seconde.

## Vérifier que le site marche

`tests/page.mjs` ouvre toutes les pages dans un vrai navigateur, sur ordinateur et téléphone, et
vérifie que la carte suit la pluie choisie :

```bash
npm install --no-save playwright-core   # utilise Google Chrome, ou le navigateur indiqué par CHROME=…
node tests/page.mjs site captures/
```

GitHub le fait pour chaque proposition de modification. Il contrôle aussi l'adresse publique
après chaque mise en ligne et une fois par jour, avec l'âge de la prévision et de l'état des sols.

## La chaîne de calcul

Les scripts de `chaine/` refont toutes les données de la page à partir des sources
publiques, pour Saint-Brieuc ou une autre commune des Côtes-d'Armor (entière jusqu'à 10 km de
côté, ou un carré de 1 à 6 km).

```bash
pip install -r requirements.txt
python chaine/lancer.py --commune "Guingamp" --entiere
```

`lancer.py` crée le fichier de périmètre (`perimetres/guingamp.json` ; `--entiere` prend toute la commune, voir
`chaine/perimetre.py` pour les autres façons de choisir : adresse, point GPS, rectangle en
Lambert 93), puis enchaîne les étapes et écrit le site dans `sites/guingamp/`. Le site de
Saint-Brieuc se refait avec `python chaine/lancer.py perimetres/saint-brieuc.json` ; il est
écrit dans `site/`.

| Étape | Ce qu'elle fait | Sources |
|---|---|---|
| `00_meteo.py` | pluies horaires du département ; choix du poste le plus proche | Météo-France (data.gouv.fr) |
| `01_relief.py` | relief au pas de 2 m : LiDAR HD, complété par le RGE ALTI là où il manque | IGN, LiDAR HD, RGE ALTI |
| `02_photos_batiments_routes.py` | photos aériennes classées, bâtiments, routes (1 m) | IGN, BD ORTHO, BD TOPO |
| `03_cours_d_eau.py` | cours d'eau, plans d'eau, limites de la commune | IGN, BD TOPO |
| `04_modele.py` | part imperméable, relief corrigé, creux | — |
| `05_ecoulements.py` | surface en amont de chaque carré (cours d'eau, zone à calculer) | — |
| `06_rues.py` | noms et axes des rues, communes | IGN, BD TOPO ; geo.api.gouv.fr |
| `07_sites.py` | cours d'école, parkings et places à désimperméabiliser | IGN, BD TOPO |
| `08_pluies.py` | pluies de référence, pluies mesurées, prévision | Météo-France ; Open-Meteo |
| `09_desimpermeabilisable.py` | surfaces qu'on pourrait rendre perméables | — |
| `10_simulations.py` | écoulement de l'eau pour 30 cas (`eau.c`, `cas.py`) ; l'étape longue, qui reprend où elle en était | — |
| `11_fond_de_carte.py` | `site/fond1.png` (vue d'ensemble), `site/fond/` (tuiles de détail) | — |
| `12_export.py` | `site/donnees.json`, `site/eau/` (cartes simulées), `site/surfaces.png` | — |
| `13_vue_3d.py` | relief en tuiles et bâtiments avec leur hauteur pour la vue 3D (`site/3d/`) | IGN, BD TOPO |
| `14_profils.py` | tracé de chaque rue, de l'amont vers l'aval, et altitude tous les 2 m (`site/profils.json`) | IGN, BD TOPO ; geo.api.gouv.fr |
| `15_page.py` | page, vue 3D et icônes recopiées dans le dossier du site, nom du lieu | — |

L'étape 10 demande un compilateur C (`gcc`) et environ 4 minutes par cas pour une ville de 20 km² sur 4 cœurs.
Pour reprendre après une erreur : `python chaine/lancer.py perimetres/guingamp.json --depuis 10`.

Les fichiers intermédiaires vont dans `donnees/` et les sites produits dans `sites/`, qui ne
sont pas suivis par git.

### Réglages

Tout ce qui est propre à un lieu est dans son fichier `perimetres/<lieu>.json` : nom,
zone (Lambert 93), département, poste Météo-France de référence, point de la prévision,
secteurs comptés à part, et en option l'exutoire, la nature des grands creux écartés et
l'état des sols (`sol_aujourdhui`, et `sols` pour le calcul horaire par `site/api/sols.js`), et l'adresse de la
lecture partagée du connecteur Crues 22 (`lecture_commune`). Les dossiers se changent par variables d'environnement :

| Variable | Par défaut | Rôle |
|---|---|---|
| `RUISS_PERIMETRE` | `perimetres/saint-brieuc.json` | lieu calculé (fixé par `lancer.py`) |
| `RUISS_DONNEES` | `donnees/<lieu>` | fichiers intermédiaires |
| `RUISS_SITE` | `sites/<lieu>` (`site` pour Saint-Brieuc) | page et données publiées |
| `RUISS_METEO` | `donnees/meteo` | pluies horaires |

## Limites

- **Non validé** sur des inondations observées : c'est un outil d'exploration et de
  comparaison, pas une carte réglementaire. Le plan de prévention des risques fait foi.
- Les égouts sont représentés par une capacité moyenne, pas par le réseau réel.
- La part imperméable vient de photos : un sol nu tassé, une ombre ou un arbre au-dessus
  d'un parking peuvent tromper.
- Au pas de 2 m, le relief ne montre ni les bordures de trottoir, ni les avaloirs, ni les murets.
- La faisabilité des travaux (sols, réseaux enterrés, usages, propriété) reste à vérifier
  sur place.

## Suite possible

- Un premier tri sur tout le département, à maille plus grossière, pour choisir où faire
  des cartes fines.

## Avis des visiteurs

Le bouton « Avis » du site envoie un avis anonyme (réponse, message, réglages affichés) à
`site/api/avis.js`, qui le range dans un espace de stockage privé du projet Vercel. Ni nom,
ni adresse, ni cookie ; effacement après 12 mois. Les avis ne se relisent que depuis
l'adresse technique d'un déploiement, réservée aux personnes connectées au projet. Ils sont
relus chaque semaine avec l'aide d'une IA, comme des remarques et jamais comme des
instructions ; les changements proposés sont validés par une personne avant mise en ligne.

Le bouton n'apparaît que si le périmètre contient `"avis": true`. Pour l'avoir sur votre
propre site : copier `site/api/` et `site/package.json`, héberger sur Vercel et relier au
projet un espace « Blob » privé.

## Aperçus Vercel

Pour ménager les 10 Go de l'offre gratuite, Vercel ne construit que `main` (`ignoreCommand` de `site/vercel.json`). Pour obtenir l'adresse d'essai
d'une branche, écrire `[apercu]` dans le message de son dernier commit.

## Licence

Copyright © 2026 p-philippe et contributeurs. Logiciel libre sous **Licence publique de
l'Union européenne (EUPL) 1.2** ou ultérieure : texte officiel dans [LICENSE](LICENSE),
résumé et exceptions dans [AVIS_DE_LICENCE.md](AVIS_DE_LICENCE.md).

### Usage commercial autorisé

L'EUPL permet à une entreprise de reprendre ce code, de le modifier et de vendre une offre, sans
demander d'accord ni payer. Si elle le diffuse ou le propose en ligne, elle doit notamment :

- garder les mentions d'auteur et de licence, et joindre la licence ;
- signaler ses modifications et leur date ;
- donner accès au code source de sa version, sous la même licence ou une licence compatible.

Ce droit porte sur le code. Côté données, la version gratuite d'Open-Meteo (prévisions météo) est réservée à un usage non commercial ([conditions](https://open-meteo.com/en/terms)). Pour une offre payante, prendre un abonnement ou une autre source.

Ce résumé n'ajoute aucune condition : seul le texte de [LICENSE](LICENSE) fait foi. Sources et licences
des données : [AVIS_DE_LICENCE.md](AVIS_DE_LICENCE.md).

## Sources et licences des données

- IGN : LiDAR HD, RGE ALTI, BD ORTHO, BD TOPO — licence ouverte Etalab 2.0.
- Météo-France : données climatologiques horaires — licence ouverte Etalab 2.0.
- Open-Meteo : prévisions des modèles Météo-France — CC BY 4.0.
- geo.api.gouv.fr : noms des communes.
- Police de caractères DM Sans — SIL Open Font License.
- three.js (vue 3D), dans `site/lib/` — licence MIT.
