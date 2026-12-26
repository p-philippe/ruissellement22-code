"""Relief au pas de 2 m : LiDAR HD de l'IGN, complété par le RGE ALTI là où il n'existe pas.

Le LiDAR HD (relevé du sol par avion, pas de 50 cm) est lu sur sa propre grille, puis moyenné
par carrés de 2 m. Les zones pas encore publiées, et la mer, viennent du RGE ALTI.
dem2_source.json : part du LiDAR HD dans la zone affichée (reprise dans les textes de la page).
"""
from config import DONNEES, RELIEF, OX, OY, WP, HP
import io, json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

RES = 2.0; x0, y0, x1, y1 = RELIEF
nx, ny = int((x1 - x0) / RES), int((y1 - y0) / RES)
WMS = 'https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&STYLES=&CRS=EPSG:2154&LAYERS='


def lire(couche, a, b, c, d, w, h, fmt):
    u = f'{WMS}{couche}&BBOX={a},{b},{c},{d}&WIDTH={w}&HEIGHT={h}&FORMAT={fmt}'
    for k in range(5):
        try: return urllib.request.urlopen(u, timeout=180).read()
        except Exception as e: err = e; time.sleep(3 + 5 * k)
    raise SystemExit(f'relief IGN injoignable : {err}')


def rge(r, c, h, w):
    a, d = x0 + c * RES, y1 - r * RES
    b = lire('ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES', a, d - h * RES, a + w * RES, d, w, h, 'image/x-bil;bits=32')
    return np.frombuffer(b, '<f4').reshape(h, w)


def lidar(r, c, h, w):
    # les points du LiDAR HD sont aux multiples de 50 cm : les bords de sa grille tombent 25 cm à côté
    a, d = x0 + c * RES - 0.25, y1 - r * RES + 0.25
    b = lire('IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93', a, d - h * RES, a + w * RES, d, w * 4, h * 4, 'image/geotiff')
    f = np.array(Image.open(io.BytesIO(b)), np.float32).reshape(h, 4, w, 4)
    ok = (f > -100).all((1, 3))                      # -9999 : pas de donnée
    return np.where(ok, f.mean((1, 3), dtype=np.float64), np.nan)


def assemble(f, T, n):
    z = np.zeros((ny, nx), np.float32)
    def une(rc):
        r, c = rc; h, w = min(T, ny - r), min(T, nx - c); z[r:r + h, c:c + w] = f(r, c, h, w)
    with ThreadPoolExecutor(n) as ex: list(ex.map(une, [(r, c) for r in range(0, ny, T) for c in range(0, nx, T)]))
    return z


alti = assemble(rge, 1000, 4); alti = np.where(alti < -20, -1, alti)   # pas de relief en mer : l'eau y arrive et disparaît
fin = assemble(lidar, 250, 6); ok = np.isfinite(fin)
dem = np.where(ok, fin, alti).astype(np.float32)
part = float(ok[OY:OY + HP, OX:OX + WP].mean())
np.save(DONNEES + 'dem2.npy', dem); open(DONNEES + 'dem2.txt', 'w').write(f'{x0} {y1} {RES}')
json.dump({'lidar': round(part, 3)}, open(DONNEES + 'dem2_source.json', 'w'))
print(dem.shape, np.percentile(dem, [0, 1, 50, 99, 100]), 'LiDAR HD %.1f %%' % (part * 100))
if ok.any() and not ok.all(): print('écart médian LiDAR HD - RGE ALTI %.2f m' % np.median((fin - alti)[ok]))
