"""Crée le fichier de périmètre d'un lieu (perimetres/<lieu>.json).

Trois façons de choisir le périmètre, au choix :

    python chaine/perimetre.py --commune "Morlaix"                 # carré de 3 km autour de la mairie
    python chaine/perimetre.py --commune "Morlaix" --taille 2      # carré de 2 km
    python chaine/perimetre.py --commune "Morlaix" --entiere       # toute la commune, et elle seule
    python chaine/perimetre.py --adresse "place des Otages, Morlaix" --taille 2.5
    python chaine/perimetre.py --gps 48.578,-3.829 --taille 2 --nom "Morlaix"
    python chaine/perimetre.py --zone 195900,6851600,197900,6853600 --nom "Morlaix"   # Lambert 93

Options : --nom (nom affiché), --departement (si deux communes ont le même nom),
--largeur et --hauteur (en km, pour un rectangle), --secteur "Nom" lat,lon (carré de
1 km compté à part, jusqu'à 6), --remplacer (écraser un périmètre existant).
Écrit le fichier et affiche son chemin.
"""
import argparse, json, os, sys, urllib.parse, urllib.request
from pyproj import Transformer

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from noms import slug  # noqa: E402

L93 = Transformer.from_crs(4326, 2154, always_xy=True); WGS = Transformer.from_crs(2154, 4326, always_xy=True)
get = lambda u: json.load(urllib.request.urlopen(u, timeout=60))


def commune(nom, dep=None):
    q = urllib.parse.urlencode({'nom': nom, 'fields': 'nom,code,codeDepartement,centre,mairie,population', 'boost': 'population', 'limit': 5})
    r = get('https://geo.api.gouv.fr/communes?' + q)
    if dep: r = [c for c in r if c['codeDepartement'] == dep]
    exact = [c for c in r if slug(c['nom']) == slug(nom)]
    if not (exact or r): raise SystemExit(f'commune introuvable : {nom}')
    return (exact or r)[0]


def lieu_gps(lon, lat):
    r = get(f'https://geo.api.gouv.fr/communes?lon={lon}&lat={lat}&fields=nom,code,codeDepartement')
    if not r: raise SystemExit('ce point n’est dans aucune commune française')
    return r[0]


def carre(x, y, w, h):
    """Rectangle de w × h km centré sur (x, y), bornes paires (pas de 2 m)."""
    pair = lambda v: int(round(v / 2)) * 2
    return [pair(x - w * 500), pair(y - h * 500), pair(x + w * 500), pair(y + h * 500)]


a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
g = a.add_mutually_exclusive_group(required=True)
g.add_argument('--commune'); g.add_argument('--adresse'); g.add_argument('--gps'); g.add_argument('--zone')
a.add_argument('--taille', type=float, default=3.0, help='côté du carré en km (1 à 6, 3 par défaut)')
a.add_argument('--entiere', action='store_true', help='toute la commune (avec --commune), jusqu’à 10 km de côté')
a.add_argument('--largeur', type=float); a.add_argument('--hauteur', type=float)
a.add_argument('--nom'); a.add_argument('--departement')
a.add_argument('--secteur', nargs=2, action='append', metavar=('NOM', 'LAT,LON'), default=[])
a.add_argument('--fichier', help='chemin du fichier à écrire (par défaut perimetres/<lieu>.json)')
a.add_argument('--remplacer', action='store_true', help='remplacer un fichier de périmètre existant')
o = a.parse_args()
w, h = o.largeur or o.taille, o.hauteur or o.taille
if not (1 <= w <= 6 and 1 <= h <= 6): raise SystemExit('le périmètre doit faire de 1 à 6 km de côté')

if o.commune:
    c = commune(o.commune, o.departement); lon, lat = (c.get('mairie') or c['centre'])['coordinates']
elif o.adresse:
    r = get('https://data.geopf.fr/geocodage/search?' + urllib.parse.urlencode({'q': o.adresse, 'limit': 1}))['features']
    if not r: raise SystemExit(f'adresse introuvable : {o.adresse}')
    lon, lat = r[0]['geometry']['coordinates']; c = lieu_gps(lon, lat)
elif o.gps:
    lat, lon = map(float, o.gps.split(',')); c = lieu_gps(lon, lat)
if o.zone:
    zone = [int(round(float(v) / 2)) * 2 for v in o.zone.split(',')]
    if len(zone) != 4 or not (zone[0] < zone[2] and zone[1] < zone[3]): raise SystemExit('--zone x0,y0,x1,y1 en Lambert 93')
    if not (1000 <= zone[2] - zone[0] <= 6000 and 1000 <= zone[3] - zone[1] <= 6000):
        raise SystemExit('le périmètre doit faire de 1 à 6 km de côté')
    lon, lat = WGS.transform((zone[0] + zone[2]) / 2, (zone[1] + zone[3]) / 2); c = lieu_gps(lon, lat)
elif o.entiere:
    if not o.commune: raise SystemExit('--entiere va avec --commune')
    q = urllib.parse.urlencode({'SERVICE': 'WFS', 'VERSION': '2.0.0', 'REQUEST': 'GetFeature', 'OUTPUTFORMAT': 'application/json',
                                'SRSNAME': 'EPSG:2154', 'TYPENAMES': 'BDTOPO_V3:commune', 'CQL_FILTER': f"code_insee='{c['code']}'"})
    r = get('https://data.geopf.fr/wfs/ows?' + q)['features']
    if not r: raise SystemExit(f'limites introuvables pour {c["nom"]}')
    from shapely.geometry import shape
    b = shape(r[0]['geometry']).bounds; bas, haut = (lambda v: int(v // 20) * 20 - 20), (lambda v: int(v // 20) * 20 + 40)
    zone = [bas(b[0]), bas(b[1]), haut(b[2]), haut(b[3])]
    if max(zone[2] - zone[0], zone[3] - zone[1]) > 10000: raise SystemExit(f'{c["nom"]} fait plus de 10 km de côté : choisissez un carré avec --taille (6 km au plus)')
else:
    x, y = L93.transform(lon, lat); zone = carre(x, y, w, h)

nom = o.nom or c['nom']
cx, cy = (zone[0] + zone[2]) / 2, (zone[1] + zone[3]) / 2
secteurs = []
for n, ll in o.secteur[:6]:
    la, lo = map(float, ll.split(',')); sx, sy = L93.transform(lo, la); secteurs.append(dict(nom=n, zone=carre(sx, sy, 1, 1)))
if not secteurs and min(zone[2] - zone[0], zone[3] - zone[1]) >= 2000:
    ex, ey = L93.transform(lon, lat) if o.entiere else (cx, cy)
    secteurs = [dict(nom='Centre', zone=carre(ex, ey, 1, 1))]   # un carré de 1 km au milieu, pour zoomer et compter à part
plon, plat = WGS.transform(cx, cy)
P = dict(nom=nom, zone=zone, departement=c['codeDepartement'], prevision=[round(plat, 3), round(plon, 3)], secteurs=secteurs)
if o.entiere: P = dict(nom=nom, commune=c['code'], **{k: v for k, v in P.items() if k != 'nom'})
f = o.fichier or os.path.join(RACINE, 'perimetres', slug(nom) + '.json')
if os.path.exists(f) and not o.remplacer:
    raise SystemExit(f'{os.path.relpath(f, RACINE)} existe déjà : choisissez un autre --nom, ou ajoutez --remplacer')
os.makedirs(os.path.dirname(f), exist_ok=True)
json.dump(P, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(f'{nom} : {(zone[2] - zone[0]) / 1000:g} km × {(zone[3] - zone[1]) / 1000:g} km, département {P["departement"]}')
print(f)
