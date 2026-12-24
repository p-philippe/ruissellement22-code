"""Profils de rue : tracé de chaque rue nommée et altitude tous les 2 m.

Pour chaque rue (mêmes noms et même numérotation que 06_rues.py), les tronçons BD TOPO
sont reliés en réseau ; on garde le plus long chemin qui les parcourt, orienté de l'amont
(bout le plus haut) vers l'aval. La page y lit la hauteur d'eau calculée.
Sortie : SITE/profils.json
  s : [numéro de rue, nombre de points, sommets du tracé en cellules × 4 (x, y, x, y…)]
  z : altitudes en cm au-dessus de z0 (entiers 16 bits, base64), tous les 2 m, rue après rue.
"""
import base64, json, time, urllib.request
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from shapely.geometry import shape, box, LineString
from config import DONNEES, SITE, PAGE, OX, OY, WP, HP

S = DONNEES; X0, Y0, X1, Y1 = PAGE
z = np.load(S + 'model.npz')['z'][OY:OY + HP, OX:OX + WP]; H, W = z.shape
noms = json.load(open(S + 'streets.json'))
num = {(n, c): i + 1 for i, (n, c) in enumerate(noms)}

B = ('https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json&SRSNAME=EPSG:2154'
     '&TYPENAMES=BDTOPO_V3:troncon_de_route&PROPERTYNAME=geometrie,nature,nom_collaboratif_gauche,nom_collaboratif_droite,insee_commune_gauche,insee_commune_droite'
     f'&BBOX={X0},{Y0},{X1},{Y1},urn:ogc:def:crs:EPSG::2154&COUNT=5000')
rte, st = [], 0
while True:
    for k in range(4):
        try: d = json.load(urllib.request.urlopen(B + f'&STARTINDEX={st}', timeout=240)); break
        except Exception: time.sleep(3)
    rte += d['features']; st += 5000
    if len(d['features']) < 5000: break

from noms import communes, commune_de
cn = communes([f['properties'].get('insee_commune_gauche') or '' for f in rte], S + 'communes.json')
zone = box(X0 + 1, Y0 + 1, X1 - 1, Y1 - 1)
seg = {}
for f in rte:
    p = f['properties']; nm = p.get('nom_collaboratif_gauche') or p.get('nom_collaboratif_droite')
    if not nm or (p.get('nature') or '') in ('Sentier', 'Escalier', 'Piste cyclable'): continue
    code = commune_de(p)
    i = num.get((nm, cn.get(code, code)))
    if not i: continue
    g = shape(f['geometry']).intersection(zone)
    for l in getattr(g, 'geoms', [g]):
        if l.geom_type == 'LineString' and l.length > 0.5:
            seg.setdefault(i, []).append([(x, y) for x, y, *_ in l.coords] if len(l.coords[0]) > 2 else list(l.coords))

def chemin(lines):
    """Plus long chemin dans le réseau formé par les tronçons d'une rue."""
    key = lambda p: (round(p[0], 1), round(p[1], 1))
    nodes = {}
    for l in lines:
        for p in (l[0], l[-1]): nodes.setdefault(key(p), len(nodes))
    n = len(nodes); r, c, w, eg = [], [], [], {}
    for l in lines:
        a, b = nodes[key(l[0])], nodes[key(l[-1])]
        if a == b: continue
        L = LineString(l).length
        if (a, b) in eg and eg[(a, b)][0] <= L: continue
        eg[(a, b)] = (L, l); eg[(b, a)] = (L, l[::-1])
    for (a, b), (L, _) in eg.items(): r.append(a); c.append(b); w.append(L)
    if not w: return max(lines, key=lambda l: LineString(l).length)
    G = coo_matrix((w, (r, c)), shape=(n, n)).tocsr()
    best = None
    _, lab = connected_components(G, directed=False)
    for comp in np.unique(lab):
        s0 = int(np.flatnonzero(lab == comp)[0])
        d0 = dijkstra(G, indices=s0); d0[~np.isfinite(d0)] = -1; a = int(d0.argmax())
        d1, pr = dijkstra(G, indices=a, return_predecessors=True); d1[~np.isfinite(d1)] = -1; b = int(d1.argmax())
        if best is None or d1[b] > best[0]: best = (d1[b], a, b, pr)
    _, a, b, pr = best
    path, v = [], b
    while v != a: u = pr[v]; path.append(eg[(u, v)][1]); v = u
    pts = []
    for l in path[::-1]: pts += l if not pts else l[1:]
    return pts

out, zs = [], []
for i in sorted(seg):
    pts = chemin(seg[i])
    line = LineString(pts)
    if line.length < 20: continue
    cell = lambda x, y: (min(max(int((Y1 - y) / 2), 0), H - 1), min(max(int((x - X0) / 2), 0), W - 1))
    if z[cell(*pts[0])] < z[cell(*pts[-1])]: line = LineString(pts[::-1])   # de l'amont vers l'aval
    d = np.arange(0, line.length + 1e-6, 2.0)
    zz = [z[cell(p.x, p.y)] for p in (line.interpolate(t) for t in d)]
    sl = line.simplify(0.3)
    out.append([i, len(d), [v for x, y in sl.coords for v in (round((x - X0) * 2), round((Y1 - y) * 2))]])
    zs += zz
Z0 = float(np.floor(min(zs)))                       # altitudes comptées à partir de Z0 (m)
zb = base64.b64encode(np.round((np.array(zs) - Z0) * 100).astype('<u2').tobytes()).decode()
json.dump({'s': out, 'z0': Z0, 'z': zb}, open(SITE + 'profils.json', 'w'), separators=(',', ':'))
print(len(out), 'rues ;', round(sum(o[1] for o in out) * 2 / 1000), 'km de profils')
