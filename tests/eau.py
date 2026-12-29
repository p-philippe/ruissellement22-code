"""Contrôle du noyau chaine/eau.c sur des cas dont la réponse est connue :  python tests/eau.py"""
import os, sys
import numpy as np
from scipy.optimize import brentq

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'chaine'))
import eau  # noqa: E402

defauts = []


def verifier(nom, valeur, limite):
    print(f'{"ok    " if valeur <= limite else "DÉFAUT"} {nom} : {valeur:.3g} (limite {limite})')
    if not valeur <= limite: defauts.append(nom)


def lancer(z, h, k, src, n, pas, T, vmax=99.):
    e = [np.zeros(z.shape, np.float32) for _ in range(7)]; e[0][:] = h
    return eau.simuler(z, k, np.full(z.shape, n ** 2), [src] * 4, pas, T, e, vmax=vmax)[0][:3]


def cadre(H, W, est=False):
    k = np.ones((H, W), np.int8); k[0] = k[-1] = 0; k[:, 0] = k[:, -1] = 0
    if est: k[:, -1] = 2
    return k


# 1. eau au repos sur un relief accidenté : elle ne bouge pas, et son volume est conservé
z = np.random.default_rng(1).random((60, 60)) * 1.5; h = np.maximum(1 - z, 0); a, u, v = lancer(z, h, cadre(60, 60), np.zeros_like(z), .016, 2, 600)
verifier('eau au repos, vitesse (m/s)', np.hypot(u, v)[a > 1e-3].max(), .001)
verifier('eau au repos, volume (part)', abs(a[1:-1, 1:-1].sum() / h[1:-1, 1:-1].sum() - 1), 1e-4)

# 2. rupture de barrage sur fond sec (Ritter) puis mouillé (Stoker), sans frottement
g = 9.81; N, pas, T = 200, 2, 30.; x = (np.arange(N) + .5) * pas - 200; c0 = g ** .5
for hr in (0., .2):
    h = np.tile(np.where(x < 0, 1., hr), (5, 1)); a = lancer(np.zeros((5, N)), h, cadre(5, N), np.zeros_like(h), 0., pas, T)[0][2]
    onde = lambda: (2 * c0 - x / T) ** 2 / 9 / g
    if hr == 0: e = np.where(x < -c0 * T, 1, np.where(x < 2 * c0 * T, onde(), 0))
    else:
        m = brentq(lambda m: 2 * (c0 - (g * m) ** .5) - (m - hr) * (g * (m + hr) / 2 / m / hr) ** .5, hr + 1e-9, 1); um = 2 * (c0 - (g * m) ** .5)
        e = np.where(x < -c0 * T, 1, np.where(x < (um - (g * m) ** .5) * T, onde(), np.where(x < m * um / (m - hr) * T, m, hr)))
    verifier(f'rupture de barrage, {hr} m en aval, écart moyen (cm)', abs(a - e)[abs(x) < 180].mean() * 100, 1)

# 3. écoulement régulier sur une pente : hauteur de Manning
x = (np.arange(120) + .5) * 2
for pente in (.005, .02, .05, .1):
    for q in (.02, .1):
        z = np.tile(-pente * x, (5, 1)); s = np.zeros((5, 120), np.float32); s[1:-1, 1:11] = q / 20
        a = lancer(z, np.zeros_like(z), cadre(5, 120, True), s, .016, 2, 600)[0][2, 100]
        verifier(f'pente {pente * 100:g} %, débit {q}, écart (cm)', abs(a - (q * .016 / pente ** .5) ** .6) * 100, 1)

if defauts: raise SystemExit('Défauts : ' + ', '.join(defauts))
print('Tout est bon.')
