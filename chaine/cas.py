"""Cas simulés à l'étape 10 et pluie nette de chaque quart d'heure.

La page (site/index.html) reprend les mêmes formules : changer les deux ensemble.
"""
import numpy as np

PLUIES = [10, 20, 30, 45]              # mm en une heure (une pluie de 26 mm revient tous les 100 ans à Saint-Brieuc)
EGOUTS = [10, 0, 20]                   # mm/h évacués en zone bâtie
SOLS = [0, 1]                          # 0 sec, 1 détrempé
PLUIES_TRAVAUX = [20, 45]              # avec toutes les surfaces possibles rendues perméables, sur sol sec
CAS = [(p, c, s, 0) for c in EGOUTS for s in SOLS for p in PLUIES] + [(p, c, 0, 1) for c in EGOUTS for p in PLUIES_TRAVAUX]
QUARTS = np.array([2, 6, 2, 2]) / 12   # la moitié de la pluie de l'heure tombe dans le deuxième quart d'heure


def cn(c2, s):
    """Numéro de courbe selon le sol, de 0 (sec) à 1 (détrempé)."""
    c1 = 4.2 * c2 / (10 - .058 * c2); c3 = 23 * c2 / (10 + .13 * c2)
    return c1 + (c2 - c1) * s * 2 if s <= .5 else c2 + (c3 - c2) * (s - .5) * 2


def scs(p, c):
    """Pluie ruisselée (mm) pour une pluie cumulée p."""
    S = 25400 / c - 254
    return (p - .2 * S) ** 2 / (p + .8 * S) if p > .2 * S else 0.


def cumuls(sol):
    """Ruissellement cumulé (mm) des trois surfaces : végétation, sol nu, imperméable."""
    return [lambda p, c=cn(c2, sol): scs(p, c) for c2 in (61, 86)] + [lambda p: max(p - 1.5, 0)]


def lames(P, sol, egouts):
    """Pour chaque quart d'heure et chaque surface : intensité ruisselée (mm/h) hors zone bâtie, et en zone bâtie."""
    q = np.r_[0, np.cumsum(QUARTS)] * P; f = cumuls(sol)
    return [[(max((x(b) - x(a)) * 4, 0), max((x(b) - x(a)) * 4 - egouts, 0)) for x in f] for a, b in zip(q[:-1], q[1:])]
