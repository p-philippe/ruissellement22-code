# Faire ce site pour votre ville

**Copiez ce message dans votre assistant IA, avec le nom de votre ville. C'est tout.**

> Fais le site Ruissellement22 de Vannes en suivant https://ruissellement22.vercel.app/procedure.html

L'assistant lit la page, récupère le calcul, le lance (quelques heures), vous montre la carte
et propose de la mettre en ligne. Il doit pouvoir lancer des programmes sur un ordinateur
(par exemple Mistral Vibe, Claude Code, l'application Claude pour ordinateur ou Codex, de
ChatGPT) : une simple discussion
dans un navigateur ne suffit pas.

- Exemple en ligne (Saint-Brieuc) : <https://ruissellement22.vercel.app>
- Page à donner à l'assistant : <https://ruissellement22.vercel.app/procedure.html>

La suite de ce document décrit ce que fait l'assistant, pour qui voudrait le faire à la main.

| Périmètre | Calcul | Site obtenu |
|---|---|---|
| carré de 1 à 6 km de côté | de moins d'une heure à une journée, selon la taille | 5 à 40 Mo, sans serveur |
| commune entière, jusqu'à 10 km de côté | environ 5 heures pour 20 km² sur 4 cœurs | 15 à 60 Mo, sans serveur |

## 1. Ce qu'il faut

- Un ordinateur (Windows, Mac ou Linux) relié à internet, avec Python 3.10 ou plus récent
  et un compilateur C (`gcc`). Sous Windows, le plus simple est WSL.
- Environ 1,5 à 3 Go de place libre (les pluies horaires du département pèsent 300 à 600 Mo)
  et 4 Go de mémoire (un carré de 6 km de côté en demande 2,6 Go et 7 minutes ; prévoir 8 Go pour une commune entière).
- Aucune clé ni compte : photos aériennes, relief, bâtiments et rues viennent de l'IGN
  (Géoplateforme), les pluies de Météo-France (data.gouv.fr).

## 2. Récupérer le calcul

```bash
git clone https://github.com/p-philippe/ruissellement22-code.git
```

```bash
cd ruissellement22-code
```

```bash
python -m pip install -r requirements.txt
```

Sous Mac ou Linux, écrire `python3` au lieu de `python` si besoin.

## 3. Choisir le périmètre et lancer le calcul

```bash
python chaine/lancer.py --commune "Morlaix" --taille 3
```

Le périmètre est un carré de `--taille` km centré sur la mairie. Avec `--entiere` à la place
de `--taille`, c'est toute la commune, et elle seule : l'eau est calculée 1 km plus loin que
ses limites, pour compter ce qui arrive des communes voisines, mais la carte et les chiffres
s'arrêtent à la commune. Autres façons de le choisir :

| Option | Exemple |
|---|---|
| une adresse | `--adresse "place du Martray, Saint-Brieuc"` |
| un point GPS | `--gps 48.578,-3.829` |
| un rectangle | `--largeur 4 --hauteur 3` |
| des coordonnées Lambert 93 | `--zone 195900,6851600,197900,6853600` |
| deux communes du même nom | `--departement 29` |
| le nom affiché | `--nom "Morlaix centre"` |
| un carré de 1 km compté à part (jusqu'à six) | `--secteur "Gare" 48.577,-3.832` |

Le calcul crée `perimetres/morlaix.json`, enchaîne les quinze étapes de `chaine/` en
affichant leur avancement, et écrit le site dans `sites/morlaix/`. L'étape 10, qui simule l'écoulement de l'eau, est de loin la plus longue ; interrompue, elle
reprend où elle en était. S'il s'arrête (coupure
réseau, service momentanément indisponible), il donne la commande pour reprendre, par
exemple :

```bash
python chaine/lancer.py perimetres/morlaix.json --depuis 8
```

## 4. Regarder le résultat

```bash
python -m http.server -d sites/morlaix 8000
```

Puis ouvrir <http://localhost:8000>.

## 5. Mettre le site en ligne

Le dossier `sites/morlaix/` est un site complet, sans serveur ni base de données :

- **Vercel** (gratuit) : `npx vercel deploy sites/morlaix --prod`, ou glisser le dossier
  dans un nouveau projet sur vercel.com ;
- **Netlify** (gratuit) : glisser le dossier sur <https://app.netlify.com/drop> ;
- tout hébergeur de pages fixes : copier le contenu du dossier par FTP.

La prévision de pluie se met à jour à chaque ouverture de la page.

## 6. Affiner (facultatif)

Tout ce qui est propre au lieu est dans `perimetres/morlaix.json` :

| Champ | Rôle |
|---|---|
| `nom` | nom affiché |
| `commune` | code INSEE : carte et chiffres limités à cette commune (facultatif) |
| `zone` | x0, y0, x1, y1 en Lambert 93, multiples de 2 m |
| `departement` | département des pluies horaires |
| `poste`, `poste_nom` | poste Météo-France de référence (choisi d'office : le plus proche ayant au moins 10 ans de pluie horaire) |
| `prevision` | latitude et longitude de la prévision |
| `secteurs` | carrés comptés à part : `{"nom": …, "zone": [x0, y0, x1, y1]}` |
| `exutoire` | où rejoint l'eau, en toutes lettres (ex. « le Gouët ou la mer ») |
| `creux_ignores` | nature des creux de plus de 2,5 m écartés (remblais, carrières) |
| `sol_aujourdhui` | `{"valeur": 0.24, "date": "2026-12-18", "origine": "…"}` : état des sols utilisé par la carte et affiché avec cette date (0 sec, 1 détrempé) ; sans lui, sol moyen |
| `lecture_commune` | adresse d'une lecture horaire partagée avec d'autres sites (facultatif). Sans elle, le site interroge Open-Meteo |
| `avis` | `true` : montre le bouton « Avis » (demande la fonction `site/api/avis.js`, voir le README) |

Puis relancer à partir de l'étape 12 (une à deux minutes) ; à partir de 00 si la zone change,
de 08 si le poste change :

```bash
python chaine/lancer.py perimetres/morlaix.json --depuis 12
```

## 7. À savoir

- C'est un **démonstrateur** : des ordres de grandeur, pas encore comparés à des
  inondations observées. Il ne remplace ni le plan de prévention des risques, ni une étude
  de réseau d'eaux pluviales.
- France métropolitaine seulement (Lambert 93, données IGN). Les débordements de rivières
  ne sont pas traités.
- Sources, déjà citées sur la page : IGN (BD ORTHO, LiDAR HD, RGE ALTI, BD TOPO, licence ouverte
  Etalab 2.0), Météo-France (pluies horaires, licence ouverte Etalab 2.0), prévision
  Météo-France via Open-Meteo (CC BY 4.0).
- La méthode est détaillée dans [methode.md](methode.md).
