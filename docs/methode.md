# Méthode

Ce document détaille le calcul résumé dans le [README](../README.md). Il reprend le texte
de la fenêtre « Méthode » de la page, avec les valeurs utilisées.

## 1. La pluie, heure par heure

- **Averse type et pluies « tous les 10, 30 ou 100 ans »** : lois de Gumbel ajustées sur
  les maxima annuels de pluie en 1, 3, 6 et 24 h au poste Météo-France de
  Saint-Brieuc–Trémuson (1993-2026, années complètes à plus de 85 %). La pluie est répartie
  heure par heure, l'heure la plus forte au milieu.
- **Pluies mesurées** : pluies horaires réelles du même poste.
- **Prévision à 24 h et 48 h** : modèles Météo-France (AROME et ARPEGE) servis par
  Open-Meteo. Chaque valeur est la pluie de l'heure écoulée ; la fenêtre commence à l'heure
  en cours. Le site la lit une fois par heure (`site/api/prevision.js` et
  `site/api/_commune.js`) ; à défaut la page interroge Open-Meteo elle-même, puis vient la dernière copie gardée. Si aucune ne couvre la période, elle l'indique.

## 2. Ce qui ruisselle

Chaque mètre carré est classé à partir des photos aériennes de l'IGN (couleurs et proche
infrarouge), des bâtiments et des routes de la BD TOPO : imperméable (45 % de la commune),
végétation (49 %), sol nu (6 %). Les valeurs sont ensuite moyennées au pas de 2 m.

- **Surfaces imperméables** : ruissellement = pluie − 1,5 mm (petites flaques, mouillage).
- **Végétation et sol nu** : méthode des « numéros de courbe » du service américain de
  conservation des sols, avec 61 pour la végétation et 86 pour le sol nu, ajustés selon
  l'état des sols du moment (section 10), de sec à gorgé d'eau.
- **Égouts** : en zone bâtie seulement, une capacité en mm/h, choisie dans la page parmi
  trois hypothèses (saturés : 0 ; moyens : 10 ; en bon état : 20), est retirée heure par heure du ruissellement des surfaces imperméables.

## 3. Où l'eau coule

- **Zone calculée** : la commune et 1 km autour, pour compter l'eau qui arrive des communes
  voisines. La carte et tous les chiffres s'arrêtent aux limites de la commune (BD TOPO),
  plans d'eau et estuaire exclus. Un creux à cheval sur la limite est rempli en entier, mais
  seule sa partie dans la commune est montrée et comptée.

- Relief LiDAR HD de l'IGN (relevé par avion au pas de 50 cm), moyenné au pas de 2 m ; là où il
  n'est pas encore publié, RGE ALTI. À Saint-Brieuc, le LiDAR HD couvre toute la
  zone. Les bâtiments sont relevés de 1 m pour faire obstacle ; les cours d'eau de la BD TOPO
  sont creusés.
- Chaque carré envoie son eau vers le voisin le plus bas (méthode « D8 »). À plat, dans un
  creux rempli, l'eau va vers la sortie du creux par le chemin le plus direct, en
  contournant les bâtiments ; le calcul vérifie que rien ne se perd en route. Les surfaces amont sont cumulées séparément pour cinq groupes (imperméable
  en ville, imperméable hors ville, végétation et sol nu en ville, végétation hors ville,
  sol nu hors ville), ce
  qui permet à la page de recalculer le débit pour n'importe quelle pluie sans refaire le
  chemin de l'eau.
- Le débit de pointe vient du quart d'heure le plus intense.
- Hauteur d'eau : h = (Q · k / w)^0,6, où Q est le débit, k dépend de la pente et de la
  rugosité, et w la largeur sur laquelle l'eau s'étale. En ville,
  w = 8 · Q^0,4, borné entre 2 et 15 m.
- Les talwegs drainant plus de 1 km² sont écartés : ce sont des cours d'eau, hors sujet.

## 4. Où l'eau s'arrête

Les 4 300 creux du relief sont remplis dans l'ordre amont-aval : chacun reçoit son
ruissellement et le trop-plein des creux en amont, puis déborde vers l'aval une fois
plein. Les 44 creux de plus de 2,5 m (par exemple remblais de la voie ferrée et de la N12, carrière)
sont ignorés.

## 5. Désimperméabiliser

- **Un seul taux**, de 0 à 100 %, s'applique à toutes les surfaces imperméables des zones
  bâties, hors routes et toits (cours, parkings, places, allées, terrasses) : 397 ha.
- **Repères sur la carte** : 42 cours d'école, parkings et places, entourés d'un trait de
  couleur, suivent le même taux que le reste. Ces sites sont repérés dans la BD TOPO de l'IGN
  (zones « Enseignement primaire », équipements « Parking », espaces publics de type
  place ou esplanade), dont le contour est connu. Les parcs et squares, surtout verts,
  ne sont pas retenus, ni les parkings que l'IGN ne marque que d'un carré de 5 m. On y
  retient les mètres carrés imperméables d'après les photos, hors bâtiments et hors d'une
  bande de 2 m autour d'eux (débords de toit, murs) : 15 ha, dont 14 ha déjà comptés dans
  les 397 ha (le reste est hors des zones bâties ou sur des rues).
- La part transformée passe du groupe « imperméable en ville » au groupe « végétation
  et sol nu en ville », dans les débits cumulés comme dans les creux. Elle absorbe ensuite comme un
  jardin.

## 6. Ce que la page affiche

- Hauteur d'eau en 5 classes, de 2 cm à plus de 50 cm.
- Bâtiments avec 20 cm d'eau ou plus contre un mur.
- Mètres de rue sous plus de 10 cm et 20 cm d'eau, dans la zone choisie.
- Volumes ruisselé, envoyé aux égouts et resté en surface, sur toute la commune.
- Fond de carte : vue d'ensemble au pas de 2 m, puis tuiles de 1 km au pas de 1 m chargées
  en zoomant (`site/fond/`).

## 7. Vue 3D

- Relief : le même relief au pas de 2 m que le calcul, découpé en tuiles de 500 m.
- Bâtiments : contours et hauteurs de la BD TOPO (838 bâtiments sans hauteur connue
  reçoivent 6 m, et 2,5 m au moins pour tous). Chacun est posé sur le point le plus bas du
  relief affiché sous son contour ; sur une pente exagérée, son toit garde au moins 60 % de
  sa hauteur au-dessus du point le plus haut, pour ne pas disparaître dans la pente. Les
  bâtiments coupés par le bord de la vue sont découpés au bord.
- L'eau et les surfaces imperméables sont exactement celles de la carte à plat, posées sur
  le relief. Les bâtiments en rouge sont ceux comptés comme ayant 20 cm d'eau ou plus
  contre un mur.
- Le relief est à l’échelle réelle par défaut (×2 ou ×3 au choix) ; les bâtiments gardent leur hauteur réelle.

## 8. Profil de rue

- Tracé : les tronçons BD TOPO portant le nom de la rue sont reliés en réseau ; on garde le
  plus long chemin qui les parcourt, orienté du bout le plus haut (amont) vers le plus bas
  (aval). Une rue en fourche n'est donc montrée que sur sa branche la plus longue.
- Altitude : relief au pas de 2 m, lu tous les 2 m le long du tracé.
- Hauteur d'eau : celle de la carte, la plus forte dans un carré de 6 m autour de chaque
  point du tracé (hors bâtiments). En pointillés : la même pluie avant travaux.
- Points rouges : bâtiments avec 20 cm d'eau ou plus contre un mur, à moins de 8 m du tracé.

## 9. Limites

- Pas de comparaison avec des inondations observées.
- Trottoirs, bordures et grilles d'égout ne sont pas représentés un par un ; la capacité
  réelle des égouts est inconnue.
- Toute la surface amont est supposée donner en même temps (pas de temps de parcours).
- L'état des sols est une valeur moyenne calculée, pas une mesure dans le sol, et il est le
  même dans toute la commune.

## 10. État des sols du jour

`site/api/sols.js` le recalcule une fois par heure, avec la pluie tombée jusque-là. Les mesures
sont relues chaque matin (passages programmés dans `site/vercel.json`). La carte utilise toujours
cette valeur, quelle que soit la pluie choisie : il n'y a pas de réglage à la main. Un orage passé
est donc rejoué sur les sols d'aujourd'hui, pas sur ceux du jour de l'orage. Si le calcul du jour
manque, la page garde la dernière valeur connue, avec sa date et la mention « Pas à jour ». Sans
calcul prévu pour le lieu, elle prend un sol moyen (0,5) et le dit.

- Modèle : réservoir de sol de GR4J (INRAE), au pas de temps du jour, capacité 260 mm, valeur
  calée sur le bassin voisin de l'Urne ; évaporation d'après la température (Oudin).
- Données : pluie et température quotidiennes de Météo-France au poste de Trémuson (fichier
  public, environ deux jours de retard), puis Open-Meteo jusqu'à l'heure en cours. Pour le jour entamé,
  l'évaporation et le drainage sont comptés au prorata des heures écoulées depuis 6 h (UTC).
- Échelle : 0, 0,5 et 1 sont les réserves dépassées 9 fois sur 10, 1 fois sur 2 et 1 fois sur
  10 d'octobre à mars, de 1994 à 2026 (32, 67 et 78 % de la capacité ; script
  `chaine/reperes_sols.py`).
- Vérification : sur ces hivers, écart moyen de 0,05 avec le même calcul fait sur l'Urne
  (corrélation 0,98). Le résultat ne dépend plus de la valeur de départ après un an.
