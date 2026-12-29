"""Écoulement de l'eau en surface : lance le noyau eau.c, compilé au premier usage.

eau.c résout les équations de Saint-Venant à deux dimensions (conservation de la masse et de la
quantité de mouvement) : l'eau garde son élan, ralentit par frottement et contourne les murs.
Il faut un compilateur C avec OpenMP (gcc). Sous Windows, le plus simple est WSL.
"""
import ctypes as C, os, subprocess
import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))


def _noyau():
    c = ICI + '/eau.c'; d = os.environ.get('RUISS_NOYAU', ICI + '/__pycache__'); os.makedirs(d, exist_ok=True); s = d + '/libeau.so'
    if not os.path.exists(s) or os.path.getmtime(s) < os.path.getmtime(c):
        try: subprocess.run([os.environ.get('CC', 'gcc'), '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-o', s, c, '-lm'], check=True)
        except FileNotFoundError: raise SystemExit('Il manque un compilateur C : installez gcc (sous Windows, passez par WSL).')
    l = C.CDLL(s); l.simuler.restype = C.c_long
    return l


_l = _noyau()


def simuler(z, k, n2, src, dx, duree, etat=None, cfl=.42, vmax=4., t=0., nmax=10**9):
    """Fait couler l'eau pendant `duree` secondes.

    z : relief (m). k : 0 mur, 1 cellule calculée, 2 cellule où l'eau disparaît (rivière, bord).
    n2 : carré du coefficient de Manning. src : 4 pluies nettes (m/s), une par quart d'heure.
    etat : 7 tableaux modifiés sur place (hauteur, vitesses u et v, hauteur la plus forte, et vitesse
    à ce moment-là : norme, u, v). Rend l'état, le temps atteint et le nombre de pas.
    """
    f = np.float32; a = lambda x: np.ascontiguousarray(x, f)
    z = a(z); n2 = a(n2); k = np.ascontiguousarray(k, np.int8); src = [a(s) for s in src]; H, W = z.shape
    e = etat or [np.zeros((H, W), f) for _ in range(7)]; p = lambda x: x.ctypes.data_as(C.c_void_p); T = C.c_double(t)
    n = _l.simuler(H, W, p(z), p(k), p(n2), (C.c_void_p * 4)(*[s.ctypes.data for s in src]), C.c_float(dx), C.c_double(duree),
                   C.c_double(cfl), C.c_float(vmax), *[p(x) for x in e], C.byref(T), C.c_long(nmax))
    return e, T.value, n
