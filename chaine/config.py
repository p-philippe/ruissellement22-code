"""Réglages communs à toute la chaîne de calcul.

Tout ce qui est propre à un lieu est dans un fichier de périmètre (perimetres/*.json),
choisi par la variable RUISS_PERIMETRE (par défaut perimetres/saint-brieuc.json) :

    RUISS_PERIMETRE=perimetres/lannion.json  python chaine/04_modele.py

Le plus simple est de passer par chaine/lancer.py, qui crée le fichier et enchaîne les
étapes. Chaque étape lit et écrit ses fichiers intermédiaires dans DONNEES (par défaut
donnees/<lieu>) ; le site est écrit dans SITE (par défaut sites/<lieu>, ou le
« dossier_site » du périmètre). Les deux se changent par RUISS_DONNEES et RUISS_SITE.
"""
import json, os
from noms import slug

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER_PERIMETRE = os.path.join(RACINE, os.environ.get('RUISS_PERIMETRE', 'perimetres/saint-brieuc.json'))
P = json.load(open(FICHIER_PERIMETRE, encoding='utf-8'))


NOM = P['nom']
LIEU = slug(NOM)
DONNEES = os.path.join(RACINE, os.environ.get('RUISS_DONNEES', 'donnees/' + LIEU)) + '/'
SITE = os.path.join(RACINE, os.environ.get('RUISS_SITE', P.get('dossier_site') or 'sites/' + LIEU)) + '/'
METEO = os.path.join(RACINE, os.environ.get('RUISS_METEO', 'donnees/meteo')) + '/'
MODELE_SITE = os.path.join(RACINE, 'site') + '/'     # page, vue 3D et icônes, recopiées par 15_page.py

# Zone affichée par la page, en Lambert 93 (mètres) : x0, y0, x1, y1, multiples de 2 m.
PAGE = tuple(int(v) for v in P['zone'])
assert PAGE[2] > PAGE[0] and PAGE[3] > PAGE[1] and all(v % 2 == 0 for v in PAGE), 'zone mal formée'
# « commune » : code INSEE. L'eau est alors calculée 1 km plus loin que la zone affichée, pour
# compter ce qui arrive des communes voisines, mais montrée et comptée dans la commune seule.
COMMUNE = P.get('commune')
MARGE = int(P.get('marge', 1000 if COMMUNE else 0))
ZONE = (PAGE[0] - MARGE, PAGE[1] - MARGE, PAGE[2] + MARGE, PAGE[3] + MARGE)      # zone calculée
OX = OY = MARGE // 2                                             # décalage page → calcul, en cellules
WP, HP = (PAGE[2] - PAGE[0]) // 2, (PAGE[3] - PAGE[1]) // 2      # grille de la page
W2, H2 = (ZONE[2] - ZONE[0]) // 2, (ZONE[3] - ZONE[1]) // 2      # grille du modèle, pas de 2 m
RELIEF = ZONE                                                    # relief au pas de 2 m
DEPARTEMENT = str(P['departement'])
POSTE = P.get('poste')                               # choisi par 00_meteo.py s'il manque
POSTE_NOM = P.get('poste_nom')
PREVISION_LAT, PREVISION_LON = P['prevision']
# Secteurs encadrés sur la carte et comptés à part (x0, y0, x1, y1 en Lambert 93).
SECTEURS = [dict(nom=s['nom'], zone=tuple(s['zone'])) for s in P.get('secteurs', [])][:6]
CARRES = {f's{i + 1}': (s['zone'][0], s['zone'][2], s['zone'][1], s['zone'][3]) for i, s in enumerate(SECTEURS)}


def completer_perimetre(**champs):
    """Ajoute des champs au fichier de périmètre (par exemple le poste choisi)."""
    P.update(champs)
    json.dump(P, open(FICHIER_PERIMETRE, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)


os.makedirs(DONNEES, exist_ok=True); os.makedirs(SITE, exist_ok=True); os.makedirs(METEO, exist_ok=True)
