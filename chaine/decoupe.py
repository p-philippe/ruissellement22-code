"""Passage de la grille de calcul (ZONE) à la grille de la page (PAGE), et limites de la commune."""
import numpy as np
from config import DONNEES, OX, OY, WP, HP, W2


def masque():
    """Cellules montrées et comptées : la commune hors plans d'eau, ou toute la zone (étape 03)."""
    return np.load(DONNEES + 'masque.npy')


def vue(a):
    """Partie d'une grille de calcul affichée par la page (pas de 2 m)."""
    return a[OY:OY + HP, OX:OX + WP]
