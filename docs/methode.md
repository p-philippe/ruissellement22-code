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
  en cours. Le site la lit une fois par heure (`site/api/prevision.js`), dans la lecture commune du
  connecteur Crues 22 (`site/api/_commune.js`) ; à défaut il interroge Open-Meteo lui-même, puis la page le
  fait, puis vient la dernière copie gardée. Si aucune ne couvre la période, elle l'indique.

## 2. Ce qui ruisselle

Chaque mètre carré est classé à partir des photos aériennes de l'IGN (couleurs et proche
infrarouge), des bâtiments et des routes de la BD TOPO : imperméable (45 % de la commune),
végétation (49 %), sol nu (6 %). Les valeurs sont ensuite moyennées au pas de 2 m.

- **Surfaces imperméables** : ruissellement = pluie − 1,5 mm (petites flaques, mouillage).
- **Végétation et sol nu** : méthode des « numéros de courbe » du service américain de
  conservation des sols, avec 61 pour la végétation et 86 pour le sol nu, ajustés selon
  l'état des sols du moment (section 10), de sec à gorgé d'eau.
- **Égouts** : en zone bâtie seulement, une capacité en mm/h, choisie dans la page parmi
  trois hypothèses (saturés : 0 ; moyens : 10 ; en bon état : 20), est retirée du ruissellement quart d'heure par quart d'heure.

## 3. Où l'eau coule et s'arrête

- **Zone calculée** : la commune et 1 km autour, pour compter l'eau qui arrive des communes
  voisines. La carte et tous les chiffres s'arrêtent aux limites de la commune (BD TOPO),
  plans d'eau et estuaire exclus.
- Relief LiDAR HD de l'IGN (relevé par avion au pas de 50 cm), moyenné au pas de 2 m ; là où il
  n'est pas encore publié, RGE ALTI. À Saint-Brieuc, le LiDAR HD couvre toute la
  zone. Les bâtiments sont des murs ; les cours d'eau de la BD TOPO
  sont creusés.
- **Lois appliquées** : équations de Saint-Venant à deux dimensions (conservation de la masse et de
  la quantité de mouvement). L'eau descend la pente, garde son élan, ralentit par frottement,
  contourne les murs, remplit les creux et déborde. Tout changement de direction vient donc de la
  pente, d'un mur ou d'un débordement.
- **Résolution** (`chaine/eau.c`) : volumes finis sur la grille de 2 m, flux HLL, traitement de la
  pente de Chen et Noelle (2017), frottement de Manning (0,016 sur sol imperméable, 0,05 sur
  végétation et sol nu), pas de temps adapté à la vitesse de l'eau, zone par zone (32 × 64 cellules), vitesse limitée à 4 m/s.
- **Pluie de l'heure** : 1/6, 1/2, 1/6 et 1/6 de la hauteur dans les quatre quarts d'heure. L'eau
  des toits rejoint le carré libre le plus proche, au pied du mur.
- La carte garde la hauteur la plus forte atteinte dans chaque carré pendant l'heure de pluie et le
  quart d'heure qui suit (l'eau monte encore dans certains creux).
- L'eau disparaît du calcul dans les talwegs drainant plus de 1 km² (cours d'eau, hors sujet), au
  pied des remblais qui forment des creux de plus de 2,5 m (voie ferrée, N12, carrière : l'eau est
  supposée passer par un ouvrage) et au bord de la zone calculée.
- Les cours sans sortie au pas de 2 m sont traitées comme les toits : leur eau rejoint la rue.

## 4. Des cartes préparées à l'avance

Une carte demande plusieurs minutes de calcul. `chaine/10_simulations.py` en prépare 30 :
10, 20, 30 et 45 mm en une heure, égouts à 0, 10 et 20 mm/h, sol sec ou détrempé, puis 20 et 45 mm
avec 100 % de travaux sur sol sec, pour chaque état des égouts. À Saint-Brieuc, 26 mm en une heure
reviennent en moyenne tous les 100 ans ; au-delà de 45 mm, la carte reste celle de 45 mm. La page ne
propose que les états des égouts dont toutes les cartes sont calculées.

- **Entre deux pluies**, la page interpole la hauteur d'eau selon le volume qui ruisselle.
- **Entre deux sols**, elle les mélange pour que jardins et champs rendent autant d'eau que le sol
  du moment pendant l'heure montrée.
- **Pluie de plusieurs heures** : la carte est celle de l'heure la plus forte, sur un sol mouillé
  par la pluie tombée avant, détrempé au plus : après une très longue pluie d'hiver, l'eau venue des
  jardins et des champs est donc sous-estimée. Les volumes portent sur toute la pluie.
- **Contrôle de l'interpolation** : une carte simulée à part (40 mm, sol « plutôt sec », égouts à 10 mm/h)
  a été comparée à la carte interpolée. Dans les rues, l'écart est de 0,25 cm en moyenne, et de moins
  de 1 cm sur 95 % des points.

**Contrôles du calcul** : eau au repos sur un relief accidenté (elle reste immobile), rupture de
barrage sur fond mouillé et sec (0,4 à 0,8 cm d'écart moyen avec la solution exacte), écoulement
régulier sur des pentes de 0,5 à 10 % (à 1 cm près), volume d'eau conservé. Sur une rue en biais par
rapport à la grille, la hauteur est un peu surestimée (6 à 8 cm au lieu de 5,5). Au centre-ville,
pour 40 mm, le même calcul au pas de 1 m s'écarte de moins de 5 cm sur 97 % des points des rues.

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
- La part transformée est comptée comme de la végétation : elle absorbe et freine l'eau comme un
  jardin. Deux pluies (20 et 45 mm) sont simulées avec 100 % de travaux ; la baisse est
  proportionnelle au taux choisi.

## 6. Ce que la page affiche

- Hauteur d'eau en 5 classes, de 2 cm à plus de 50 cm.
- Bâtiments avec 20 cm d'eau ou plus contre un mur, sur au moins 5 carrés de 2 m.
- Mètres de rue sous plus de 10 cm et 20 cm d'eau, dans la zone choisie : longueur mesurée sur
  l'axe des rues et routes de la BD TOPO (chemins, sentiers et ponts exclus), avec la hauteur la
  plus forte dans un carré de 6 m.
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
- Pluie de plusieurs heures : la carte montre l'heure la plus forte. L'eau déjà présente dans
  les rues et les creux au début de cette heure n'est pas ajoutée.
- Les cours fermées au pas de 2 m sont supposées se vider vers la rue.
- Entre deux cas simulés, la hauteur d'eau est interpolée.
- L'état des sols est une valeur moyenne calculée, pas une mesure dans le sol, et il est le
  même dans toute la commune.

## 10. État des sols du jour

`site/api/sols.js` le recalcule une fois par heure, avec la pluie tombée jusque-là. Les mesures
sont relues chaque matin (passages programmés dans `site/vercel.json`). La carte utilise toujours
cette valeur, quelle que soit la pluie choisie : il n'y a pas de réglage à la main. Un orage passé
est donc rejoué sur les sols d'aujourd'hui, pas sur ceux du jour de l'orage. Si le calcul du jour
manque, la page garde la dernière valeur connue, avec sa date et la mention « Pas à jour ». Sans
calcul prévu pour le lieu, elle prend un sol moyen (0,5) et le dit.

- Point de départ : indice d'humidité des sols de Météo-France (SIM2, carré de 8 km, la veille au
  mieux), lu par le connecteur Crues 22 et partagé avec Crues 22 et Eau 22. Il est placé parmi les
  hivers passés (0,38, 0,82 et 0,99 : dépassé 9 fois sur 10, 1 fois sur 2 et 1 fois sur 10 d'octobre
  à mars, 1995-2026), puis la réserve ci-dessous le prolonge jusqu'à l'heure en cours. Essai sur
  1995-2026 : écart moyen de 0,01 avec l'indice du lendemain et 0,03 après 7 jours. La réserve seule
  donnait le même état en moyenne (corrélation 0,96), avec un écart de 0,08 en hiver. Si l'indice
  manque ou a plus de 7 jours, le calcul part des mesures de Trémuson, comme avant.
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
