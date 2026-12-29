"""Simulations de l'écoulement sur tout le lieu, pour une série de cas préparés à l'avance.

Chaque cas est une pluie d'une heure (en mm), un état des égouts, un état du sol, sans ou avec
travaux. L'eau suit les équations de Saint-Venant (eau.c). On garde la hauteur la plus forte
atteinte dans chaque cellule pendant l'heure de pluie et le quart d'heure qui suit. La page passe
d'un cas à l'autre par interpolation (étape 12).
Le calcul est long (de 5 à 15 min par cas pour une ville de 20 km² sur 4 cœurs) ; interrompu, il
reprend où il en était. Résultats : DONNEES/eau/<pluie>_<égouts>_<sol>_<travaux>.npz
"""
import hashlib, os, time
import numpy as np
from scipy import ndimage as ndi
from config import DONNEES
from cas import CAS, lames
import eau

S = DONNEES; D = S + 'eau/'; os.makedirs(D, exist_ok=True)


def terrain():
    m = np.load(S + 'model.npz'); z = (m['zb'] - m['isb']).astype(np.float32); H, W = z.shape   # sans le mètre ajouté aux bâtiments
    A = lambda n: np.load(S + n, mmap_mode='r')[:2 * H, :2 * W]
    par2 = lambda f: np.concatenate([f(slice(a, min(a + 762, 2 * H))).reshape(-1, 2, W, 2).mean((1, 3)).astype('f4') for a in range(0, 2 * H, 762)])
    bat = par2(lambda s: A('bat1.npy')[s] > 0) > .5
    fr = np.stack([par2(lambda s, i=i: A('cls1.npy')[s] == i) for i in range(3)])               # végétation, sol nu, imperméable
    # l'eau disparaît dans les cours d'eau (plus de 1 km² en amont) et au pied des grands remblais
    riv = np.load(S + 'flow.npz')['tot'] > 1e6; dd = m['filled'] - m['zb']; lab = m['lab']
    fond = np.r_[0, ndi.maximum(dd, lab, np.arange(1, lab.max() + 1))][lab]; trou = (fond > 2.5) & (dd > .8 * fond)
    # trous d'une ou deux cellules (puits, trappes) : comblés
    bouche = ndi.grey_closing(z, (3, 3)); z = np.where((bouche - z > 1) & (dd > 1) & ~riv, bouche, z)
    # zone calculée : le lieu et tout ce qui peut y envoyer de l'eau
    M = np.load(S + 'masque.npy'); d = m['down']; v = np.where(M.ravel(), 1, np.where(riv.ravel(), -1, 0)).astype(np.int8)
    nx = np.where((d >= 0) & (v == 0), d, np.arange(H * W))
    for _ in range(22): nx = nx[nx]
    actif = ndi.binary_dilation((v[nx] == 1).reshape(H, W), iterations=15)
    bord = np.zeros((H, W), bool); bord[:2] = bord[-2:] = True; bord[:, :2] = bord[:, -2:] = True
    # cours sans sortie au pas de 2 m : traitées comme les toits, leur eau rejoint la rue
    L, _ = ndi.label(~bat); sz = np.bincount(L.ravel()); sz[0] = 0
    mur = bat | ((L > 0) & (sz[L] < sz.max()) & (sz[L] < 5000))
    k = np.where(mur, 0, np.where(riv | trou | bord | ~actif, 2, 1)).astype(np.int8); k[0] = k[-1] = 0; k[:, 0] = k[:, -1] = 0
    print('zone calculée : %.2f km²' % ((k == 1).sum() * 4 / 1e6))
    return dict(z=z, k=k, mur=mur, fr=fr, urb=m['urb'], ds=np.load(S + 'ds.npy'))


T = terrain(); z, k, mur, urb = T['z'], T['k'], T['mur'], T['urb']
_, (I, J) = ndi.distance_transform_edt(mur, return_indices=True)       # cellule libre la plus proche de chaque mur

# si le relief, les surfaces ou le noyau ont changé, les anciens cas ne valent plus rien
cle = hashlib.sha1(b''.join([T[n].tobytes() for n in T] + [open(eau.ICI + '/' + f, 'rb').read() for f in ('eau.c', 'cas.py')])).hexdigest()
if not os.path.exists(D + 'cle.txt') or open(D + 'cle.txt').read() != cle:
    for f in os.listdir(D): os.remove(D + f)
    open(D + 'cle.txt', 'w').write(cle)


def lancer(P, cap, sol, trav):
    """Hauteur la plus forte (m) pour P mm en une heure ; trav : part des surfaces transformées (0 à 1)."""
    fr = T['fr']
    if trav: d = np.minimum(T['ds'] * trav, fr[2]); fr = np.stack([fr[0] + d, fr[1], fr[2] - d])
    src = []
    for q in lames(P, sol, cap):                                       # un quart d'heure après l'autre
        a = sum(fr[i] * np.where(urb, q[i][1], q[i][0]) for i in range(3)).astype(np.float32) / 3.6e6
        t = a[mur].copy(); a[mur] = 0; np.add.at(a, (I[mur], J[mur]), t); src.append(a)      # l'eau des toits tombe au pied du mur
    n2 = np.where(fr[2] > .5, .016, .05).astype(np.float32) ** 2
    e, _, n = eau.simuler(z, k, n2, src, 2, 3600)
    e, _, n2_ = eau.simuler(z, k, n2, [np.zeros_like(z)] * 4, 2, 900, e)    # l'eau monte encore dans les creux après la pluie
    return e[3], n + n2_, sum(a.sum() for a in src) * 3600


for i, c in enumerate(CAS, 1):
    f = D + '%g_%g_%g_%g.npz' % c
    if os.path.exists(f): continue
    t = time.time(); h, n, vol = lancer(*c)
    # hauteur rangée sur un octet : (128 × racine de h), soit 2 mm près à 2 cm et 5 mm à 10 cm
    np.savez_compressed(f + '.tmp.npz', q=np.minimum(np.round(np.sqrt(h) * 128), 255).astype(np.uint8), vol=vol); os.replace(f + '.tmp.npz', f)
    print(f'cas {i}/{len(CAS)} : {c[0]} mm, égouts {c[1]}, sol {c[2]}{", travaux" if c[3] else ""} ({n} pas, {time.time() - t:.0f} s)', flush=True)
print('simulations prêtes :', len(CAS), 'cas')
