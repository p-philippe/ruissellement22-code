"""Fichiers lus par la page : donnees.json, surfaces.png et eau/ (cartes simulées à l'étape 10).

eau/plan.bin    bâtiments et cellules mouillées (un bit par cellule de la page), axes des rues, contacts bâtiment / eau
eau/c10s0.bin   égouts 10 mm/h, sol 0 : hauteurs d'eau des cellules mouillées, une couche par pluie de cas.PLUIES
eau/t10s0.bin   la même chose avec tous les travaux, pour les pluies de cas.PLUIES_TRAVAUX
Une hauteur h (m) est rangée sur un octet : 128 × racine de h. Fichiers comprimés en gzip.
"""
from config import DONNEES as S, SITE as OUT, PAGE, NOM, SECTEURS, P as PER, PREVISION_LAT, PREVISION_LON, CARRES
import gzip, io, json, os, re, shutil
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from cas import CAS, PLUIES, EGOUTS, SOLS, PLUIES_TRAVAUX
from decoupe import masque, vue, OX, OY, WP, HP
from noms import nice

m = np.load(S + 'model.npz'); fimp = m['fimp']; urb = m['urb']; isb = m['isb']; H, W = isb.shape; mq = masque()
X0, Y1 = PAGE[0], PAGE[3]

# 1. les cartes simulées, réduites aux cellules qui ont 2 cm d'eau ou plus dans au moins un cas
os.makedirs(OUT + 'eau', exist_ok=True)
for f in os.listdir(OUT + 'eau'): os.remove(OUT + 'eau/' + f)
bat = vue(np.load(S + 'bat1.npy', mmap_mode='r')[:2 * H, :2 * W].reshape(H, 2, W, 2).astype(bool).mean((1, 3)) > .5); mqp = vue(mq) & ~bat
lire = lambda p, c, s, t: np.where(mqp, vue(np.load(S + 'eau/%g_%g_%g_%g.npz' % (p, c, s, t))['q']), 0)
# égouts dont tous les cas sont calculés : la page ne propose que ceux-là
EGOUTS = [c for c in EGOUTS if all(os.path.exists(S + 'eau/%g_%g_%g_%g.npz' % x) for x in CAS if x[1] == c)]; print('égouts prêts', EGOUTS)
SERIES = lambda s: [('c', 0, PLUIES)] + ([('t', 1, PLUIES_TRAVAUX)] if s == 0 else [])
haut = np.zeros((HP, WP), np.uint8)
for c in EGOUTS:
    for s in SOLS:
        for _, t, L in SERIES(s):
            for p in L: np.maximum(haut, lire(p, c, s, t), out=haut)
mouille = haut >= np.sqrt(.02) * 128 - .5; ou = np.flatnonzero(mouille); rang = -np.ones(HP * WP, np.int64); rang[ou] = np.arange(len(ou))
print('cellules mouillées', len(ou), 'sur', int(mqp.sum()))


def ecrire(nom, octets):
    with open(OUT + 'eau/' + nom, 'wb') as f: f.write(gzip.compress(octets, 9, mtime=0))


total = 0
for c in EGOUTS:
    for s in SOLS:
        for nom, t, L in SERIES(s):
            av = np.zeros(len(ou), np.uint8); b = b''
            for p in L:                                            # écart avec la pluie d'avant, puis avec la cellule voisine
                q = lire(p, c, s, t).ravel()[ou]; q[q < 9] = 0; d = q - av; b += np.diff(d, prepend=np.uint8(0)).tobytes(); av = q
            ecrire(f'{nom}{c}s{s}.bin', b); total += os.path.getsize(OUT + f'eau/{nom}{c}s{s}.bin')

# 2. axes des rues dans le lieu : cellule et numéro de rue, un point tous les 2 m
A = np.load(S + 'axes.npz'); r, k = A['cel'] // W - OY, A['cel'] % W - OX; ok = (r >= 0) & (r < HP) & (k >= 0) & (k < WP)
r, k, num = r[ok], k[ok], A['num'][ok]; ok = vue(mq | isb)[r, k]; axe = (r * WP + k)[ok].astype('<u4'); num = num[ok].astype('<u2')
print('axes de rues km', len(axe) * 2 / 1000)

# 3. bâtiments du lieu et cellules d'eau à leur contact (au moins 5 cellules, soit 20 m², à 20 cm dans un des cas)
usage = json.load(open(S + 'bat_usage.json')); bm = m['batmax']; nb = int(bm.max()) + 1
dedans = np.bincount(bm[mq], minlength=nb) * 2 >= np.bincount(bm.ravel(), minlength=nb); dedans[0] = False
bp = np.pad(np.where(dedans[vue(bm)], vue(bm), 0), 1); haute = haut >= np.sqrt(.2) * 128 - .5; paires = set()
for dy in (-1, 0, 1):
    for dx in (-1, 0, 1):
        v = bp[1 + dy:1 + dy + HP, 1 + dx:1 + dx + WP]; i = np.flatnonzero(((v > 0) & haute).ravel())
        paires.update(zip(v.ravel()[i].tolist(), rang[i].tolist()))
paires = np.array(sorted(paires), np.int64).reshape(-1, 2); n = np.bincount(paires[:, 0], minlength=nb); paires = paires[n[paires[:, 0]] >= 5]
bids = np.unique(paires[:, 0]); paires[:, 0] = np.searchsorted(bids, paires[:, 0]); print('bâtiments au contact', len(bids), 'paires', len(paires))
cy = ndi.center_of_mass(np.ones_like(bm), bm, bids) if len(bids) else []
sq = lambda x0, x1, y0, y1: [int((x0 - X0) / 2), int((Y1 - y1) / 2), int((x1 - x0) / 2), int((y1 - y0) / 2)]
CAR = {k: sq(*v) for k, v in CARRES.items()}
secteur = lambda y, x: next((i + 1 for i, (a, b, w, h) in enumerate(CAR.values()) if a <= x < a + w and b <= y < b + h), 0)
ecrire('plan.bin', np.packbits(bat.ravel()).tobytes() + np.packbits(mouille.ravel()).tobytes() + axe.tobytes() + num.tobytes() + paires.astype('<u4').tobytes())
print('cartes : %.1f Mo' % ((total + os.path.getsize(OUT + 'eau/plan.bin')) / 1e6))

# 4. couche des surfaces : R = part imperméable, G = part transformable (zones bâties hors rues et toits)
cl = np.load(S + 'cls1.npy')[:H * 2, :W * 2]; c2 = cl.reshape(H, 2, W, 2); fveg = (c2 == 0).mean((1, 3)); fnu = (c2 == 1).mean((1, 3))
ds = np.load(S + 'ds.npy'); sites = json.load(open(S + 'sites.json'))
for x in sites: x['name'] = re.sub(r'\s+', ' ', x['name']); x.pop('ref', None)
srf = np.dstack([vue(np.round(np.clip(fimp, 0, 1) * 255 * mq)), vue(np.round(ds / np.maximum(fimp, 1e-6) * 255)), np.zeros((HP, WP))]).clip(0, 255).astype(np.uint8); srf[vue(isb), 0] = 0
Image.fromarray(srf, 'RGB').save(OUT + 'surfaces.png', 'PNG', optimize=True)

# 5. tout ce que la page affiche de propre au lieu
st = json.load(open(S + 'streets.json')); sid = np.load(S + 'street_id.npy'); noms = [[nice(a), b] for a, b in st]
box = [[o[1].start - OX, o[0].start - OY, o[1].stop - OX, o[0].stop - OY] if o else [0, 0, 0, 0] for o in ndi.find_objects(sid)]; box += [[0, 0, 0, 0]] * (len(noms) - len(box))
tot6 = [float((x * 4 * mq).sum()) for x in (fimp * urb, fveg * urb, fnu * urb, fimp * ~urb, fveg * ~urb, fnu * ~urb)]
part = np.bincount(cl[np.repeat(np.repeat(mq, 2, 0), 2, 1)], minlength=3) / (int(mq.sum()) * 4); dst = float(ds.sum() * 4)
P = json.load(open(S + 'pluies.json')); lidar = json.load(open(S + 'dem2_source.json'))['lidar']
lab = m['lab']; prof = ndi.maximum(m['filled'] - m['zb'], lab, np.arange(1, lab.max() + 1)); ici = np.unique(lab[mq]); ici = ici[ici > 0]
M = dict(W=WP, H=HP, x0=X0, y1=Y1, res=2, squares=CAR, fond=dict(t=500, nx=-(-WP // 500), ny=-(-HP // 500)),
         eau=dict(n=len(ou), pluies=PLUIES, egouts=sorted(EGOUTS), sols=SOLS, travaux=PLUIES_TRAVAUX, axes=len(axe), paires=len(paires)),
         bat=dict(n=len(bids), sec=[secteur(int(y) - OY, int(x) - OX) for y, x in cy], hab=[int(usage[b] in ('Résidentiel', 'Indifférencié')) for b in bids], ids=bids.tolist()),
         rues=dict(noms=noms, box=box, lab=json.load(open(S + 'labels.json'))), sites=sites, tot6=tot6, pluies=P, ds=dict(tot=dst),
         lieu=dict(nom=NOM, commune=PER.get('commune'), avis=bool(PER.get('avis')), aire=int(mq.sum()) * 4, km2=round(mq.sum() * 4 / 1e6, 2),
                   secteurs=[dict(nom=x['nom'], r=CAR[f's{i + 1}']) for i, x in enumerate(SECTEURS)], prevision=[PREVISION_LAT, PREVISION_LON], poste=P.get('poste'),
                   exutoire=PER.get('exutoire'), creux_ignores=PER.get('creux_ignores'), sol=PER.get('sol_aujourdhui'), sols=PER.get('sols', {}).get('poste_nom'),
                   part=dict(imp=round(float(part[2]), 3), veg=round(float(part[0]), 3), nu=round(float(part[1]), 3)),
                   relief='LiDAR HD' if lidar > .995 else 'LiDAR HD et RGE ALTI' if lidar > .005 else 'RGE ALTI', exclus=int((prof[ici - 1] > 2.5).sum()),
                   sites=len(sites), sites_m2=round(sum(x['a'] for x in sites)), ds_m2=round(dst)))
json.dump(M, open(OUT + 'donnees.json', 'w'), separators=(',', ':'), ensure_ascii=False)
json.dump(dict(nom=NOM, prevision=M['lieu']['prevision'], sols=PER.get('sols'), lecture_commune=PER.get('lecture_commune')), open(OUT + 'lieu.json', 'w'), ensure_ascii=False)   # lu par site/api/
print({k: v for k, v in M['lieu'].items() if k != 'secteurs'}); print({f: os.path.getsize(OUT + f) // 1024 for f in os.listdir(OUT) if os.path.isfile(OUT + f)})
