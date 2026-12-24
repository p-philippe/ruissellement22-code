"""Données de la vue 3D : relief en tuiles et bâtiments avec leur hauteur.

Relief : le relief du modèle (pas de 2 m) découpé en tuiles de 500 m, en PNG dont
les canaux rouge et vert codent l'altitude en centimètres au-dessus de z0 (rouge × 256 + vert).
Bâtiments : contours BD TOPO (IGN) avec leur hauteur, rangés par tuile, en
coordonnées de la carte (1 unité = 2 m, origine en haut à gauche) multipliées par 4.
Chaque bâtiment garde le numéro qu'il a dans le modèle, pour colorer en 3D ceux
qui ont de l'eau contre un mur.
"""
import json, os, time, urllib.request
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import shape
from config import DONNEES, SITE, PAGE, OX, OY, WP, HP

S = DONNEES; OUT = SITE + '3d/'; os.makedirs(OUT, exist_ok=True)
X0, Y0, X1, Y1 = PAGE
m = np.load(S + 'model.npz'); z = m['z'][OY:OY + HP, OX:OX + WP]; H, W = z.shape
bat1 = np.load(S + 'bat1.npy', mmap_mode='r')[2 * OY:, 2 * OX:]   # numéro de bâtiment au pas de 1 m
T = 250                                           # tuile de 250 cellules = 500 m
NX, NY = -(-W // T), -(-H // T)

# 1. relief : tuiles de 251 × 251 (une cellule de recouvrement pour raccorder les tuiles)
Z0 = float(np.floor(z.min()))                       # altitudes comptées à partir de Z0 (m)
zc = np.round((z - Z0) * 100).astype(np.int64)
assert zc.min() >= 0 and zc.max() < 65536, 'plus de 655 m de dénivelé dans la zone'
zp = np.pad(zc, ((0, NY * T + 1 - H), (0, NX * T + 1 - W)), mode='edge')
for j in range(NY):
    for i in range(NX):
        t = zp[j * T:j * T + T + 1, i * T:i * T + T + 1]
        rgb = np.zeros(t.shape + (3,), np.uint8); rgb[..., 0] = t >> 8; rgb[..., 1] = t & 255
        Image.fromarray(rgb).save(OUT + f'r{i}_{j}.png', optimize=True)

# 2. bâtiments BD TOPO avec hauteur
B = ('https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json'
     '&SRSNAME=EPSG:2154&TYPENAMES=BDTOPO_V3:batiment&PROPERTYNAME=geometrie,hauteur'
     f'&BBOX={X0},{Y0},{X1},{Y1},urn:ogc:def:crs:EPSG::2154&COUNT=5000')
feats, st = [], 0
while True:
    for k in range(4):
        try: d = json.load(urllib.request.urlopen(B + f'&STARTINDEX={st}', timeout=240)); break
        except Exception: time.sleep(3)
    feats += d['features']; st += 5000
    if len(d['features']) < 5000: break
print(len(feats), 'bâtiments')

tiles = {}
nh = 0
for f in feats:
    g = shape(f['geometry']).simplify(0.25)
    for p in getattr(g, 'geoms', [g]):
        if p.is_empty or p.area < 4: continue
        c = p.representative_point()
        cx, cy = (c.x - X0) / 2, (Y1 - c.y) / 2
        if not (0 <= cx < W and 0 <= cy < H): continue
        # numéro du bâtiment dans le modèle : le plus fréquent sous le contour (pas de 1 m)
        x0, y1_, x1, y0_ = p.bounds
        c0, c1 = max(int(x0 - X0), 0), min(int(x1 - X0) + 1, W * 2)
        r0, r1 = max(int(Y1 - y0_), 0), min(int(Y1 - y1_) + 1, H * 2)
        mk = Image.new('1', (max(c1 - c0, 1), max(r1 - r0, 1)), 0)
        ImageDraw.Draw(mk).polygon([(x - X0 - c0, Y1 - y - r0) for x, y, *_ in p.exterior.coords], fill=1)
        ids = np.asarray(bat1[r0:r1, c0:c1])[np.array(mk, bool)[:r1 - r0, :c1 - c0]]; ids = ids[ids > 0]
        bid = int(np.bincount(ids).argmax()) if len(ids) else 0
        # pied du bâtiment : point le plus bas du relief sous le contour
        rr = np.clip(((Y1 - np.array(p.exterior.coords)[:, 1]) / 2).astype(int), 0, H - 1)
        cc = np.clip(((np.array(p.exterior.coords)[:, 0] - X0) / 2).astype(int), 0, W - 1)
        base = float(min(z[rr, cc].min(), z[int(cy), int(cx)]))
        h = f['properties'].get('hauteur')
        if not h or h <= 0: h = 6.0; nh += 1
        q = lambda ring: [v for x, y, *_ in list(ring.coords)[:-1] for v in (round((x - X0) * 2), round((Y1 - y) * 2))]
        rec = [bid, round((base - Z0) * 10), round(h * 10), q(p.exterior)] + [q(r) for r in p.interiors]
        tiles.setdefault(f'{int(cx) // T}_{int(cy) // T}', []).append(rec)
for k, v in tiles.items():
    json.dump(v, open(OUT + f'b{k}.json', 'w'), separators=(',', ':'))
json.dump({'T': T, 'nx': NX, 'ny': NY, 'z0': Z0, 'b': sorted(tiles)}, open(OUT + 'index.json', 'w'))
print(sum(len(v) for v in tiles.values()), 'contours ;', nh, 'sans hauteur (6 m par défaut)')
