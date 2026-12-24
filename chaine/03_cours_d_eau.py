"""Cours d'eau et plans d'eau de la BD TOPO (IGN), limites de la commune.

Les cours d'eau seront creusés dans le relief et dessinés. Les plans d'eau (bassins, port,
estuaire) paraissent « imperméables » sur les photos : on les retire de cette classe.
masque.npy : cellules montrées et comptées par la page (la commune hors plans d'eau si le
périmètre donne son code INSEE, sinon toute la zone).
"""
from config import DONNEES, ZONE, PAGE, COMMUNE, W2, H2, OX, OY, WP, HP
import json, time, urllib.request
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import shape

X0, Y0, X1, Y1 = ZONE
B = 'https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json&SRSNAME=EPSG:2154&COUNT=5000&TYPENAMES=BDTOPO_V3:'


def lire(q):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(B + q, timeout=240))
        except Exception as e: print('nouvel essai', e); time.sleep(5 + 10 * k)
    raise SystemExit('BD TOPO injoignable')


def dessine(geoms, pas):
    im = Image.new('L', (int((X1 - X0) / pas), int((Y1 - Y0) / pas)), 0); dr = ImageDraw.Draw(im)
    for g in geoms:
        for p in getattr(g, 'geoms', [g]):
            for r, v in [(p.exterior, 1)] + [(r, 0) for r in p.interiors]:
                dr.polygon([((x - X0) / pas, (Y1 - y) / pas) for x, y, *_ in r.coords], fill=v)
    return np.array(im) > 0


bb = f'&BBOX={X0},{Y0},{X1},{Y1},urn:ogc:def:crs:EPSG::2154'
d = lire('troncon_hydrographique' + bb)
json.dump(d, open(DONNEES + 'hydro.json', 'w')); print(len(d['features']), "tronçons de cours d'eau")
# plans d'eau permanents et estuaire ; les bassins d'orage, souvent à sec, restent des sols ordinaires
eau = [shape(f['geometry']) for f in lire('surface_hydrographique' + bb)['features']
       if f['properties'].get('nature') == 'Estuaire' or f['properties'].get('persistance') == 'Permanent']
e1 = dessine(eau, 1.0); cls = np.load(DONNEES + 'cls1.npy')
cls[e1 & (np.load(DONNEES + 'bat1.npy') == 0) & ~np.load(DONNEES + 'road1.npy')] = 0; np.save(DONNEES + 'cls1.npy', cls)
if COMMUNE:
    f = lire(f"commune&CQL_FILTER=code_insee='{COMMUNE}'")['features']
    if not f: raise SystemExit(f'commune {COMMUNE} introuvable dans la BD TOPO')
    json.dump(f[0]['geometry'], open(DONNEES + 'commune.json', 'w'))
    m = dessine([shape(f[0]['geometry'])], 2.0) & ~dessine(eau, 2.0)
else:
    m = np.ones((H2, W2), bool)
hors = np.ones((H2, W2), bool); hors[OY:OY + HP, OX:OX + WP] = False
assert not (m & hors).any() or not COMMUNE, 'la zone du périmètre ne contient pas toute la commune'
np.save(DONNEES + 'masque.npy', m); print('surface comptée km2 %.2f' % (m.sum() * 4 / 1e6))
