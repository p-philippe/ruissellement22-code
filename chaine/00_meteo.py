"""Pluies horaires Météo-France du département (données publiques, data.gouv.fr).

Les adresses des fichiers sont lues dans le catalogue data.gouv.fr (jeu « Données
climatologiques de base - horaires »), depuis 1990. On garde la pluie de chaque heure
(RR1) dans METEO/rr1_<département>.pkl.

Si le périmètre n'a pas encore de poste de référence, on prend le plus proche du centre
de la zone parmi ceux qui ont au moins 10 années presque complètes de pluie horaire,
et on l'inscrit dans le fichier de périmètre (on peut ensuite le changer à la main).
"""
from config import METEO, DEPARTEMENT, POSTE, ZONE, completer_perimetre
import json, os, urllib.request, time
import numpy as np, pandas as pd

JEU = 'https://www.data.gouv.fr/api/1/datasets/6569b4473bedf2e7abad3b72/'
dep = {'2A': '20', '2B': '20'}.get(DEPARTEMENT, DEPARTEMENT)   # la Corse est en un seul fichier
pkl = METEO + f'rr1_{dep}.pkl'


def nom_poste(n):
    """« LANNION_AERO » → « Lannion aéroport », « PLEYBER-CHRIST SA » → « Pleyber-Christ »."""
    mots = [w for w in str(n).upper().replace('_', ' ').replace('-', ' - ').split() if w not in ('SA', 'SAPC', 'AUTO', 'CLIM')]
    mots = ['aéroport' if w in ('AERO', 'AEROPORT') else w.lower() if w in ('DE', 'DU', 'DES', 'LA', 'LE', 'LES', 'EN', 'SUR', 'SOUS') else w.capitalize() for w in mots]
    nom = ' '.join(mots).replace(' - ', '-')
    for a, b in (('St ', 'Saint-'), ('Ste ', 'Sainte-'), ('St-', 'Saint-'), ('Ste-', 'Sainte-')):
        nom = nom.replace(a, b) if nom.startswith(a) or ' ' + a in nom or '-' + a in nom else nom
    return nom


def lire(u):
    for k in range(5):
        try: return urllib.request.urlopen(u, timeout=120).read()
        except Exception as e: print('nouvel essai', u, e); time.sleep(5 + 10 * k)
    raise SystemExit('injoignable : ' + u)


if not os.path.exists(pkl):
    res = json.loads(lire(JEU))['resources']
    urls = []
    for r in res:
        t = r['title']                                        # ex. HOR_departement_29_periode_2010-2019
        if t.startswith(f'HOR_departement_{dep}_periode_') and int(t.rsplit('_', 1)[1][:4]) >= 1990:
            urls.append(r['url'])
    if not urls: raise SystemExit(f'aucun fichier de pluie horaire pour le département {dep}')
    dfs = []
    for u in sorted(urls):
        f = METEO + u.rsplit('/', 1)[1]
        if not os.path.exists(f):
            print('téléchargement', f.rsplit('/', 1)[1]); open(f + '.part', 'wb').write(lire(u)); os.replace(f + '.part', f)
        dfs.append(pd.read_csv(f, sep=';', usecols=['NUM_POSTE', 'NOM_USUEL', 'LAT', 'LON', 'ALTI', 'AAAAMMJJHH', 'RR1'],
                               dtype={'NUM_POSTE': str}))
    df = pd.concat(dfs); df = df[df.RR1.notna()]
    df['t'] = pd.to_datetime(df.AAAAMMJJHH.astype(str), format='%Y%m%d%H')
    df.to_pickle(pkl)
df = pd.read_pickle(pkl); print(len(df), 'heures de pluie')

if not POSTE:
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform((ZONE[0] + ZONE[2]) / 2, (ZONE[1] + ZONE[3]) / 2)
    st = df.groupby('NUM_POSTE').agg(nom=('NOM_USUEL', 'first'), lat=('LAT', 'first'), lon=('LON', 'first'))
    ans = df.groupby(['NUM_POSTE', df.t.dt.year]).size().unstack(fill_value=0)
    st['annees'] = (ans > 0.85 * 8760).sum(1)
    st = st[st.annees >= 10]
    if st.empty: raise SystemExit('aucun poste avec 10 ans de pluie horaire : indiquez "poste" dans le fichier de périmètre')
    st['km'] = 6371 * np.hypot(np.radians(st.lat - lat), np.radians(st.lon - lon) * np.cos(np.radians(lat)))
    best = st.sort_values('km').iloc[0]
    nom = nom_poste(best.nom)
    completer_perimetre(poste=best.name, poste_nom=nom)
    print(f'poste retenu : {best.name} {nom}, à {best.km:.1f} km, {best.annees} années complètes')
