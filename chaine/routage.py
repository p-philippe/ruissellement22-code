"""Remplissage des creux et directions de l'eau, sans perte.

Chaque cellule envoie son eau vers le voisin le plus bas du relief rempli. À plat (dans un creux
rempli), elle l'envoie vers la sortie du creux par le chemin le plus direct, en contournant les
obstacles. Suivre l'ordre du remplissage, comme avant, donnait de grands zigzags en diagonale sans
rapport avec le terrain. La méthode de pysheds employée auparavant laissait dans les grands creux
des cellules sans sortie, où l'eau disparaissait.
"""
import heapq
import numba as nb
import numpy as np

DIRS = {64: (-1, 0), 128: (-1, 1), 1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1)}


@nb.njit
def _remplir(z):
    H, W = z.shape; f = z.copy(); par = np.full(H * W, -1, np.int64); vu = np.zeros((H, W), np.bool_)
    q = [(z[0, 0], 0, 0)]; q.pop(); n = 1
    for r in range(H):
        for c in range(W):
            if r == 0 or c == 0 or r == H - 1 or c == W - 1:
                heapq.heappush(q, (z[r, c], n, r * W + c)); n += 1; vu[r, c] = True
    while q:
        _, _, i = heapq.heappop(q); r, c = i // W, i % W
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                a, b = r + dy, c + dx
                if (dy or dx) and 0 <= a < H and 0 <= b < W and not vu[a, b]:
                    vu[a, b] = True; par[a * W + b] = i; f[a, b] = max(z[a, b], f[r, c])
                    heapq.heappush(q, (f[a, b], n, a * W + b)); n += 1
    return f, par


@nb.njit
def _aval(f, par):
    H, W = f.shape; d = par.copy()
    for r in range(1, H - 1):
        for c in range(1, W - 1):
            m = 1e-9
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy or dx:
                        s = (f[r, c] - f[r + dy, c + dx]) / (2 ** 0.5 if dy and dx else 1.0)
                        if s > m: m = s; d[r * W + c] = (r + dy) * W + c + dx
    return d


@nb.njit
def _voit(f, bas, i, p):
    """Vrai si le segment entre les cellules i et p reste dans la même surface plate."""
    W = f.shape[1]; y, x, dy, dx = i // W, i % W, p // W - i // W, p % W - i % W; n = max(abs(dy), abs(dx))
    if n > 400: return False                             # 800 m : borne le temps de calcul
    for s in range(1, n):
        a, b = int(np.round(y + dy * s / n)), int(np.round(x + dx * s / n))
        if bas[a, b] or f[a, b] != f[y, x]: return False
    return True


@nb.njit
def _droit(f, d0):
    """Surfaces plates : chaque cellule vise la sortie, ou le coin d'obstacle à contourner (repère)."""
    H, W = f.shape; d = d0.copy(); n = H * W
    bas = np.ones((H, W), np.bool_)                      # cellule qui a un voisin plus bas, ou bord de la zone
    for r in range(1, H - 1):
        for c in range(1, W - 1): i = d0[r * W + c]; bas[r, c] = f[r, c] - f[i // W, i % W] > 1e-9
    cout = np.full(n, np.inf); rep = np.full(n, -1, np.int64); fait = np.zeros(n, np.bool_)
    q = [(0.0, 0)]; q.pop()
    for r in range(1, H - 1):
        for c in range(1, W - 1):
            if bas[r, c]: continue
            for a in range(r - 1, r + 2):
                for b in range(c - 1, c + 2):
                    j = a * W + b
                    if bas[a, b] and f[a, b] == f[r, c] and cout[j] > 0:
                        cout[j] = 0.0; rep[j] = j; heapq.heappush(q, (0.0, j))
    while q:
        co, i = heapq.heappop(q)
        if fait[i] or co > cout[i]: continue
        fait[i] = True; r, c, p = i // W, i % W, rep[i]
        if not bas[r, c]:                                # voisin déjà traité le plus proche de la ligne vers le repère
            vy, vx = p // W - r, p % W - c; m = np.inf
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    j = (r + dy) * W + c + dx
                    if fait[j] and cout[j] < co and f[r + dy, c + dx] == f[r, c]:
                        e = abs(dy * vx - dx * vy) / (vy * vy + vx * vx) ** 0.5 + (0 if dy * vy + dx * vx > 0 else 10)
                        if e < m - 1e-9: m = e; d[i] = j
        for a in range(max(r - 1, 1), min(r + 2, H - 1)):
            for b in range(max(c - 1, 1), min(c + 2, W - 1)):
                j = a * W + b
                if bas[a, b] or fait[j] or f[a, b] != f[r, c]: continue
                k = p; v = cout[p] + ((a - p // W) ** 2 + (b - p % W) ** 2) ** 0.5
                if v >= cout[j]: continue
                if p != i and not _voit(f, bas, j, p): k = i; v = co + (2 ** 0.5 if a != r and b != c else 1.0)
                v = max(v, co + 1e-6)                    # coût toujours croissant : aucune boucle possible
                if v < cout[j]: cout[j] = v; rep[j] = k; heapq.heappush(q, (v, j))
    return d


@nb.njit
def _cumul(d, a):
    n = len(d); ind = np.zeros(n, np.int32); fait = 0
    for i in range(n):
        if d[i] >= 0: ind[d[i]] += 1
    for i in range(n):
        j = i
        while ind[j] == 0:
            ind[j] = -1; fait += 1; k = d[j]
            if k < 0: break
            a[k] += a[j]; ind[k] -= 1; j = k
    return fait


def ecoulement(zb):
    """Relief rempli, cellule aval de chaque cellule (-1 : bord de la zone) et codes D8 (0 : bord)."""
    f, par = _remplir(np.ascontiguousarray(zb, np.float64)); d = _droit(f, _aval(f, par)); H, W = zb.shape
    pas = d - np.arange(H * W); fd = np.zeros(H * W, np.int16)
    for k, (dy, dx) in DIRS.items(): fd[(d >= 0) & (pas == dy * W + dx)] = k
    bord = np.ones((H, W), bool); bord[1:-1, 1:-1] = False
    assert (d >= 0).ravel()[~bord.ravel()].all(), 'cellule sans sortie'
    return f, d, fd.reshape(H, W)


def cumul(d, w):
    """Somme de w sur tout l'amont de chaque cellule ; vérifie que rien ne se perd en route."""
    a = np.array(w, np.float64).ravel(); total = a.sum(); fait = _cumul(d, a)
    assert fait == a.size and abs(a[d < 0].sum() - total) <= 1e-6 * max(total, 1), 'eau perdue en route'
    return a.reshape(np.shape(w))
